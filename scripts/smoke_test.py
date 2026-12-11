#!/usr/bin/env python3
"""Сквозная проверка защит SecureNotes через REST API (порт 5174 → Vite → Django).

Проверяются: CSRF (в т.ч. на логине), XSS-санитизация, параметризация SQL,
RBAC + объектные правила, лимит попыток входа, защитные заголовки, HttpOnly.
"""
import http.cookiejar
import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:5174/api"


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar)
        )

    def csrf(self):
        return next((c.value for c in self.jar if c.name == "csrftoken"), "")

    def call(self, method, path, body=None, with_csrf=True):
        req = urllib.request.Request(BASE + path, method=method)
        req.add_header("Content-Type", "application/json")
        if method not in ("GET", "HEAD") and with_csrf:
            req.add_header("X-CSRFToken", self.csrf())
        data = json.dumps(body).encode() if body is not None else None
        try:
            with self.opener.open(req, data=data, timeout=15) as response:
                raw = response.read()
                return response.status, (json.loads(raw) if raw else None), response.headers
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                return e.code, (json.loads(raw) if raw else None), e.headers
            except Exception:
                return e.code, None, e.headers

    def login(self, username, password, with_csrf=True):
        self.call("GET", "/auth/csrf/")
        return self.call("POST", "/auth/login/",
                         {"username": username, "password": password}, with_csrf)


checks = []


def check(name, ok):
    checks.append((name, ok))
    print(("✅" if ok else "❌"), name)


# ── CSRF и сессии ──
anon = Client()
s, _, _ = anon.call("GET", "/auth/csrf/")
check("CSRF cookie выдаётся", s == 200 and bool(anon.csrf()))
s, _, _ = anon.login("admin", "admin123", with_csrf=False)
check("Логин без CSRF-токена → 403 (login CSRF)", s == 403)

admin = Client()
s, _, headers = admin.login("admin", "admin123")
session_cookie = next((c for c in admin.jar if c.name == "sessionid"), None)
set_cookies = headers.get_all("Set-Cookie") or []
check("Логин с CSRF-токеном → 200", s == 200)
check("sessionid — HttpOnly", session_cookie is not None
      and any("sessionid" in c and "HttpOnly" in c for c in set_cookies))
s, me, _ = admin.call("GET", "/auth/me/")
check("Профиль доступен", s == 200 and me["role"]["code"] == "admin")

# ── RBAC ──
viewer = Client()
viewer.login("viewer", "viewer123")
s, _, _ = viewer.call("POST", "/notes/", {"title": "нельзя", "body": "x"})
check("Наблюдатель: создание заметки → 403", s == 403)
s, _, _ = viewer.call("GET", "/access/users/")
check("Наблюдатель: модуль «Доступ» → 403", s == 403)

user = Client()
s, _, _ = user.login("user", "user123")
s, note, _ = user.call("POST", "/notes/", {"title": "Моя заметка", "body": "текст"})
check("Пользователь: создание заметки → 201", s == 201)
s, _, _ = user.call("PATCH", f"/notes/{note['id']}/", {"title": "Моя заметка (изм.)"})
check("Пользователь: изменение своей заметки → 200", s == 200)
s, notes, _ = admin.call("GET", "/notes/")
foreign = next(n for n in notes if n["author"] != note["author"])
s, _, _ = user.call("PATCH", f"/notes/{foreign['id']}/", {"title": "взлом"})
check("Пользователь: изменение чужой заметки → 403", s == 403)

# ── XSS ──
payload = "<script>alert('xss')</script><img src=x onerror=alert(1)>Полезный текст"
s, comment, _ = user.call("POST", "/notes/comments/", {"note": note["id"], "body": payload})
check("XSS-комментарий принят, но очищен → 201", s == 201)
check("В БД нет HTML/скриптов", "<" not in comment["body"] and "onerror" not in comment["body"])
s, events, _ = admin.call("GET", "/access/events/?kind=xss")
check("XSS-атака записана в журнал", s == 200 and any(e["blocked"] for e in events))

# ── SQL-инъекции ──
sqli = "' OR '1'='1' --"
s, results, _ = user.call("GET", f"/notes/?search={urllib.parse.quote(sqli)}")
check("SQLi в поиске: 200 и 0 совпадений (инъекция = текст)", s == 200 and len(results) == 0)
s, events, _ = admin.call("GET", "/access/events/?kind=sqli")
check("SQLi записана в журнал", s == 200 and len(events) > 0)
s, tables, _ = admin.call("GET", "/notes/")
check("Таблица заметок цела после DROP TABLE-попытки", s == 200 and len(tables) >= 4)

# ── CSRF на изменяющем запросе ──
s, _, _ = user.call("POST", "/lab/csrf-probe/", {}, with_csrf=False)
check("POST без X-CSRFToken → 403", s == 403)
s, _, _ = user.call("POST", "/lab/csrf-probe/", {})
check("POST с X-CSRFToken → 200", s == 200)
s, events, _ = admin.call("GET", "/access/events/?kind=csrf")
check("CSRF-отказ записан в журнал", s == 200 and len(events) > 0)

# ── Подбор пароля ──
s, brute, _ = user.call("POST", "/lab/bruteforce/", {"username": "admin"})
check("Полигон: с 6-й попытки 429", s == 200
      and [a["status"] for a in brute["attempts"]] == [401]*5 + [429]*2)
victim = Client()
victim.call("GET", "/auth/csrf/")
codes = [victim.call("POST", "/auth/login/",
                     {"username": "throttle_victim", "password": "wrong"})[0]
         for _ in range(6)]
check("Боевой логин: 6-я попытка → 429", codes[:5] == [400]*5 and codes[5] == 429)

# ── Заголовки и выход ──
s, _, headers = admin.call("GET", "/auth/me/")
check("Заголовок X-Content-Type-Options: nosniff",
      headers.get("X-Content-Type-Options") == "nosniff")
check("CSP на ответах API", "default-src 'none'" in (headers.get("Content-Security-Policy") or ""))
s, _, _ = user.call("POST", "/auth/logout/")
s, _, _ = user.call("GET", "/auth/me/")
check("После выхода профиль недоступен (403)", s == 403)

failed = [name for name, ok in checks if not ok]
print(f"\n{len(checks) - len(failed)}/{len(checks)} проверок пройдено")
sys.exit(1 if failed else 0)
t(1 if failed else 0)

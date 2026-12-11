"""Механизмы защиты приложения.

1. sanitize_text — серверная очистка пользовательского ввода от HTML/скриптов
   (защита от хранимого XSS на входе; на выходе React экранирует текст,
   плюс CSP запрещает inline-скрипты — три независимых рубежа).
2. detect_sqli — эвристика для ЖУРНАЛИРОВАНИЯ попыток SQL-инъекций.
   Сама защита обеспечивается тем, что все запросы идут через
   параметризованный Django ORM: ввод пользователя никогда не
   конкатенируется в SQL.
3. throttle_check — скользящее окно попыток входа (защита от подбора пароля).
"""
import re
import time
from html.parser import HTMLParser

from .models import SecurityEvent

# ── XSS ────────────────────────────────────────────────────────────────────

XSS_PATTERNS = [
    ("script-тег", re.compile(r"<\s*script", re.I)),
    ("обработчик события (onerror/onload/...)", re.compile(r"\bon\w+\s*=", re.I)),
    ("javascript:-URL", re.compile(r"javascript\s*:", re.I)),
    ("iframe/svg/object/embed", re.compile(r"<\s*(iframe|svg|object|embed|form)", re.I)),
    ("data:text/html", re.compile(r"data\s*:\s*text/html", re.I)),
    ("атрибут srcdoc", re.compile(r"\bsrcdoc\s*=", re.I)),
]


class _TagStripper(HTMLParser):
    """Удаляет ВСЕ теги и атрибуты, оставляя только текстовое содержимое."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        pass

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_comment(self, data):
        pass

    def handle_decl(self, decl):
        pass

    def handle_pi(self, data):
        pass

    def handle_data(self, data):
        self.parts.append(data)


def sanitize_text(raw: str) -> tuple[str, str | None]:
    """Возвращает (очищенный текст, имя сработавшего сигнатурного правила)."""
    raw = raw or ""
    detected = next((name for name, rx in XSS_PATTERNS if rx.search(raw)), None)
    stripper = _TagStripper()
    stripper.feed(raw)
    stripper.close()
    return "".join(stripper.parts).strip(), detected


# ── SQL-инъекции ───────────────────────────────────────────────────────────

SQLI_PATTERNS = [
    ("тавтология ' OR '1'='1", re.compile(r"'\s*(OR|AND)\s", re.I)),
    ("UNION SELECT", re.compile(r"\bUNION\b[\s\S]*\bSELECT\b", re.I)),
    ("stacked queries (; DROP/DELETE/...)", re.compile(r";\s*(DROP|DELETE|UPDATE|INSERT|ALTER)\b", re.I)),
    ("комментарий --", re.compile(r"--")),
    ("1=1", re.compile(r"\b1\s*=\s*1\b")),
    ("SLEEP/BENCHMARK", re.compile(r"\b(SLEEP|BENCHMARK)\s*\(", re.I)),
]


def detect_sqli(payload: str) -> str | None:
    payload = payload or ""
    return next((name for name, rx in SQLI_PATTERNS if rx.search(payload)), None)


# ── Ограничение частоты попыток входа ─────────────────────────────────────

_buckets: dict[tuple, list[float]] = {}
LOGIN_LIMIT = 5      # попыток
LOGIN_WINDOW = 60    # за секунд


def throttle_check(key: tuple, limit: int = LOGIN_LIMIT,
                   window: int = LOGIN_WINDOW) -> bool:
    now = time.time()
    hits = [t for t in _buckets.get(key, []) if now - t < window]
    if len(hits) >= limit:
        _buckets[key] = hits
        return False
    hits.append(now)
    _buckets[key] = hits
    return True


def throttle_reset(key: tuple) -> None:
    _buckets.pop(key, None)


# ── Журнал безопасности ────────────────────────────────────────────────────

def log_event(*, kind: str, user=None, username: str = "", payload: str = "",
              blocked: bool = True, details: str = "", ip: str = "") -> None:
    authenticated = bool(user and getattr(user, "is_authenticated", False))
    SecurityEvent.objects.create(
        user=user if authenticated else None,
        username=user.name if authenticated else username,
        kind=kind,
        payload=payload[:300],
        blocked=blocked,
        details=details[:255],
        ip=ip,
    )


def client_ip(request) -> str:
    return request.META.get("REMOTE_ADDR", "") or ""

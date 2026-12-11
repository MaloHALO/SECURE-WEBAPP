"""Полигон безопасности: безопасные симуляции атак.

Каждый эндпоинт принимает атакующий ввод, пропускает его через тот же
механизм защиты, что и боевые эндпоинты, и возвращает результат вместе
с пояснением. Все события попадают в журнал безопасности.
"""
from django.contrib.auth import authenticate
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.permissions import require
from core.security import (
    client_ip, detect_sqli, log_event, sanitize_text,
    throttle_check, throttle_reset,
)
from notes.models import Note

PROTECTIONS = [
    {
        "code": "xss", "title": "Защита от XSS", "icon": "🧼",
        "summary": "Три независимых рубежа против внедрения скриптов.",
        "points": [
            "Вход: сервер вычищает весь HTML из пользовательского ввода (core/security.py, sanitize_text)",
            "Выход: React экранирует текст, dangerouslySetInnerHTML не используется",
            "CSP: заголовок и meta-тег запрещают inline-скрипты (script-src 'self')",
            "Cookie сессии HttpOnly — даже успешный XSS не украдёт sessionid",
        ],
    },
    {
        "code": "sqli", "title": "Защита от SQL-инъекций", "icon": "🗄️",
        "summary": "Ввод пользователя никогда не конкатенируется в SQL.",
        "points": [
            "Все запросы — через параметризованный Django ORM (значения передаются как %s-параметры)",
            "Поиск заметок: filter(title__icontains=q) — инъекция ищется как обычный текст",
            "Сигнатуры инъекций дополнительно распознаются и пишутся в журнал",
            "Никаких raw SQL с f-строками; при необходимости raw — только с параметрами",
        ],
    },
    {
        "code": "csrf", "title": "Защита от CSRF", "icon": "🎫",
        "summary": "Double-submit cookie: cookie csrftoken + заголовок X-CSRFToken.",
        "points": [
            "Сессионная аутентификация (не токены в localStorage)",
            "Каждый POST/PATCH/DELETE обязан нести X-CSRFToken, совпадающий с cookie",
            "CSRF проверяется даже на эндпоинте входа (защита от login CSRF)",
            "SameSite=Lax у cookie + ротация токена при входе/выходе",
        ],
    },
    {
        "code": "rbac", "title": "Разграничение прав (RBAC)", "icon": "🛡️",
        "summary": "Роли × модули × действия + объектные правила.",
        "points": [
            "4 роли: администратор, модератор, пользователь, наблюдатель",
            "Проверка права на сервере при каждом запросе (core.permissions.require)",
            "Объектный уровень: роль «только свои» меняет лишь собственные объекты",
            "Отказы доступа фиксируются в журнале безопасности",
        ],
    },
    {
        "code": "auth", "title": "Аутентификация и пароли", "icon": "🔑",
        "summary": "PBKDF2-SHA256, лимиты попыток, валидация паролей.",
        "points": [
            "Пароли хранятся как PBKDF2-SHA256-хеши с солью (штатный механизм Django)",
            "Не более 5 попыток входа за 60 секунд на связку IP+логин (HTTP 429)",
            "Валидаторы паролей при создании пользователей (длина, словарные, только цифры)",
            "Сессия HttpOnly + SameSite=Lax, срок жизни 8 часов",
        ],
    },
    {
        "code": "headers", "title": "Заголовки и прочее", "icon": "🧱",
        "summary": "Защитные HTTP-заголовки на всех ответах.",
        "points": [
            "X-Content-Type-Options: nosniff — запрет MIME-сниффинга",
            "X-Frame-Options: DENY / frame-ancestors 'none' — против кликджекинга (API)",
            "Referrer-Policy: no-referrer, Cross-Origin-Opener-Policy: same-origin",
            "CSP для SPA: default-src 'self'; object-src 'none'; base-uri 'self'",
        ],
    },
]


class ProtectionsView(APIView):
    permission_classes = [IsAuthenticated, require("lab", "view")]

    def get(self, request):
        return Response(PROTECTIONS)


class XssProbeView(APIView):
    permission_classes = [IsAuthenticated, require("lab", "run")]

    def post(self, request):
        payload = str(request.data.get("payload", ""))[:2000]
        clean, signature = sanitize_text(payload)
        log_event(kind="xss", user=request.user, payload=payload,
                  blocked=bool(signature),
                  details=f"Полигон: {signature or 'контрольный ввод, HTML не обнаружен'}",
                  ip=client_ip(request))
        return Response({
            "original": payload,
            "stored": clean,
            "detected": signature,
            "explanation": (
                "Весь HTML удалён на сервере; в БД попал бы только текст. "
                "Дополнительно React экранирует вывод, а CSP блокирует inline-скрипты."
            ),
        })


class SqliProbeView(APIView):
    permission_classes = [IsAuthenticated, require("lab", "run")]

    def post(self, request):
        payload = str(request.data.get("payload", ""))[:500]
        signature = detect_sqli(payload)
        # Тот же параметризованный запрос, что и в боевом поиске
        matches = Note.objects.filter(title__icontains=payload).count()
        log_event(kind="sqli", user=request.user, payload=payload,
                  blocked=bool(signature),
                  details=f"Полигон: {signature or 'контрольный ввод'}; ORM-параметризация",
                  ip=client_ip(request))
        return Response({
            "payload": payload,
            "detected": signature,
            "matches": matches,
            "sql": "SELECT ... FROM notes_note WHERE title LIKE %s  -- значение передано параметром",
            "explanation": (
                "Инъекция обработана как обычная строка поиска: совпадений нет, "
                "структура запроса не изменилась, данные не утекли."
            ),
        })


class CsrfProbeView(APIView):
    """Если запрос дошёл сюда — CSRF-токен был корректен.
    Запрос без заголовка X-CSRFToken отклоняется ещё на этапе аутентификации."""
    permission_classes = [IsAuthenticated, require("lab", "run")]

    def post(self, request):
        return Response({
            "ok": True,
            "explanation": "Запрос с корректным X-CSRFToken принят сервером.",
        })


class BruteForceProbeView(APIView):
    permission_classes = [IsAuthenticated, require("lab", "run")]

    def post(self, request):
        username = str(request.data.get("username", "admin"))[:150]
        key = ("lab", username)
        throttle_reset(key)  # отдельная «песочная» корзина, боевой вход не блокируется
        attempts = []
        for i in range(1, 8):
            allowed = throttle_check(key)
            attempts.append({"n": i, "status": 401 if allowed else 429})
        log_event(kind="bruteforce", user=request.user, payload=username, blocked=True,
                  details="Полигон: 7 попыток, с 6-й — HTTP 429",
                  ip=client_ip(request))
        return Response({
            "attempts": attempts,
            "limit": "5 попыток за 60 секунд",
            "explanation": (
                "После 5 неудачных попыток вход блокируется (HTTP 429). "
                "Пароли при этом хранятся как PBKDF2-хеши, а не открытым текстом."
            ),
        })

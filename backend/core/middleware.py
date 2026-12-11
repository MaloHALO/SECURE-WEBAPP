from django.conf import settings
from django.middleware.csrf import CsrfViewMiddleware


class DevCsrfMiddleware(CsrfViewMiddleware):
    """CSRF-защита с единственной поблажкой для dev-режима.

    В DEBUG отключается ТОЛЬКО сверка заголовка Origin/Referer с хостом
    (за dev-прокси они могут не совпадать). Проверка CSRF-токена
    (double-submit cookie + заголовок X-CSRFToken) остаётся обязательной.
    При DEBUG=False работает стандартная полная проверка Django.
    """

    def _origin_verified(self, request):
        if settings.DEBUG:
            return True
        return super()._origin_verified(request)


class SecurityHeadersMiddleware:
    """Защитные HTTP-заголовки для всех ответов API."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("X-Frame-Options", "DENY")
        response.setdefault("Referrer-Policy", "no-referrer")
        response.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        # Для JSON-ответов API достаточно максимально строгой политики
        response.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        return response

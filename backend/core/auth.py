from django.contrib.auth import get_user
from rest_framework import exceptions
from rest_framework.authentication import SessionAuthentication

from .middleware import DevCsrfMiddleware
from .security import client_ip, log_event


class CsrfSessionAuthentication(SessionAuthentication):
    """Сессионная аутентификация с обязательной CSRF-проверкой.

    Каждый небезопасный метод (POST/PATCH/PUT/DELETE) обязан нести
    заголовок X-CSRFToken, совпадающий с cookie csrftoken. Отказ
    фиксируется в журнале безопасности как CSRF-атака.
    """

    def enforce_csrf(self, request):
        check = DevCsrfMiddleware(lambda r: None)
        reason = check.process_view(request, None, (), {})
        if reason:
            user = get_user(request._request)
            log_event(
                kind="csrf", user=user,
                username="" if user.is_authenticated else "аноним",
                blocked=True,
                details=f"{request.method} {request.path}: {reason}",
                ip=client_ip(request),
            )
            raise exceptions.PermissionDenied(f"CSRF-проверка не пройдена: {reason}")

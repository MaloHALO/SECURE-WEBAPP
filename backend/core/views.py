from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .middleware import DevCsrfMiddleware
from .models import User
from .modules import get_modules
from .security import client_ip, log_event, throttle_check


def me_payload(user: User) -> dict:
    role = user.role
    return {
        "id": user.id,
        "username": user.username,
        "name": user.name,
        "role": {"code": role.code, "name": role.name, "color": role.color} if role else None,
        "edit_scope": role.edit_scope if role else "own",
        "permissions": user.perms_map(),
    }


def csrf_failure(request, reason=""):
    """Кастомный обработчик отказа CSRF для обычных Django-представлений."""
    log_event(kind="csrf", username="аноним", blocked=True,
              details=f"{request.method} {request.path}: {reason}",
              ip=client_ip(request))
    return JsonResponse({"detail": f"CSRF-проверка не пройдена: {reason}"}, status=403)


class CsrfTokenView(APIView):
    """Выдаёт cookie csrftoken (double-submit): SPA читает её и шлёт в заголовке."""
    permission_classes = [AllowAny]

    def get(self, request):
        get_token(request._request)
        return Response({"detail": "CSRF cookie установлена"})


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        # CSRF проверяется даже на входе (защита от login CSRF)
        check = DevCsrfMiddleware(lambda r: None)
        reason = check.process_view(request._request, None, (), {})
        if reason:
            log_event(kind="csrf", username=str(request.data.get("username", "")),
                      blocked=True, details=f"login: {reason}", ip=client_ip(request))
            return Response({"detail": f"CSRF-проверка не пройдена: {reason}"}, status=403)

        username = str(request.data.get("username", "")).strip()
        password = str(request.data.get("password", ""))
        ip = client_ip(request)

        # Ограничение частоты попыток (защита от подбора пароля)
        if not throttle_check(("login", ip, username)):
            log_event(kind="bruteforce", username=username, blocked=True,
                      details="Превышен лимит попыток входа (5 за 60 с)", ip=ip)
            return Response(
                {"detail": "Слишком много попыток входа. Подождите минуту."}, status=429
            )

        user = authenticate(request, username=username, password=password)
        if user is None:
            log_event(kind="auth", username=username, blocked=True,
                      details="Неверные учётные данные", ip=ip)
            return Response({"detail": "Неверный логин или пароль"}, status=400)

        login(request._request, user)  # ротация sessionid и csrftoken
        log_event(kind="auth", user=user, blocked=False, details="Успешный вход", ip=ip)
        return Response({"user": me_payload(user)})


class LogoutView(APIView):
    def post(self, request):
        log_event(kind="auth", user=request.user, blocked=False, details="Выход")
        logout(request._request)
        return Response(status=204)


class MeView(APIView):
    def get(self, request):
        return Response(me_payload(request.user))


class ModulesView(APIView):
    def get(self, request):
        perms = request.user.perms_map()
        return Response([
            {**module, "allowed": sorted(perms.get(module["code"], []))}
            for module in get_modules()
        ])

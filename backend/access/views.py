from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import Role, SecurityEvent, User
from core.permissions import require
from core.security import log_event

from .serializers import RoleSerializer, UserAdminSerializer


class RoleListView(APIView):
    permission_classes = [IsAuthenticated, require("access", "view")]

    def get(self, request):
        roles = Role.objects.prefetch_related("permissions").order_by("id")
        return Response(RoleSerializer(roles, many=True).data)


class UserListCreateView(APIView):
    def get_permissions(self):
        action = "view" if self.request.method == "GET" else "create"
        return [IsAuthenticated(), require("access", action)()]

    def get(self, request):
        users = User.objects.select_related("role").order_by("id")
        return Response(UserAdminSerializer(users, many=True).data)

    def post(self, request):
        serializer = UserAdminSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        log_event(kind="auth", user=request.user, blocked=False,
                  details=f"Создан пользователь {user.username}")
        return Response(UserAdminSerializer(user).data, status=201)


class UserDetailView(APIView):
    def get_permissions(self):
        action = "edit" if self.request.method == "PATCH" else "delete"
        return [IsAuthenticated(), require("access", action)()]

    def patch(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        if target.id == request.user.id and "role_code" in request.data:
            return Response({"detail": "Нельзя менять роль самому себе"}, status=400)
        serializer = UserAdminSerializer(target, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_event(kind="auth", user=request.user, blocked=False,
                  details=f"Обновлён пользователь {target.username}")
        return Response(serializer.data)

    def delete(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        if target.id == request.user.id:
            return Response({"detail": "Нельзя удалить собственную учётную запись"}, status=400)
        username = target.username
        target.delete()
        log_event(kind="auth", user=request.user, blocked=False,
                  details=f"Удалён пользователь {username}")
        return Response(status=204)


class SecurityEventListView(APIView):
    """Журнал безопасности: отражённые атаки и отказы доступа."""
    permission_classes = [IsAuthenticated, require("access", "view")]

    def get(self, request):
        events = SecurityEvent.objects.all()
        kind = request.query_params.get("kind")
        if kind:
            events = events.filter(kind=kind)
        return Response([
            {
                "id": e.id, "created_at": e.created_at, "username": e.username,
                "kind": e.kind, "payload": e.payload, "blocked": e.blocked,
                "details": e.details, "ip": e.ip,
            }
            for e in events[:200]
        ])

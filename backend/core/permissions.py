"""Серверная проверка прав RBAC (аналогично модульному проекту)."""
from rest_framework.permissions import BasePermission

from .security import client_ip, log_event


class ModulePermission(BasePermission):
    module: str = ""
    action: str = ""

    def has_permission(self, request, view) -> bool:
        user = request.user
        allowed = bool(
            user and user.is_authenticated and user.role
            and user.role.has_perm(self.module, self.action)
        )
        if not allowed:
            role_name = user.role.name if getattr(user, "role", None) else "без роли"
            self.message = f"Роль «{role_name}» не имеет права «{self.module}.{self.action}»"
            log_event(
                kind="authz", user=user, blocked=True,
                details=f"{self.module}.{self.action}: {request.method} {request.path}",
                ip=client_ip(request),
            )
        return allowed


def require(module: str, action: str) -> type[ModulePermission]:
    return type(f"Require_{module}_{action}", (ModulePermission,),
                {"module": module, "action": action})

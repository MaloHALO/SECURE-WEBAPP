"""Ядро: ролевая модель (RBAC) и журнал безопасности."""
from django.contrib.auth.models import AbstractUser
from django.db import models


class Permission(models.Model):
    module = models.CharField(max_length=64)
    action = models.CharField(max_length=32)

    class Meta:
        unique_together = ("module", "action")
        ordering = ("module", "action")

    @property
    def code(self) -> str:
        return f"{self.module}.{self.action}"

    def __str__(self) -> str:
        return self.code


class Role(models.Model):
    SCOPE_ALL = "all"
    SCOPE_OWN = "own"
    SCOPE_CHOICES = [(SCOPE_ALL, "Все объекты"), (SCOPE_OWN, "Только свои")]

    code = models.SlugField(unique=True)
    name = models.CharField(max_length=100)
    description = models.CharField(max_length=255, blank=True)
    color = models.CharField(max_length=7, default="#64748b")
    is_system = models.BooleanField(default=False)
    edit_scope = models.CharField(max_length=8, choices=SCOPE_CHOICES, default=SCOPE_OWN)
    permissions = models.ManyToManyField(Permission, blank=True, related_name="roles")

    def has_perm(self, module: str, action: str) -> bool:
        return self.permissions.filter(module=module, action=action).exists()

    def perms_map(self) -> dict[str, list[str]]:
        result: dict[str, list[str]] = {}
        for perm in self.permissions.all():
            result.setdefault(perm.module, []).append(perm.action)
        return result

    def __str__(self) -> str:
        return self.name


class User(AbstractUser):
    display_name = models.CharField(max_length=150, blank=True)
    role = models.ForeignKey(Role, null=True, blank=True,
                             on_delete=models.SET_NULL, related_name="users")

    @property
    def name(self) -> str:
        return self.display_name or self.username

    def perms_map(self) -> dict[str, list[str]]:
        return self.role.perms_map() if self.role else {}


class SecurityEvent(models.Model):
    """Журнал безопасности: атаки, отказы доступа, события аутентификации."""
    KIND_CHOICES = [
        ("xss", "XSS"),
        ("sqli", "SQL-инъекция"),
        ("csrf", "CSRF"),
        ("bruteforce", "Подбор пароля"),
        ("authz", "Отказ доступа (RBAC)"),
        ("auth", "Аутентификация"),
    ]

    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL)
    username = models.CharField(max_length=150, blank=True)
    kind = models.CharField(max_length=16, choices=KIND_CHOICES)
    payload = models.CharField(max_length=300, blank=True)   # фрагмент атакующего ввода
    blocked = models.BooleanField(default=True)              # угроза отражена / отказано
    details = models.CharField(max_length=255, blank=True)
    ip = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.kind}: {self.username} ({'отражено' if self.blocked else 'ок'})"

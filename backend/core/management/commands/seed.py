"""Демо-данные: права, роли, пользователи, заметки и комментарии."""
from django.core.management.base import BaseCommand

from core.models import Permission, Role, User
from core.modules import get_modules
from notes.models import Comment, Note

ROLE_DEFS = [
    {
        "code": "admin", "name": "Администратор", "color": "#dc2626",
        "is_system": True, "edit_scope": "all",
        "description": "Полный доступ, управление пользователями и журнал безопасности",
        "perms": "*",
    },
    {
        "code": "moderator", "name": "Модератор", "color": "#d97706",
        "is_system": False, "edit_scope": "all",
        "description": "Модерирует любые заметки и комментарии, видит журнал безопасности",
        "perms": [
            "notes.view", "notes.create", "notes.edit", "notes.delete", "notes.comment",
            "access.view", "lab.view", "lab.run",
        ],
    },
    {
        "code": "user", "name": "Пользователь", "color": "#2563eb",
        "is_system": False, "edit_scope": "own",
        "description": "Создаёт заметки и комментарии, изменяет только свои объекты",
        "perms": [
            "notes.view", "notes.create", "notes.edit", "notes.delete", "notes.comment",
            "lab.view", "lab.run",
        ],
    },
    {
        "code": "viewer", "name": "Наблюдатель", "color": "#64748b",
        "is_system": False, "edit_scope": "own",
        "description": "Только чтение заметок; полигон доступен для просмотра проверок",
        "perms": ["notes.view", "lab.view", "lab.run"],
    },
]

USER_DEFS = [
    ("admin", "admin123", "Ольга Крылова", "admin"),
    ("moderator", "moderator123", "Дмитрий Орлов", "moderator"),
    ("user", "user123", "Иван Петров", "user"),
    ("user2", "user123", "Мария Сидорова", "user"),
    ("viewer", "viewer123", "Павел Гостев", "viewer"),
]


class Command(BaseCommand):
    help = "Создаёт роли, права, демо-пользователей, заметки и комментарии"

    def handle(self, *args, **options):
        for module in get_modules():
            for action in module["actions"]:
                Permission.objects.get_or_create(module=module["code"], action=action)
        all_codes = [f"{m['code']}.{a}" for m in get_modules() for a in m["actions"]]

        roles = {}
        for d in ROLE_DEFS:
            role, _ = Role.objects.update_or_create(
                code=d["code"],
                defaults={
                    "name": d["name"], "description": d["description"],
                    "color": d["color"], "is_system": d["is_system"],
                    "edit_scope": d["edit_scope"],
                },
            )
            codes = all_codes if d["perms"] == "*" else d["perms"]
            perms = []
            for code in codes:
                module, action = code.split(".", 1)
                perms.append(Permission.objects.get(module=module, action=action))
            role.permissions.set(perms)
            roles[role.code] = role

        users = {}
        for username, password, name, role_code in USER_DEFS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"display_name": name, "role": roles[role_code]},
            )
            if created:
                user.set_password(password)
                user.save()
            users[username] = user

        if not Note.objects.exists():
            n1 = Note.objects.create(
                title="Правила работы с конфиденциальными данными",
                body="Каждый сотрудник работает только с теми данными, которые нужны "
                     "для его задач (принцип наименьших привилегий). Доступ к "
                     "административным разделам выдаёт администратор.",
                author=users["admin"],
            )
            n2 = Note.objects.create(
                title="Чек-лист безопасной разработки",
                body="1. Только параметризованные запросы к БД.\n"
                     "2. Экранирование вывода и очистка ввода.\n"
                     "3. CSRF-токен на каждом изменяющем запросе.\n"
                     "4. Проверка прав на сервере, а не только в UI.",
                author=users["moderator"],
            )
            Note.objects.create(
                title="Заметка о встрече с поставщиком",
                body="Обсудили условия поставки и скидки. Детали — в договоре, "
                     "доступ к нему ограничен ролью.",
                author=users["user"],
            )
            Note.objects.create(
                title="Черновик: план миграции на PostgreSQL",
                body="Перенести БД с SQLite на PostgreSQL при росте нагрузки, "
                     "включить SSL-соединения и резервное копирование.",
                author=users["user2"],
            )
            Comment.objects.create(
                note=n1, author=users["user"],
                body="Принято. Доступ к договору запросил у администратора.",
            )
            Comment.objects.create(
                note=n2, author=users["moderator"],
                body="Добавил пункт про лимиты попыток входа.",
            )

        self.stdout.write(self.style.SUCCESS(
            f"Готово: {Permission.objects.count()} прав, {Role.objects.count()} роли, "
            f"{User.objects.count()} пользователей, {Note.objects.count()} заметок, "
            f"{Comment.objects.count()} комментариев."
        ))

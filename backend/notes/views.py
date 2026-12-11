from django.db.models import Q
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from core.models import Role
from core.permissions import require
from core.security import client_ip, detect_sqli, log_event, sanitize_text

from .models import Comment, Note
from .serializers import CommentSerializer, NoteSerializer

ACTION_PERMISSION = {
    "list": "view", "retrieve": "view",
    "create": "create",
    "update": "edit", "partial_update": "edit",
    "destroy": "delete",
}


class NoteViewSet(ModelViewSet):
    serializer_class = NoteSerializer

    def get_queryset(self):
        qs = Note.objects.select_related("author")
        # Поиск: ввод пользователя попадает в SQL ТОЛЬКО как параметр (%s),
        # поэтому инъекции вроде ' OR '1'='1 ищутся как обычный текст.
        query = self.request.query_params.get("search", "").strip()
        if query:
            signature = detect_sqli(query)
            if signature:
                log_event(kind="sqli", user=self.request.user, payload=query,
                          blocked=True,
                          details=f"Поиск заметок: {signature}; ввод обезврежен ORM",
                          ip=client_ip(self.request))
            qs = qs.filter(Q(title__icontains=query) | Q(body__icontains=query))
        return qs

    def get_permissions(self):
        return [IsAuthenticated(), require("notes", ACTION_PERMISSION[self.action])()]

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)
        if self.action in ("update", "partial_update", "destroy"):
            scope = request.user.role.edit_scope if request.user.role else Role.SCOPE_OWN
            if scope != Role.SCOPE_ALL and obj.author_id != request.user.id:
                log_event(kind="authz", user=request.user, blocked=True,
                          details=f"notes.{ACTION_PERMISSION[self.action]}: чужая заметка «{obj}»",
                          ip=client_ip(request))
                raise PermissionDenied("Можно изменять только собственные заметки")

    def perform_create(self, serializer):
        # Заголовок и текст заметки тоже очищаются от HTML
        title, sig_t = sanitize_text(serializer.validated_data.get("title", ""))
        body, sig_b = sanitize_text(serializer.validated_data.get("body", ""))
        if sig_t or sig_b:
            log_event(kind="xss", user=self.request.user,
                      payload=serializer.validated_data.get("title", "")[:300],
                      blocked=True, details=f"Создание заметки: {sig_t or sig_b}",
                      ip=client_ip(self.request))
        serializer.save(author=self.request.user, title=title or "Без названия", body=body)

    def perform_update(self, serializer):
        title, sig_t = sanitize_text(serializer.validated_data.get("title", ""))
        body, sig_b = sanitize_text(serializer.validated_data.get("body", ""))
        if sig_t or sig_b:
            log_event(kind="xss", user=self.request.user, blocked=True,
                      payload=(serializer.validated_data.get("title") or "")[:300],
                      details=f"Изменение заметки: {sig_t or sig_b}",
                      ip=client_ip(self.request))
        kwargs = {}
        if "title" in serializer.validated_data:
            kwargs["title"] = title or "Без названия"
        if "body" in serializer.validated_data:
            kwargs["body"] = body
        serializer.save(**kwargs)


class CommentViewSet(ModelViewSet):
    """Комментарии — главная поверхность хранимого XSS, поэтому ввод очищается."""
    serializer_class = CommentSerializer
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        qs = Comment.objects.select_related("author", "note")
        note_id = self.request.query_params.get("note")
        if note_id:
            qs = qs.filter(note_id=note_id)
        return qs

    def get_permissions(self):
        action = {"list": "view", "retrieve": "view",
                  "create": "comment", "destroy": "comment"}[self.action]
        return [IsAuthenticated(), require("notes", action)()]

    def list(self, request, *args, **kwargs):
        if not request.query_params.get("note"):
            raise ValidationError({"note": "Укажите идентификатор заметки (?note=)"})
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        raw = serializer.validated_data.get("body", "")
        clean, signature = sanitize_text(raw)
        if signature:
            log_event(kind="xss", user=self.request.user, payload=raw, blocked=True,
                      details=f"Комментарий: обнаружен {signature}, HTML удалён",
                      ip=client_ip(self.request))
        if not clean:
            raise ValidationError(
                {"body": "Содержимое отклонено: после очистки от HTML текст пуст"}
            )
        serializer.save(author=self.request.user, body=clean)

    def check_object_permissions(self, request, obj):
        super().check_object_permissions(request, obj)
        if self.action == "destroy":
            scope = request.user.role.edit_scope if request.user.role else Role.SCOPE_OWN
            if scope != Role.SCOPE_ALL and obj.author_id != request.user.id:
                log_event(kind="authz", user=request.user, blocked=True,
                          details="notes.comment: удаление чужого комментария",
                          ip=client_ip(request))
                raise PermissionDenied("Можно удалять только собственные комментарии")

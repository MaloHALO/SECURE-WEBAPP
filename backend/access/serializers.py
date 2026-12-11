from rest_framework import serializers

from core.models import Role, User


class RoleSerializer(serializers.ModelSerializer):
    permissions = serializers.SerializerMethodField()
    users_count = serializers.SerializerMethodField()

    class Meta:
        model = Role
        fields = ["id", "code", "name", "description", "color",
                  "is_system", "edit_scope", "permissions", "users_count"]

    def get_permissions(self, role) -> list[str]:
        return [perm.code for perm in role.permissions.all()]

    def get_users_count(self, role) -> int:
        return role.users.count()


class UserAdminSerializer(serializers.ModelSerializer):
    role_code = serializers.SlugRelatedField(
        slug_field="code", queryset=Role.objects.all(), source="role",
        allow_null=True, required=False,
    )
    role_name = serializers.SerializerMethodField()
    role_color = serializers.SerializerMethodField()
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = ["id", "username", "display_name", "role_code", "role_name",
                  "role_color", "is_active", "date_joined", "password"]

    def get_role_name(self, user) -> str:
        return user.role.name if user.role else "—"

    def get_role_color(self, user) -> str:
        return user.role.color if user.role else "#64748b"

    def create(self, validated_data):
        password = validated_data.pop("password", None) or "changeme123"
        user = User(**validated_data)
        user.set_password(password)  # PBKDF2-SHA256
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        user = super().update(instance, validated_data)
        if password:
            user.set_password(password)
            user.save()
        return user

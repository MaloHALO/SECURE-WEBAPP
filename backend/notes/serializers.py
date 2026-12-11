from rest_framework import serializers

from .models import Comment, Note


class NoteSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.name", read_only=True)
    comments_count = serializers.SerializerMethodField()

    class Meta:
        model = Note
        fields = ["id", "title", "body", "author", "author_name",
                  "created_at", "updated_at", "comments_count"]
        read_only_fields = ["author", "created_at", "updated_at"]

    def get_comments_count(self, note) -> int:
        return note.comments.count()


class CommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.name", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "note", "author", "author_name", "body", "created_at"]
        read_only_fields = ["author", "created_at"]

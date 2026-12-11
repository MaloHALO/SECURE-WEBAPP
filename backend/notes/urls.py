from rest_framework.routers import SimpleRouter

from .views import CommentViewSet, NoteViewSet

router = SimpleRouter()
router.register("comments", CommentViewSet, basename="comment")
router.register("", NoteViewSet, basename="note")

urlpatterns = router.urls

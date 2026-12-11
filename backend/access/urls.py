from django.urls import path

from .views import (
    RoleListView, SecurityEventListView, UserDetailView, UserListCreateView,
)

urlpatterns = [
    path("roles/", RoleListView.as_view()),
    path("users/", UserListCreateView.as_view()),
    path("users/<int:pk>/", UserDetailView.as_view()),
    path("events/", SecurityEventListView.as_view()),
]

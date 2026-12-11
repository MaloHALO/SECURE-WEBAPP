from django.urls import path

from .views import CsrfTokenView, LoginView, LogoutView, MeView, ModulesView

urlpatterns = [
    path("auth/csrf/", CsrfTokenView.as_view()),
    path("auth/login/", LoginView.as_view()),
    path("auth/logout/", LogoutView.as_view()),
    path("auth/me/", MeView.as_view()),
    path("modules/", ModulesView.as_view()),
]

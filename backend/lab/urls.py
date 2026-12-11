from django.urls import path

from .views import (
    BruteForceProbeView, CsrfProbeView, ProtectionsView, SqliProbeView, XssProbeView,
)

urlpatterns = [
    path("protections/", ProtectionsView.as_view()),
    path("xss/", XssProbeView.as_view()),
    path("sqli/", SqliProbeView.as_view()),
    path("csrf-probe/", CsrfProbeView.as_view()),
    path("bruteforce/", BruteForceProbeView.as_view()),
]

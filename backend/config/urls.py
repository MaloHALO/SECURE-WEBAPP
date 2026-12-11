from django.urls import include, path

from core.modules import get_modules

urlpatterns = [
    path("api/", include("core.urls")),
]

for module in get_modules():
    urlpatterns.append(
        path(f"api/{module['code']}/", include(f"{module['app']}.urls"))
    )

"""Реестр модулей: метаданные берутся из <app>.module.MODULE."""
from importlib import import_module

from django.conf import settings

_cache = None


def get_modules() -> list[dict]:
    global _cache
    if _cache is None:
        _cache = [import_module(f"{app}.module").MODULE for app in settings.MODULE_APPS]
    return _cache

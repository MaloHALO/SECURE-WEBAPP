"""SecureNotes — веб-приложение с защитой от XSS, SQL-инъекций, CSRF и RBAC.

Ключевые решения безопасности:
  * сессионная аутентификация + CSRF double-submit cookie (не токены в localStorage);
  * все запросы к БД — через параметризованный Django ORM;
  * пользовательский HTML полностью вычищается на сервере (sanitize_text);
  * ролевая модель + объектные правила, проверка на каждом запросе;
  * журнал безопасности фиксирует отражённые атаки;
  * защитные HTTP-заголовки и лимит попыток входа.
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = "dev-secret-key-not-for-production"
DEBUG = True
ALLOWED_HOSTS = ["*"]

MODULE_APPS = ["notes", "access", "lab"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "rest_framework",
    "corsheaders",
    "core",
    *MODULE_APPS,
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "core.middleware.DevCsrfMiddleware",          # CSRF с поправкой на dev-прокси
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "core.middleware.SecurityHeadersMiddleware",  # nosniff, CSP, frame-options...
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

AUTH_USER_MODEL = "core.User"

# Хеширование паролей: PBKDF2-SHA256 (штатный механизм Django)
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ── Cookies и сессии ───────────────────────────────────────────────────────
SESSION_COOKIE_HTTPONLY = True     # JS не может прочитать sessionid (защита от кражи через XSS)
SESSION_COOKIE_SAMESITE = "Lax"    # браузер не шлёт сессию в кросс-сайтовых POST
CSRF_COOKIE_HTTPONLY = False       # SPA читает csrftoken и кладёт его в заголовок (double-submit)
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 8
CSRF_FAILURE_VIEW = "core.views.csrf_failure"

# В production (DEBUG=False) дополнительно включить:
# SESSION_COOKIE_SECURE = True
# CSRF_COOKIE_SECURE = True
# SECURE_SSL_REDIRECT = True
# SECURE_HSTS_SECONDS = 31536000
# SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "core.auth.CsrfSessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
}

CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = True

LANGUAGE_CODE = "ru-ru"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

from os import getenv
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F403


EQUIPMENT_TEAM_MODE = True
DEBUG = False

SECRET_KEY = getenv("EQUIPMENT_SECRET_KEY", "")
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5 or SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("Set a strong EQUIPMENT_SECRET_KEY for the team site.")

origin = urlsplit(EQUIPMENT_PUBLIC_ORIGIN)
if origin.scheme != "https" or not origin.hostname:
    raise ImproperlyConfigured("Set EQUIPMENT_PUBLIC_ORIGIN to the team site's HTTPS address.")

ALLOWED_HOSTS = [f"[{origin.hostname}]" if ":" in origin.hostname else origin.hostname]
ROOT_URLCONF = "config.team_urls"

MIDDLEWARE = [
    *MIDDLEWARE[:1],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
]

STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31_536_000
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

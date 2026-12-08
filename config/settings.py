from ipaddress import ip_address
from os import getenv
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import URLValidator


BASE_DIR = Path(__file__).resolve().parent.parent

# These settings are for local demonstration.
SECRET_KEY = "local-development-placeholder"
DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]

EQUIPMENT_PUBLIC_ORIGIN = getenv("EQUIPMENT_PUBLIC_ORIGIN", "").strip()
if EQUIPMENT_PUBLIC_ORIGIN:
    origin_error = "EQUIPMENT_PUBLIC_ORIGIN must be an HTTP(S) origin without a path or credentials."
    try:
        URLValidator(schemes=["http", "https"])(EQUIPMENT_PUBLIC_ORIGIN)
        origin = urlsplit(EQUIPMENT_PUBLIC_ORIGIN)
        if origin.username is not None or origin.path not in ("", "/") or origin.query or origin.fragment:
            raise ValueError
        if origin.port == 0:
            raise ValueError
    except (ValidationError, ValueError):
        raise ImproperlyConfigured(origin_error) from None
    host = origin.hostname
    try:
        address = ip_address(host)
    except ValueError:
        address = None
    if address is not None and address.is_unspecified:
        raise ImproperlyConfigured(
            "EQUIPMENT_PUBLIC_ORIGIN must use an address reachable from the scanning device."
        )
    EQUIPMENT_PUBLIC_ORIGIN = f"{origin.scheme}://{origin.netloc}"
    ALLOWED_HOSTS.append(f"[{host}]" if ":" in host else host)

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "equipment",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
    },
}

LANGUAGE_CODE = "ru"
TIME_ZONE = "Europe/Moscow"
USE_TZ = True

STATIC_URL = "/static/"

DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

OPEN_METEO_API_KEY = getenv("OPEN_METEO_API_KEY", "")

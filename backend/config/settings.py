"""
Django settings for Debre Tabor City Transport Office
Driving License Registration, Renewal, and Management System.

Database strategy:
- Ready-to-use MySQL configuration via environment variables.
- Automatically falls back to SQLite if MySQL driver is missing or the
  local MySQL server is not reachable, so the project runs out-of-the-box.
"""

import os
import socket
import sys
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(env_path: Path) -> None:
    """Minimal .env loader (no external dependency required)."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-dt-transport-office-dev-key-change-in-production-2026",
)
DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() in ("1", "true", "yes")

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1,0.0.0.0,.onrender.com,.vercel.app,.pythonanywhere.com,.up.railway.app,.railway.app",
    ).split(",")
    if h.strip()
]
for _host_env in ("RENDER_EXTERNAL_HOSTNAME", "RAILWAY_PUBLIC_DOMAIN"):
    _host_val = os.environ.get(_host_env, "").strip()
    if _host_val and _host_val not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_host_val)
# Allow physical mobile devices on the same Wi-Fi/LAN to reach the dev server
if DEBUG and "*" not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append("*")

# Trust HTTPS proxy headers from Render / Vercel / cloud reverse proxies
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Application definition
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    # Local apps
    "accounts.apps.AccountsConfig",
    "licenses.apps.LicensesConfig",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# Database: MySQL configuration with automatic SQLite fallback
# ---------------------------------------------------------------------------
DB_ENGINE_PREF = os.environ.get("DB_ENGINE", "auto").lower()
MYSQL_NAME = os.environ.get("MYSQL_DATABASE", "debre_tabor_dlms")
MYSQL_USER = os.environ.get("MYSQL_USER", "root")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
MYSQL_HOST = os.environ.get("MYSQL_HOST", "127.0.0.1")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))


def _mysql_available(host: str, port: int) -> bool:
    """Return True if a MySQL Python driver exists and TCP port is reachable."""
    driver_ok = False
    try:
        import MySQLdb  # noqa: F401
        driver_ok = True
    except ImportError:
        try:
            import pymysql  # type: ignore

            pymysql.install_as_MySQLdb()
            driver_ok = True
        except ImportError:
            driver_ok = False

    if not driver_ok:
        return False

    try:
        with socket.create_connection((host, port), timeout=1.0):
            return True
    except OSError:
        return False


MYSQL_CONFIG = {
    "ENGINE": "django.db.backends.mysql",
    "NAME": MYSQL_NAME,
    "USER": MYSQL_USER,
    "PASSWORD": MYSQL_PASSWORD,
    "HOST": MYSQL_HOST,
    "PORT": str(MYSQL_PORT),
    "OPTIONS": {
        "charset": "utf8mb4",
        "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
    },
}

SQLITE_CONFIG = {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": BASE_DIR / "db.sqlite3",
}

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()

if DATABASE_URL:
    import dj_database_url  # type: ignore

    _is_sqlite_url = DATABASE_URL.startswith("sqlite")
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=600,
            ssl_require=not _is_sqlite_url and not DEBUG,
        )
    }
    ACTIVE_DB_BACKEND = "database_url"
elif DB_ENGINE_PREF == "sqlite":
    DATABASES = {"default": SQLITE_CONFIG}
    ACTIVE_DB_BACKEND = "sqlite"
elif DB_ENGINE_PREF == "mysql":
    if _mysql_available(MYSQL_HOST, MYSQL_PORT):
        DATABASES = {"default": MYSQL_CONFIG}
        ACTIVE_DB_BACKEND = "mysql"
    else:
        print(
            "[DB] WARNING: MySQL requested but unavailable on "
            f"{MYSQL_HOST}:{MYSQL_PORT}. Falling back to SQLite.",
            file=sys.stderr,
        )
        DATABASES = {"default": SQLITE_CONFIG}
        ACTIVE_DB_BACKEND = "sqlite"
else:
    if _mysql_available(MYSQL_HOST, MYSQL_PORT):
        DATABASES = {"default": MYSQL_CONFIG}
        ACTIVE_DB_BACKEND = "mysql"
    else:
        DATABASES = {"default": SQLITE_CONFIG}
        ACTIVE_DB_BACKEND = "sqlite"

# Custom User Model
AUTH_USER_MODEL = "accounts.User"

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 6}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Addis_Ababa"
USE_I18N = True
USE_TZ = True

# Static & Media files (WhiteNoise for cloud static serving)
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}
WHITENOISE_USE_FINDERS = DEBUG

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

# Upload limits (allow practical exam video evidence up to 100 MB)
DATA_UPLOAD_MAX_MEMORY_SIZE = 104857600  # 100 MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 20971520   # 20 MB

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Django REST Framework & SimpleJWT
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DATETIME_FORMAT": "%Y-%m-%dT%H:%M:%S%z",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=8),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# ---------------------------------------------------------------------------
# CORS & CSRF Settings (Local + Cloud Deployments)
# ---------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if o.strip()
]
CORS_ALLOWED_ORIGIN_REGEXES = [
    r"^https://.*\.onrender\.com$",
    r"^https://.*\.vercel\.app$",
    r"^https://.*\.pythonanywhere\.com$",
    r"^https://.*\.up\.railway\.app$",
    r"^https://.*\.railway\.app$",
    r"^http://localhost(:\d+)?$",
    r"^http://127\.0\.0\.1(:\d+)?$",
]
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CSRF_TRUSTED_ORIGINS",
        "https://*.onrender.com,https://*.vercel.app,https://*.pythonanywhere.com,https://*.up.railway.app,http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if o.strip()
]

# ---------------------------------------------------------------------------
# Email Configuration
# ---------------------------------------------------------------------------
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() in ("1", "true", "yes")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL", "noreply@debretabor-transport.gov.et"
)

# ---------------------------------------------------------------------------
# Chapa Payment Gateway (Sandbox) & OCR
# ---------------------------------------------------------------------------
CHAPA_SECRET_KEY = os.environ.get("CHAPA_SECRET_KEY", "CHASECK_TEST-SANDBOX-DEMO")
CHAPA_PUBLIC_KEY = os.environ.get("CHAPA_PUBLIC_KEY", "CHAPUBK_TEST-SANDBOX-DEMO")
CHAPA_API_URL = os.environ.get("CHAPA_API_URL", "https://api.chapa.co/v1")
CHAPA_WEBHOOK_SECRET = os.environ.get("CHAPA_WEBHOOK_SECRET", "dt-chapa-webhook-dev")
CHAPA_CALLBACK_URL = os.environ.get(
    "CHAPA_CALLBACK_URL", "http://127.0.0.1:8000/api/payments/chapa/callback/"
)
CHAPA_RETURN_URL = os.environ.get(
    "CHAPA_RETURN_URL", "http://localhost:5173/applicant/payments"
)

TESSERACT_CMD = os.environ.get("TESSERACT_CMD", "")

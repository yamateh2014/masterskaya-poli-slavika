import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
GENERATOR_DIR = Path(os.environ.get("PS_GENERATOR_DIR", "/opt/polislava-generator"))
SECRET_KEY = os.environ["PS_SECRET"]
ALLOWED_HOSTS = os.environ.get("PS_HOSTS", "localhost,127.0.0.1").split(",")
ROOT_URLCONF = "cabinet.views"
WSGI_APPLICATION = "cabinet.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "cabinet",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "cabinet.views.private",
]
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True, "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.messages.context_processors.messages",
        "django.contrib.auth.context_processors.auth",
    ]},
}]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
    "NAME": os.environ.get("PS_DATABASE", "/var/lib/polislava/orders.db"),
    "OPTIONS": {"timeout": 12, "transaction_mode": "IMMEDIATE"}}}
AUTH_PASSWORD_VALIDATORS = [{"NAME": "django.contrib.auth.password_validation." + name}
    for name in ("UserAttributeSimilarityValidator", "MinimumLengthValidator",
                 "CommonPasswordValidator", "NumericPasswordValidator")]
LANGUAGE_CODE = "ru"
TIME_ZONE = "Europe/Moscow"
USE_TZ = True
LOGIN_URL = "/cabinet/enter/"
DATA_UPLOAD_MAX_MEMORY_SIZE = 320000
DATA_UPLOAD_MAX_NUMBER_FIELDS = 18
SESSION_COOKIE_NAME = "ps_session"
CSRF_COOKIE_NAME = "ps_csrf"
SESSION_COOKIE_AGE = 7 * 86400
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_HTTPONLY = CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = os.getenv("PS_LOCAL") != "1"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

FILE_UPLOAD_MAX_MEMORY_SIZE = 524288
DATA_UPLOAD_MAX_NUMBER_FILES = 8

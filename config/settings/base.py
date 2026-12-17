import os
from pathlib import Path
import environ

env = environ.Env()
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env_file = BASE_DIR / ".env"
if env_file.exists():
    environ.Env.read_env(env_file)

SECRET_KEY = env("SECRET_KEY", default="unsafe-dev-secret-key")
DEBUG = env.bool("DEBUG", False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "rest_framework",
    "apps.accounts",
    "apps.shops",
    "apps.catalog",
    "apps.orders",
    "apps.payments",
    "apps.delivery",
    "apps.cashback",
    "apps.partners",
    "apps.dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.accounts.middleware.ReferralCaptureMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.shops.context_processors.region_context",
                "apps.orders.context_processors.cart_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
    )
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/cabinet/"
LOGOUT_REDIRECT_URL = "/"

# Celery
CELERY_BROKER_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = CELERY_BROKER_URL
CELERY_TIMEZONE = TIME_ZONE

# DRF
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticatedOrReadOnly",
    ],
}

# Biznes qoidalari
DEFAULT_MARKUP = env("DEFAULT_MARKUP", default="1.80")
DEFAULT_CASHBACK_PERCENT = env("DEFAULT_CASHBACK_PERCENT", default="10")
DEFAULT_PARTNER_PERCENT = env("DEFAULT_PARTNER_PERCENT", default="7")
CASHBACK_HOLD_DAYS = env.int("CASHBACK_HOLD_DAYS", default=7)
CASHBACK_EXPIRE_DAYS = env.int("CASHBACK_EXPIRE_DAYS", default=180)
ALLOW_SELF_REFERRAL = env.bool("ALLOW_SELF_REFERRAL", default=True)
ROUND_PRICE_STEP = env.int("ROUND_PRICE_STEP", default=1000)

# To'lov tizimlari
CLICK_SECRET_KEY = env("CLICK_SECRET_KEY", default="dev-click-secret")
CLICK_SERVICE_ID = env("CLICK_SERVICE_ID", default="1")
CLICK_MERCHANT_ID = env("CLICK_MERCHANT_ID", default="1")

PAYME_SECRET_KEY = env("PAYME_SECRET_KEY", default="dev-payme-secret")
PAYME_MERCHANT_ID = env("PAYME_MERCHANT_ID", default="1")

UZUM_SECRET_KEY = env("UZUM_SECRET_KEY", default="dev-uzum-secret")
UZUM_SERVICE_ID = env("UZUM_SERVICE_ID", default="1")

# SMS OTP
SMS_PROVIDER = env("SMS_PROVIDER", default="console")
SMS_OTP_TTL_SECONDS = env.int("SMS_OTP_TTL_SECONDS", default=300)
SMS_OTP_MAX_ATTEMPTS = env.int("SMS_OTP_MAX_ATTEMPTS", default=5)
SMS_RATE_LIMIT_SECONDS = env.int("SMS_RATE_LIMIT_SECONDS", default=60)

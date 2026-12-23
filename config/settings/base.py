import os
from pathlib import Path
import environ
from django.utils.translation import gettext_lazy as _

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
    # createsuperuser buyrug'ini 2FA bilan kengaytirish uchun auth dan oldin turadi
    "apps.backoffice",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "rest_framework",
    "apps.core",
    "apps.accounts",
    "apps.shops",
    "apps.catalog",
    "apps.orders",
    "apps.payments",
    "apps.delivery",
    "apps.cashback",
    "apps.partners",
    "apps.dashboard",
    "apps.faq",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.DomainRoutingMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "apps.core.middleware.SiteLocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.core.middleware.SiteIsolationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.accounts.middleware.ReferralCaptureMiddleware",
]

ROOT_URLCONF = "config.urls_public"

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
                "django.template.context_processors.i18n",
                "apps.shops.context_processors.region_context",
                "apps.orders.context_processors.cart_context",
                "apps.catalog.context_processors.favorites_context",
                "apps.core.context_processors.site_settings_context",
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

AUTHENTICATION_BACKENDS = [
    "apps.accounts.backends.CustomerAuthBackend",
    "apps.accounts.backends.StaffAuthBackend",
]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
]

# Domenlar va sessiya ajratish (host-only cookies!)
SESSION_COOKIE_DOMAIN = None
CSRF_COOKIE_DOMAIN = None
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # JS fetch/HTMX X-CSRFToken uchun

PUBLIC_HOSTS = env.list(
    "PUBLIC_HOSTS",
    default=["keshbekmarket.uz", "www.keshbekmarket.uz", "keshbekmarket.local", "localhost", "127.0.0.1", "testserver"],
)
ADMIN_HOSTS = env.list(
    "ADMIN_HOSTS",
    default=["adm.keshbekmarket.uz", "adm.keshbekmarket.local"],
)
PARTNER_HOSTS = env.list(
    "PARTNER_HOSTS",
    default=["partner.keshbekmarket.uz", "partner.keshbekmarket.local"],
)
CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=[
        "https://keshbekmarket.uz",
        "https://www.keshbekmarket.uz",
        "https://adm.keshbekmarket.uz",
        "https://partner.keshbekmarket.uz",
        "http://keshbekmarket.local:8000",
        "http://adm.keshbekmarket.local:8000",
        "http://partner.keshbekmarket.local:8000",
    ],
)

# Admin panel xavfsizligi
ENABLE_DJANGO_ADMIN = env.bool("ENABLE_DJANGO_ADMIN", default=False)
ADMIN_REQUIRE_2FA = env.bool("ADMIN_REQUIRE_2FA", default=True)
ADMIN_ALLOWED_IPS = env.list("ADMIN_ALLOWED_IPS", default=[])
ADMIN_LOGIN_MAX_ATTEMPTS = env.int("ADMIN_LOGIN_MAX_ATTEMPTS", default=5)
ADMIN_LOGIN_WINDOW_MINUTES = env.int("ADMIN_LOGIN_WINDOW_MINUTES", default=15)
ADMIN_SESSION_MAX_AGE = env.int("ADMIN_SESSION_MAX_AGE", default=8 * 3600)

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
]

LANGUAGE_CODE = "uz"
LANGUAGES = [
    ("uz", _("O'zbekcha")),
    ("ru", _("Русский")),
    ("en", _("English")),
]
LOCALE_PATHS = [BASE_DIR / "locale"]
LANGUAGE_COOKIE_NAME = "django_language"
LANGUAGE_COOKIE_AGE = 365 * 24 * 3600
LANGUAGE_COOKIE_SAMESITE = "Lax"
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
SMS_OTP_BLOCK_MINUTES = env.int("SMS_OTP_BLOCK_MINUTES", default=30)
SMS_RATE_LIMIT_SECONDS = env.int("SMS_RATE_LIMIT_SECONDS", default=120)  # 2 daqiqa cooldown
SMS_PHONE_LIMIT_COUNT = env.int("SMS_PHONE_LIMIT_COUNT", default=3)      # 30 daqiqada max 3 ta SMS
SMS_PHONE_LIMIT_MINUTES = env.int("SMS_PHONE_LIMIT_MINUTES", default=30)
DEBUG_OTP_CODE = env("DEBUG_OTP_CODE", default="123466")

import json
import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _load_dotenv(path):
    """Load environment values without overwriting already-set process variables."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


# Local overrides win over the shared .env defaults; real process environment
# values still win over both because _load_dotenv uses setdefault.
_load_dotenv(BASE_DIR / ".env.local")
_load_dotenv(BASE_DIR / ".env")


def env(key, default=None):
    return os.environ.get(key, default)


def env_list(key, default=""):
    return [v.strip() for v in env(key, default).split(",") if v.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-change-me")
AADHAAR_ENCRYPTION_KEY = env("AADHAAR_ENCRYPTION_KEY", "")
DEBUG = False
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    "silk",
    # local
    "apps.core",
    "apps.accounts",
    "apps.schools",
    "apps.academics",
    "apps.teachers",
    "apps.students",
    "apps.exams",
    "apps.attendance",
    "apps.campus",
    "apps.stre",
    "apps.subscriptions",
]

# Slow-query / N+1 investigation tool (django-silk). Off by default — turn it on
# temporarily (ENABLE_SILK=True) only while actively profiling, since recording every
# request's queries adds real overhead; never leave it on in normal production traffic.
ENABLE_SILK = env("ENABLE_SILK", "False") == "True"

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    # Must come right after SecurityMiddleware (WhiteNoise's own requirement). Needed
    # because runserver's --insecure flag (the only thing serving static files locally
    # before this) is being retired in favor of waitress, which doesn't serve static
    # files on its own.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "apps.core.error_middleware.RequestIdMiddleware",
    "apps.core.middleware.NoStoreApiMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.core.middleware.AdminSessionTimeoutMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.core.middleware.AdminSecurityHeadersMiddleware",
]
if ENABLE_SILK:
    MIDDLEWARE.insert(1, "silk.middleware.SilkyMiddleware")

# /silk/ shows every captured request's SQL queries, including duplicate/N+1 counts and
# timings — admin-only, and only reachable at all when ENABLE_SILK is on.
SILKY_AUTHENTICATION = True
SILKY_AUTHORISATION = True
SILKY_PERMISSIONS = lambda user: user.is_staff  # noqa: E731
SILKY_MAX_RECORDED_REQUESTS = 2000
SILKY_INTERCEPT_PERCENT = 100

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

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
            ]
        },
    }
]

_database_url = env("DATABASE_URL", "").strip()
if not _database_url.startswith(("postgres://", "postgresql://")):
    raise ImproperlyConfigured("Set DATABASE_URL to a PostgreSQL URL in backend/.env or the environment.")

DATABASES = {
    "default": dj_database_url.parse(
        # No PgBouncer in front of Postgres (max_connections=100, shared with
        # fast-backend/Celery) — each waitress worker thread holds its own persistent
        # connection while it's non-idle, so a long conn_max_age under real concurrency
        # keeps far more connections open than are actually doing work. 600s let an
        # idle thread pin a connection for 10 minutes; 60s still reuses it across a
        # burst of requests from the same thread but frees it back to Postgres quickly
        # once that thread goes idle.
        _database_url, conn_max_age=60
    )
}

AUTH_USER_MODEL = "accounts.User"

# Argon2 pehle: sabse strong hasher
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Compressed + content-hashed filenames, served directly by WhiteNoiseMiddleware
    # (no separate `collectstatic`-to-Nginx step needed for local/this deployment).
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------- DRF ----------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["apps.accounts.authentication.CookieJWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated", "apps.core.permissions.SubscriptionAccessPermission"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_CLASSES": [
        "apps.core.throttles.AtomicAnonRateThrottle",
        "apps.core.throttles.AtomicUserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
        "user": "300/min",
        "public_site_visitors": "60/min",
        "public_site_overview": "60/min",
        # Homepage polls this read-only endpoint from behind shared ingress IPs.
        # A low per-IP limit made normal visitors see an empty notice board after
        # the proxy returned 429, even though notices existed in the database.
        # Public homepage is served through the same Next.js proxy for all visitors;
        # keep a generous read budget while write/auth endpoints remain strict.
        "public_notices": "600/min",
        "public_teacher_directory": "60/min",
        "subscription_catalog": "120/min",
        "public_media": "240/min",
        "stre_public_info": "120/min",
        "stre_public_notices": "60/min",
        "stre_captcha": "60/min",
        "login": "10/min",
        "admin_login_otp": "20/min",
        "login_captcha": "60/min",
        "logout": "60/min",
        "csrf_bootstrap": "120/min",
        "session_refresh": "180/min",
        "registration_options": "60/min",
        "registration_create": "60/min",
        "verify": "30/min",
        "support": "10/hour",
        "website_feedback": "5/hour",
        "live_chat_message": "30/min",
        "admin_email": "10/hour",
        "stre": "150/hour",
        "stre_exam": "60/min",
        "stre_submit": "10/min",
        "stre_webhook": "600/hour",
        # OTP endpoints are a classic bot/abuse target (email bombing, code brute-forcing)
        # and get their own tight budgets, separate from general STRE browsing traffic.
        "stre_otp_send": "5/hour",
        # Recovery resends are already spaced by the OTP service's 60 second
        # cooldown. Allow a few retries per address while keeping email abuse
        # bounded; this scope is separate from registration OTP sends.
        "stre_recovery_otp_send_v2": "10/hour",
        "stre_otp_verify": "10/min",
        # Candidate login (registration no. + DOB password) is a credential-guessing
        # target — same tight budget as the staff `login` scope.
        "stre_candidate_login": "10/min",
        "stre_reset_confirm": "10/min",
        "registration_otp_send": "5/hour",
        "registration_otp_verify": "10/min",
    },
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Oshitech Education ERP API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# ---------- Session timeout ----------
# Itne minute kuch na karne par apne aap logout; aur login ke itne ghante baad dobara login zaroori
SESSION_IDLE_MINUTES = int(env("SESSION_IDLE_MINUTES", "30"))
SESSION_MAX_HOURS = int(env("SESSION_MAX_HOURS", "12"))

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    # Rotation ke saath har refresh par aage badhta hai = sliding idle timeout
    "REFRESH_TOKEN_LIFETIME": timedelta(minutes=SESSION_IDLE_MINUTES),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
}

# ---------- Cookie auth ----------
AUTH_COOKIE_ACCESS = "__Host-oshitech_access"
AUTH_COOKIE_REFRESH = "__Secure-oshitech_refresh"
AUTH_COOKIE_SECURE = True
AUTH_COOKIE_SAMESITE = "Lax"
AUTH_COOKIE_DOMAIN = env("AUTH_COOKIE_DOMAIN") or None
AUTH_REFRESH_COOKIE_PATH = "/api/v1/auth/"

# STRE candidate login is a separate, single-cookie JWT session (own name/claims so it
# can never be confused with a staff `User` token in IsStreAdmin-style checks) — one
# token, no refresh, valid for STRE_CANDIDATE_SESSION_HOURS (an exam-day session).
STRE_CANDIDATE_COOKIE = "__Host-stre_candidate"
STRE_CANDIDATE_SESSION_HOURS = 12

# ---------- CORS / CSRF ----------
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:3000")
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:3000")
CSRF_COOKIE_DOMAIN = env("CSRF_COOKIE_DOMAIN") or None
# Django's own session/CSRF cookies aren't used for API auth (that's the AUTH_COOKIE_* JWT
# cookies above) but admin login still relies on them — keep SameSite explicit rather than
# relying on Django's implicit default.
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = False  # frontend JS reads this to send X-CSRFToken (see frontend/src/lib/api.ts)

# ---------- Account lockout ----------
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15

# Sirf tab True karein jab Nginx/Cloudflare ke peeche ho (audit log IP ke liye)
USE_X_FORWARDED_FOR = env("USE_X_FORWARDED_FOR", "False") == "True"
TRUST_CLOUDFLARE_CLIENT_IP = env("TRUST_CLOUDFLARE_CLIENT_IP", "False") == "True"

ADMIN_URL = env("ADMIN_URL", "admin/")
RELEASE_VERSION = (env("RELEASE_VERSION", "local") or "local").strip()[:80]

# ---------- Celery ----------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", "redis://localhost:6379/0")
_broker = urlsplit(CELERY_BROKER_URL)
if os.name == "nt" and _broker.scheme == "redis" and _broker.hostname in ("localhost", "127.0.0.1", "::1"):
    CELERY_BROKER_TRANSPORT = "config.redis_compat:Transport"
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")
CELERY_BEAT_SCHEDULE = {
    "stre-payment-sync-every-two-minutes": {
        "task": "apps.stre.tasks.sync_stre_payments",
        "schedule": 120.0,
    },
    "school-fee-reconciliation": {
        "task": "apps.campus.tasks.reconcile_school_fee_checkouts",
        "schedule": 120.0,
    },
    "purge-closed-website-chats-every-30-seconds": {
        "task": "apps.core.tasks.purge_expired_website_chats",
        "schedule": 30.0,
    },
    "send-family-notification-emails-every-minute": {
        "task": "apps.core.tasks.send_pending_student_parent_notification_emails",
        "schedule": 60.0,
    },
    "publish-due-family-notifications-every-five-minutes": {
        "task": "apps.core.tasks.create_due_student_parent_notifications",
        "schedule": 300.0,
    },
    "deliver-communication-messages-every-minute": {
        "task": "apps.core.tasks.deliver_scheduled_communications",
        "schedule": 60.0,
    },
    "deliver-scheduled-reports-every-minute": {
        "task": "apps.core.tasks.deliver_scheduled_reports",
        "schedule": 60.0,
    },
    "purge-expired-import-credentials-every-hour": {
        "task": "apps.students.tasks.purge_expired_import_credentials",
        "schedule": 3600.0,
    },
    "purge-expired-stre-security-records-every-hour": {
        "task": "apps.stre.tasks.purge_expired_security_records",
        "schedule": 3600.0,
    },
    "phonepe-subscription-renewals-hourly": {
        "task": "apps.subscriptions.tasks.renew_phonepe_subscriptions",
        "schedule": 3600.0,
    },
    "subscription-expiry-reminders-daily": {
        "task": "apps.subscriptions.tasks.send_subscription_expiry_reminders",
        "schedule": 86400.0,
    },
}

SENTRY_DSN = (env("SENTRY_DSN", "") or "").strip()
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    def _sanitize_sentry_event(event, hint):
        request = event.get("request")
        if isinstance(request, dict):
            for key in ("cookies", "data", "query_string"):
                request.pop(key, None)
            url = request.get("url")
            if isinstance(url, str):
                request["url"] = url.split("?", 1)[0]
            headers = request.get("headers")
            if isinstance(headers, dict):
                request["headers"] = {
                    key: value for key, value in headers.items()
                    if key.lower() not in {"authorization", "cookie", "set-cookie", "x-csrftoken"}
                }
        return event

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[DjangoIntegration()],
        send_default_pii=False,
        before_send=_sanitize_sentry_event,
    )


# ---------- Public site / email ----------
SITE_URL = env("SITE_URL", "https://oshitech.in")  # public links in emails
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "Oshitech <admin@oshitech.in>")
# Sender per mail type; each falls back to DEFAULT_FROM_EMAIL when not set.
STRE_FROM_EMAIL = env("STRE_FROM_EMAIL", "") or DEFAULT_FROM_EMAIL  # STRE candidate mails
NOREPLY_FROM_EMAIL = env("NOREPLY_FROM_EMAIL", "") or DEFAULT_FROM_EMAIL  # OTP, password, alerts, reports
# Replies to noreply mails go here instead of an unread inbox.
NOREPLY_REPLY_TO = env("NOREPLY_REPLY_TO", "support@oshitech.in")
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "smtpout.secureserver.net")
EMAIL_PORT = int(env("EMAIL_PORT", "465"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env("EMAIL_USE_TLS", "False").strip().lower() in {"1", "true", "yes", "on"}
EMAIL_USE_SSL = env("EMAIL_USE_SSL", "True").strip().lower() in {"1", "true", "yes", "on"}
EMAIL_TIMEOUT = 15

# Keep application errors on disk as well as in the hosting console.
# Set BACKEND_LOG_DIR to a persistent mounted directory on hosted deployments.
from pathlib import Path
import logging

LOG_DIR = Path(env("BACKEND_LOG_DIR", str(Path(BASE_DIR) / "logs")))
LOG_DIR.mkdir(parents=True, exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "backend": {
            "format": "%(asctime)s %(levelname)s [%(name)s] %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": "INFO",
            "formatter": "backend",
        },
        "error_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "backend-errors.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
            "encoding": "utf-8",
            "level": "ERROR",
            "formatter": "backend",
        },
    },
    "root": {
        "handlers": ["console", "error_file"],
        "level": "INFO",
    },
}

# ---------- STRE exam fee payment ----------
# Razorpay keys set hon to online payment; warna UPI ID par pay karke transaction ID submit hota hai.
RAZORPAY_KEY_ID = env("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = env("RAZORPAY_KEY_SECRET", "")
STRE_UPI_ID = env("STRE_UPI_ID", "")
# Cashfree Payment Form link (backup: candidate form se pay karke Payment ID submit kare, admin verify kare)
STRE_PAYMENT_FORM_URL = env("STRE_PAYMENT_FORM_URL", "")
# link = sirf Cashfree payment link (form) dikhe; online = sirf site par checkout; both = dono.
# Khali chhodo to: payment link set hai to "link", warna "online".
STRE_PAYMENT_MODE = env("STRE_PAYMENT_MODE", "").strip().lower()
# Cashfree Payment Gateway (priority: Cashfree > Razorpay > UPI manual)
CASHFREE_APP_ID = env("CASHFREE_APP_ID", "")
CASHFREE_SECRET_KEY = env("CASHFREE_SECRET_KEY", "")
CASHFREE_ENV = env("CASHFREE_ENV", "")  # production / sandbox (khali = secret key se pata lagao)
CASHFREE_NOTIFY_URL = env("CASHFREE_NOTIFY_URL", "")  # https://<backend-domain>/api/v1/stre/pay/cashfree-webhook/
CASHFREE_SUBSCRIPTION_NOTIFY_URL = env("CASHFREE_SUBSCRIPTION_NOTIFY_URL", "")
SCHOOL_FEE_CASHFREE_ACCOUNTS = json.loads(env("SCHOOL_FEE_CASHFREE_ACCOUNTS") or "{}")
# PhonePe Business (Standard Checkout v2). Set ho to PhonePe pehle, Cashfree backup.
PHONEPE_CLIENT_ID = env("PHONEPE_CLIENT_ID", "")
PHONEPE_CLIENT_SECRET = env("PHONEPE_CLIENT_SECRET", "")
PHONEPE_CLIENT_VERSION = env("PHONEPE_CLIENT_VERSION", "1")
PHONEPE_ENV = env("PHONEPE_ENV", "production").strip().lower()  # production / sandbox
# Webhook: PhonePe dashboard > Developer Settings > Webhook me jo username/password daala.
# ERP plans (Autopay) PhonePe par tabhi jab PhonePe ne merchant ke liye Autopay/Subscription chalu kiya ho;
# tab tak plans Cashfree se hi chalte hain.
PHONEPE_AUTOPAY_ENABLED = env("PHONEPE_AUTOPAY_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")
PHONEPE_WEBHOOK_USERNAME = env("PHONEPE_WEBHOOK_USERNAME", "")
PHONEPE_WEBHOOK_PASSWORD = env("PHONEPE_WEBHOOK_PASSWORD", "")
# Har school ki apni PhonePe merchant: {"<school_id>": {"client_id", "client_secret", "client_version", "mode",
# "webhook_username", "webhook_password"}} — fee ka paisa seedha school ke account me jata hai.
SCHOOL_FEE_PHONEPE_ACCOUNTS = json.loads(env("SCHOOL_FEE_PHONEPE_ACCOUNTS") or "{}")
STRE_PAYEE_NAME = env("STRE_PAYEE_NAME", "STRE Exam Cell")

# Cloudflare Turnstile ("I'm not a robot" check). Default values are Cloudflare's
# published always-pass test keys for local dev; set real keys in .env for production.
# https://developers.cloudflare.com/turnstile/troubleshooting/testing/
TURNSTILE_SITE_KEY = env("TURNSTILE_SITE_KEY", "1x00000000000000000000AA")
TURNSTILE_SECRET_KEY = env("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")

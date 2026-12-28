"""Isolated load-test environment: own database (erp_staging), own Redis DB index, own
ports — lets us push real concurrency numbers (thousands of requests) without touching
the live database or risking the real visitor-facing stack. Never point this at the
production DATABASE_URL."""
from urllib.parse import urlsplit

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

from .dev import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
SITE_URL = "https://localhost:8444"
CORS_ALLOWED_ORIGINS = ["https://localhost:8444", "https://127.0.0.1:8444"]
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS
USE_X_FORWARDED_HOST = False
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_DOMAIN = None
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_DOMAIN = None
AUTH_COOKIE_SECURE = True
AUTH_COOKIE_ACCESS = "__Host-oshitech_access"
AUTH_COOKIE_REFRESH = "__Secure-oshitech_refresh"
AUTH_COOKIE_DOMAIN = None

TURNSTILE_SITE_KEY = "1x00000000000000000000AA"
TURNSTILE_SECRET_KEY = "1x0000000000000000000000000000000AA"

# Matches prod's trust of CF-Connecting-IP, so a load test sending distinct values of
# that header is rate-limited per simulated client the same way real distinct visitors
# would be — not all bucketed under one IP (127.0.0.1) like an untrusted local test is.
TRUST_CLOUDFLARE_CLIENT_IP = True

CELERY_WORKER_ENABLE_REMOTE_CONTROL = False

# Same Postgres server as production (so real pooling/connection-limit behavior is
# representative), but a separate database — load-test writes/row counts never touch
# production data.
_url = env("STAGING_DATABASE_URL", "")
if not _url:
    raise ImproperlyConfigured("Set STAGING_DATABASE_URL to the dedicated erp_staging database.")
_db = dj_database_url.parse(_url, conn_max_age=0)
if (_db["ENGINE"] != "django.db.backends.postgresql"
        or _db["NAME"] != "erp_staging"
        or _db["NAME"] == DATABASES["default"]["NAME"]
        or _db.get("OPTIONS")):
    raise ImproperlyConfigured("Staging requires a separate erp_staging PostgreSQL database without URL options.")
DATABASES = {"default": _db}

# Redis DB index 3 (prod/local_stack use 2) — separate key space for cache, sessions,
# and rate limits, so a load test's rate-limit counters can't throttle real traffic
# and vice versa.
_STAGING_REDIS_URL = env("STAGING_REDIS_CACHE_URL", "redis://localhost:6379/3")  # noqa: F405
_cache = urlsplit(_STAGING_REDIS_URL)
if _cache.scheme not in ("redis", "rediss") or _cache.path != "/3" or _cache.query:
    raise ImproperlyConfigured("Use a dedicated staging Redis cache on database 3.")
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": _STAGING_REDIS_URL,
        "KEY_PREFIX": "oshitech-staging",
        "TIMEOUT": 300,
    }
}
# Load tests must never dispatch to production workers or payment services.
CELERY_BROKER_URL = "memory://"
CELERY_BROKER_TRANSPORT = "memory"
CELERY_RESULT_BACKEND = "cache+memory://"
CELERY_BEAT_SCHEDULE = {}
CELERY_TASK_ALWAYS_EAGER = True
EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"
EMAIL_HOST_USER = EMAIL_HOST_PASSWORD = ""
MEDIA_ROOT = BASE_DIR / "media-staging"
RAZORPAY_KEY_ID = RAZORPAY_KEY_SECRET = ""
CASHFREE_APP_ID = CASHFREE_SECRET_KEY = ""
CASHFREE_NOTIFY_URL = CASHFREE_SUBSCRIPTION_NOTIFY_URL = ""
SCHOOL_FEE_CASHFREE_ACCOUNTS = {}
STRE_PAYMENT_FORM_URL = STRE_UPI_ID = ""

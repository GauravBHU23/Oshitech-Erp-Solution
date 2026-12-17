"""Isolated load-test environment: own database (erp_staging), own Redis DB index, own
ports — lets us push real concurrency numbers (thousands of requests) without touching
the live database or risking the real visitor-facing stack. Never point this at the
production DATABASE_URL."""
import dj_database_url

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
DATABASES = {
    "default": dj_database_url.config(
        env="STAGING_DATABASE_URL",
        default="postgresql://erp:pass%402580@localhost:5432/erp_staging",
        conn_max_age=60,
    )
}

# Redis DB index 3 (prod/local_stack use 2) — separate key space for cache, sessions,
# and rate limits, so a load test's rate-limit counters can't throttle real traffic
# and vice versa.
_STAGING_REDIS_URL = env("STAGING_REDIS_CACHE_URL", "redis://localhost:6379/3")  # noqa: F405
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": _STAGING_REDIS_URL,
        "KEY_PREFIX": "oshitech-staging",
        "TIMEOUT": 300,
    }
}
CELERY_BROKER_URL = env("STAGING_CELERY_BROKER_URL", "redis://localhost:6379/4")  # noqa: F405

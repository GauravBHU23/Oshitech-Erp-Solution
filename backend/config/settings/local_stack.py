"""Local full-stack settings with loopback-only hosts and secure browser cookies."""

from .dev import *  # noqa: F403

DEBUG = False
# LOCAL_STACK_EXTRA_HOSTS: set only by start-local.ps1's -ExposeToLan (comma-separated
# LAN IPs) so a phone/device on the same Wi-Fi/LAN can reach this stack for mobile-app
# testing. Empty/unset keeps this loopback-only, matching every other environment.
_extra_hosts = env_list("LOCAL_STACK_EXTRA_HOSTS", "")  # noqa: F405
# LOCAL_STACK_TUNNEL_HOST: set only when a public tunnel (e.g. a Cloudflare quick
# tunnel) fronts this stack so a phone on any network (not just the same LAN) can
# reach it. Unlike LAN IPs, a tunnel hostname serves on the standard HTTPS port
# (443, implicit), not :8443.
_tunnel_host = env("LOCAL_STACK_TUNNEL_HOST", "")  # noqa: F405
ALLOWED_HOSTS = ["localhost", "127.0.0.1"] + _extra_hosts + ([_tunnel_host] if _tunnel_host else [])
SITE_URL = "https://localhost:8443"
CORS_ALLOWED_ORIGINS = [
    "https://localhost:8443",
    "https://127.0.0.1:8443",
] + [f"https://{host}:8443" for host in _extra_hosts]
if _tunnel_host:
    CORS_ALLOWED_ORIGINS.append(f"https://{_tunnel_host}")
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

# Use Cloudflare's published test keys only for this loopback-only stack.
TURNSTILE_SITE_KEY = "1x00000000000000000000AA"
TURNSTILE_SECRET_KEY = "1x0000000000000000000000000000000AA"

# The local Windows Redis 5 service does not support ZADD GT used by expiring
# Celery remote-control queues. A single local worker does not need that control plane.
CELERY_WORKER_ENABLE_REMOTE_CONTROL = False

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_CACHE_URL", "redis://localhost:6379/2"),  # noqa: F405
        "KEY_PREFIX": "oshitech",
        "TIMEOUT": 300,
    }
}

"""Settings — mirrors backend/config/settings/base.py 1:1 (same env var names,
same defaults) so both backends read the same .env files without surprises."""
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DJANGO_BACKEND_DIR = BASE_DIR.parent / "backend"


class Settings(BaseSettings):
    # fast-backend has no .env of its own — it reads the Django backend's real env files
    # directly, so both backends always share one source of truth for DATABASE_URL,
    # REDIS_CACHE_URL, secrets, etc. Later files override earlier ones, so .env.local
    # (if present) wins over .env, matching backend/config/settings' own precedence.
    model_config = SettingsConfigDict(
        env_file=(
            str(DJANGO_BACKEND_DIR / ".env"),
            str(DJANGO_BACKEND_DIR / ".env.local"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---------- Core ----------
    django_secret_key: str = "dev-insecure-change-me"
    aadhaar_encryption_key: str = ""
    debug: bool = False
    allowed_hosts: str = "localhost,127.0.0.1"
    release_version: str = "local"

    database_url: str = f"postgresql://erp:erp_password@localhost:5432/erp"

    # ---------- Session / JWT ----------
    session_idle_minutes: int = 30
    session_max_hours: int = 12
    access_token_lifetime_minutes: int = 15

    # ---------- Cookie auth ----------
    auth_cookie_access: str = "__Host-oshitech_access"
    auth_cookie_refresh: str = "__Secure-oshitech_refresh"
    auth_cookie_secure: bool = True
    auth_cookie_samesite: str = "lax"
    auth_cookie_domain: str | None = None
    auth_refresh_cookie_path: str = "/api/v1/auth/"

    # ---------- STRE candidate portal login (separate from staff auth above) ----------
    stre_candidate_cookie: str = "__Host-stre_candidate"
    stre_candidate_session_hours: int = 12

    # ---------- CORS / CSRF ----------
    cors_allowed_origins: str = "http://localhost:3000"
    csrf_trusted_origins: str = "http://localhost:3000"
    csrf_cookie_domain: str | None = None
    csrf_cookie_samesite: str = "lax"
    session_cookie_samesite: str = "lax"

    # ---------- Account lockout ----------
    max_failed_logins: int = 5
    lockout_minutes: int = 15

    admin_url: str = "admin/"

    # ---------- Media storage ----------
    # Same disk location as Django's MEDIA_ROOT (backend/config/settings/base.py) —
    # in Docker both backends mount the same `mediafiles` volume at this relative path.
    media_root: str = str(DJANGO_BACKEND_DIR / "media")

    # ---------- Redis ----------
    redis_cache_url: str = "redis://localhost:6379/2"
    sentry_dsn: str = ""

    # ---------- Public site / email ----------
    site_url: str = "https://oshitech.in"
    default_from_email: str = "Oshitech <admin@oshitech.in>"
    # Sender per mail type; empty means default_from_email.
    stre_from_email: str = ""  # STRE candidate mails
    noreply_from_email: str = ""  # OTP, password, alerts, reports
    noreply_reply_to: str = "support@oshitech.in"  # replies to noreply mails
    email_host: str = "smtpout.secureserver.net"
    email_port: int = 465
    email_host_user: str = ""
    email_host_password: str = ""
    email_use_tls: bool = False
    email_use_ssl: bool = True

    # ---------- STRE payments ----------
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    stre_upi_id: str = ""
    stre_payment_form_url: str = ""
    stre_payment_mode: str = ""
    cashfree_app_id: str = ""
    cashfree_secret_key: str = ""
    cashfree_env: str = ""
    cashfree_notify_url: str = ""
    cashfree_subscription_notify_url: str = ""
    stre_payee_name: str = "STRE Exam Cell"
    # Per-school Cashfree sub-merchant accounts for online fee payments — JSON object
    # {school_id: {mode, app_id, secret_key}}, same env var Django reads.
    school_fee_cashfree_accounts: str = "{}"
    phonepe_client_id: str = ""
    phonepe_client_secret: str = ""
    phonepe_client_version: str = "1"
    phonepe_env: str = "production"
    phonepe_autopay_enabled: bool = False
    phonepe_webhook_username: str = ""
    phonepe_webhook_password: str = ""
    school_fee_phonepe_accounts: str = "{}"

    # ---------- Cloudflare Turnstile ----------
    # Defaults are Cloudflare's published always-pass test keys for local dev.
    # https://developers.cloudflare.com/turnstile/troubleshooting/testing/
    turnstile_site_key: str = "1x00000000000000000000AA"
    turnstile_secret_key: str = "1x0000000000000000000000000000000AA"

    @property
    def allowed_hosts_list(self) -> list[str]:
        return [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]

    @property
    def cors_allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def csrf_trusted_origins_list(self) -> list[str]:
        return [o.strip() for o in self.csrf_trusted_origins.split(",") if o.strip()]

    @property
    def school_fee_phonepe_accounts_dict(self) -> dict:
        import json

        try:
            data = json.loads(self.school_fee_phonepe_accounts or "{}")
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    @property
    def school_fee_cashfree_accounts_dict(self) -> dict:
        import json

        try:
            return json.loads(self.school_fee_cashfree_accounts or "{}")
        except ValueError:
            return {}


@lru_cache
def get_settings() -> Settings:
    return Settings()


def validate_production_security(settings: Settings | None = None) -> None:
    """Refuse to start FastAPI with signing keys or browser auth flags left unsafe."""
    current = settings or get_settings()
    if current.debug:
        return
    if len(current.django_secret_key) < 50 or current.django_secret_key.startswith(("dev-insecure", "change-me")):
        raise RuntimeError("Production FastAPI requires the same strong DJANGO_SECRET_KEY as Django (50+ characters).")
    if not current.auth_cookie_secure:
        raise RuntimeError("Production authentication cookies must use Secure.")
    if current.auth_cookie_domain:
        raise RuntimeError("Production authentication cookies must be host-only; leave AUTH_COOKIE_DOMAIN unset.")
    if not current.allowed_hosts_list or "*" in current.allowed_hosts_list:
        raise RuntimeError("Production FastAPI requires explicit allowed hosts.")
    if not current.database_url.startswith(("postgres://", "postgresql://", "postgresql+asyncpg://")):
        raise RuntimeError("Production FastAPI must use PostgreSQL.")
    if not current.cors_allowed_origins_list or any(urlsplit(origin).scheme != "https" for origin in current.cors_allowed_origins_list):
        raise RuntimeError("Production CORS origins must be explicit HTTPS origins.")

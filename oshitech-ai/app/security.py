from __future__ import annotations

import hashlib
import hmac
import re
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

from fastapi import Depends, Header, HTTPException, Request, status

from .config import Settings, get_settings

# ---------- PII Redaction ----------
# Never allow raw Aadhaar, payment cards, emails, phone numbers, or OTP/password secrets
# to leave to any LLM (even local logs or fallback cloud APIs).
_AADHAAR_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SECRET_KV_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|otp|pin|cvv|secret|token)\s*[:=]\s*([^\s,;]+)"
)


def mask_pii(text: str) -> Tuple[str, bool]:
    """Redact common Indian PII & credentials. Returns (sanitized_text, was_masked)."""
    if not text:
        return text, False
    original = text
    text = _SECRET_KV_RE.sub(lambda m: f"{m.group(1)}=[REDACTED]", text)
    text = _CARD_RE.sub("[CARD_REDACTED]", text)
    text = _AADHAAR_RE.sub("[AADHAAR_REDACTED]", text)
    text = _PHONE_RE.sub("[PHONE_REDACTED]", text)
    text = _EMAIL_RE.sub("[EMAIL_REDACTED]", text)
    return text, (text != original)


# ---------- API Key Auth ----------
def _constant_time_equal(a: str, b: str) -> bool:
    da = hashlib.sha256(a.encode("utf-8")).digest()
    db = hashlib.sha256(b.encode("utf-8")).digest()
    return hmac.compare_digest(da, db)


_INSECURE_PLACEHOLDER_KEYS = {
    "change-me-to-a-long-random-secret",
    "changeme",
    "your-api-key",
    "secret",
}


def verify_api_key(
    x_ai_api_key: str | None = Header(default=None, alias="X-AI-API-Key"),
    settings: Settings = Depends(get_settings),
) -> None:
    expected = (settings.ai_service_api_key or "").strip()
    if not expected:
        if settings.is_production:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AI_SERVICE_API_KEY must be configured in production.",
            )
        # Dev mode without key configured
        return
    if settings.is_production and expected.lower() in _INSECURE_PLACEHOLDER_KEYS:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Default placeholder AI_SERVICE_API_KEY is not allowed in production.",
        )
    if not x_ai_api_key or not _constant_time_equal(x_ai_api_key.strip(), expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-AI-API-Key header.",
        )


# ---------- Lightweight Per-IP Rate Limiter ----------
class InMemoryRateLimiter:
    """Sliding 60-second window per client IP (good for single-process AI gateway)."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str, limit_per_minute: int) -> bool:
        if limit_per_minute <= 0:
            return True
        now = time.monotonic()
        cutoff = now - 60.0
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit_per_minute:
            return False
        bucket.append(now)
        return True

    def reset(self) -> None:
        self._hits.clear()


rate_limiter = InMemoryRateLimiter()


_TRUSTED_LOOPBACK_PROXIES = {"127.0.0.1", "::1", "localhost"}


def client_ip(request: Request) -> str:
    """
    Resolve client IP safely: trust CF-Connecting-IP / X-Forwarded-For ONLY when
    the immediate socket peer is a local loopback proxy (e.g. cloudflared).
    """
    peer = request.client.host if request.client else "unknown"
    if peer in _TRUSTED_LOOPBACK_PROXIES:
        cf_ip = request.headers.get("CF-Connecting-IP")
        if cf_ip:
            return cf_ip.strip()
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return peer


def enforce_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    ip = client_ip(request)
    if not rate_limiter.check(ip, settings.ai_rate_limit_per_minute):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many AI requests. Please wait a minute and try again.",
        )

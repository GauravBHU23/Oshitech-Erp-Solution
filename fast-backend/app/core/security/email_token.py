"""Signed, expiring email-verification token — equivalent to Django's
signing.dumps()/signing.loads() usage in apps/stre/security.py's
make_email_token/check_email_token. Not required to be byte-compatible with
Django's token format: this token is only ever generated and verified by
fast-backend itself within one request flow (verify-OTP -> submit-registration),
never read by the other backend."""
import base64
import hashlib
import hmac
import json
import time

from app.config import get_settings


class EmailTokenError(Exception):
    pass


def _key(salt: str) -> bytes:
    return hmac.new(get_settings().django_secret_key.encode(), salt.encode(), hashlib.sha256).digest()


def make_email_token(email: str, *, salt: str) -> str:
    payload = json.dumps({"e": email.lower(), "t": int(time.time())}, separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(payload).rstrip(b"=")
    signature = hmac.new(_key(salt), body, hashlib.sha256).digest()
    sig = base64.urlsafe_b64encode(signature).rstrip(b"=")
    return f"{body.decode()}.{sig.decode()}"


def check_email_token(email: str, token: str, *, salt: str, max_age_seconds: int) -> None:
    if not token or "." not in token:
        raise EmailTokenError("Please verify your email with the OTP before submitting.")
    body_b64, _, sig_b64 = token.rpartition(".")
    try:
        body = base64.urlsafe_b64decode(body_b64 + "==")
        signature = base64.urlsafe_b64decode(sig_b64 + "==")
    except (ValueError, Exception):  # noqa: BLE001 — malformed base64
        raise EmailTokenError("Please verify your email with the OTP before submitting.") from None
    expected = hmac.new(_key(salt), body_b64.encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(expected, signature):
        raise EmailTokenError("Please verify your email with the OTP before submitting.")
    try:
        payload = json.loads(body)
    except ValueError:
        raise EmailTokenError("Please verify your email with the OTP before submitting.") from None
    if time.time() - payload.get("t", 0) > max_age_seconds:
        raise EmailTokenError("Email verification expired. Please verify your email again.")
    if payload.get("e") != (email or "").lower():
        raise EmailTokenError("The email was changed after verification. Please verify the new email.")

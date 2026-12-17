"""Port of backend/apps/accounts/admin_mfa.py — TOTP (RFC 6238, 30s step, 6-digit)
two-factor enrollment for school_admin/super_admin, plus the verify_admin_factor()
check the login route calls. Secrets are Fernet-encrypted at rest using a key
derived from the same DJANGO_SECRET_KEY Django uses, so either backend can read
rows the other wrote.

Setup state (an unconfirmed secret, between "request a QR code" and "confirm the
6-digit code") lives in Redis with a 600s TTL, matching Django's cache.set(...,
timeout=600) — never written to Postgres until the user proves they can generate
a valid code."""
import base64
import hashlib
import hmac
import re
import secrets
import time

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import AdminAuthenticator, User
from app.config import Settings, get_settings
from app.core.audit import log_action
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.roles import Role
from app.core.security.passwords import verify_password
from app.core.security.sessions import get_redis

MFA_ROLES = (Role.SCHOOL_ADMIN.value, Role.SUPER_ADMIN.value)
_SETUP_TTL_SECONDS = 600
_MAX_SETUP_ATTEMPTS = 5

router = APIRouter(tags=["admin-mfa"])


def _cipher(settings: Settings) -> Fernet:
    key = hmac.digest(settings.django_secret_key.encode(), b"oshitech-admin-authenticator-v1", hashlib.sha256)
    return Fernet(base64.urlsafe_b64encode(key))


def code_for_step(secret: bytes, step: int) -> str:
    digest = hmac.digest(base64.b32decode(secret), step.to_bytes(8, "big"), "sha1")
    offset = digest[-1] & 15
    value = int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


def matching_step(secret: bytes, code: str) -> int | None:
    if not re.fullmatch(r"[0-9]{6}", code):
        return None
    current = int(time.time()) // 30
    for step in (current, current - 1, current + 1):
        if hmac.compare_digest(code_for_step(secret, step), code):
            return step
    return None


def _recovery_hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


async def verify_admin_factor(db: AsyncSession, settings: Settings, user: User, code: str) -> bool:
    """True if `user` doesn't need a factor, or the factor checks out (TOTP code
    or a one-time recovery code, consumed on use). False means the login attempt
    must be rejected."""
    if user.role not in MFA_ROLES:
        return True
    factor = (await db.execute(select(AdminAuthenticator).where(AdminAuthenticator.user_id == user.id).with_for_update())).scalar_one_or_none()
    if factor is None:
        return True

    normalized = code.strip().upper()
    if re.fullmatch(r"[A-F0-9]{16}", normalized):
        digest = _recovery_hash(normalized)
        for existing in factor.recovery_hashes:
            if hmac.compare_digest(existing, digest):
                factor.recovery_hashes = [h for h in factor.recovery_hashes if h != existing]
                await db.flush()
                return True
        return False

    try:
        secret = _cipher(settings).decrypt(bytes(factor.encrypted_secret))
    except InvalidToken:
        return False
    step = matching_step(secret, code.strip())
    if step is None or step <= factor.last_step:
        return False
    factor.last_step = step
    await db.flush()
    return True


def _check_role(current: AuthenticatedUser) -> None:
    if current.user.role not in MFA_ROLES:
        raise ApiError(403, "You do not have permission to perform this action.")


@router.get("/admin-mfa/")
async def admin_mfa_status(response: Response, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _check_role(current)
    response.headers["Cache-Control"] = "no-store"
    enabled = bool(await db.scalar(select(AdminAuthenticator.user_id).where(AdminAuthenticator.user_id == current.user.id)))
    return {"enabled": enabled}


@router.post("/admin-mfa/")
async def admin_mfa_enroll(
    request: Request,
    response: Response,
    body: dict,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
):
    """Three-step flow, same as Django:
    1. POST {password} -> {secret}  (no `code` yet: issues a new pending secret)
    2. POST {password, code} -> {enabled: true, recovery_codes: [...]}  (confirms it)
    3. POST {password, action: "regenerate"} on an already-enrolled account -> fresh recovery codes."""
    _check_role(current)
    response.headers["Cache-Control"] = "no-store"
    user = (await db.execute(select(User).where(User.id == current.user.id).with_for_update())).scalar_one()
    password = str(body.get("password", ""))
    if not password or not verify_password(user.password, password):
        raise ApiError(400, "The current password is incorrect.")

    action = body.get("action") or "enable"
    if action not in ("enable", "regenerate"):
        raise ApiError(400, {"action": ["Must be 'enable' or 'regenerate'."]})
    code = body.get("code")
    if code is not None and not re.fullmatch(r"[0-9]{6}", str(code)):
        raise ApiError(400, {"code": ["Enter a 6-digit code."]})

    existing = (await db.execute(select(AdminAuthenticator).where(AdminAuthenticator.user_id == user.id).with_for_update())).scalar_one_or_none()
    if existing:
        if action != "regenerate":
            raise ApiError(400, "Two-factor authentication is already enabled.")
        recovery_codes = [secrets.token_hex(8).upper() for _ in range(8)]
        existing.recovery_hashes = [_recovery_hash(item) for item in recovery_codes]
        await db.flush()
        await log_action(db, request, "admin_mfa_recovery_codes_regenerated", user_id=user.id, model_name="User", object_id=user.id, school_id=user.school_id)
        return {"enabled": True, "recovery_codes": recovery_codes}

    redis = get_redis()
    setup_key = f"admin-mfa-setup:{user.id}"
    attempts_key = f"{setup_key}:attempts"

    if not code:
        secret = base64.b32encode(secrets.token_bytes(20))
        await redis.set(setup_key, _cipher(settings).encrypt(secret), ex=_SETUP_TTL_SECONDS)
        await redis.set(attempts_key, 0, ex=_SETUP_TTL_SECONDS)
        return {"secret": secret.decode("ascii")}

    encrypted = await redis.get(setup_key)
    attempts_raw = await redis.get(attempts_key)
    attempts = int(attempts_raw) if attempts_raw is not None else _MAX_SETUP_ATTEMPTS
    if not encrypted or attempts >= _MAX_SETUP_ATTEMPTS:
        raise ApiError(400, "Setup expired. Start setup again.")

    secret = _cipher(settings).decrypt(encrypted)
    step = matching_step(secret, str(code))
    if step is None:
        await redis.incr(attempts_key)
        raise ApiError(400, "The authenticator code is incorrect or expired.")

    recovery_codes = [secrets.token_hex(8).upper() for _ in range(8)]
    db.add(AdminAuthenticator(
        user_id=user.id, encrypted_secret=encrypted, last_step=step,
        recovery_hashes=[_recovery_hash(item) for item in recovery_codes],
    ))
    await db.flush()
    await redis.delete(setup_key, attempts_key)
    await log_action(db, request, "admin_mfa_enabled", user_id=user.id, model_name="User", object_id=user.id, school_id=user.school_id)
    return {"enabled": True, "recovery_codes": recovery_codes}


@router.delete("/admin-mfa/")
async def admin_mfa_disable(
    request: Request,
    response: Response,
    body: dict,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _check_role(current)
    response.headers["Cache-Control"] = "no-store"
    user = (await db.execute(select(User).where(User.id == current.user.id).with_for_update())).scalar_one()
    password = str(body.get("password", ""))
    if not password or not verify_password(user.password, password):
        raise ApiError(400, "The current password is incorrect.")

    existing = (await db.execute(select(AdminAuthenticator).where(AdminAuthenticator.user_id == user.id))).scalar_one_or_none()
    if existing:
        await db.delete(existing)
        await db.flush()
        await log_action(db, request, "admin_mfa_disabled", user_id=user.id, model_name="User", object_id=user.id, school_id=user.school_id)
    return {"enabled": False}

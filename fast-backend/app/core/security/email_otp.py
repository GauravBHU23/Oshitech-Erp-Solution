"""Port of backend/apps/stre/security.py's email-OTP flow (create_otp/verify_otp) —
shared by STRE registration and main-ERP registration/login OTP verification."""
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.errors import ApiError
from app.core.models import StreEmailOtp
from app.core.security.email_token import make_email_token

OTP_VALID_MINUTES = 10
OTP_RESEND_SECONDS = 60
OTP_MAX_PER_HOUR = 5
OTP_MAX_ATTEMPTS = 5


def _hash(value: str) -> str:
    return hmac.new(get_settings().django_secret_key.encode(), str(value).strip().upper().encode(), hashlib.sha256).hexdigest()


async def create_otp(db: AsyncSession, email: str) -> str:
    """Naya 6 digit OTP banao (rate limit ke saath). Returns code (email bhejne ke liye)."""
    now = datetime.now(timezone.utc)
    window_start = now - timedelta(hours=1)
    recent = (await db.execute(
        select(StreEmailOtp).where(StreEmailOtp.email == email, StreEmailOtp.created_at >= window_start).order_by(StreEmailOtp.created_at.desc())
    )).scalars().all()
    if recent:
        last = recent[0]
        elapsed = (now - last.created_at).total_seconds()
        if elapsed < OTP_RESEND_SECONDS:
            wait = int(OTP_RESEND_SECONDS - elapsed)
            raise ApiError(400, {"email": [f"Please wait {wait} seconds before requesting another OTP."]})
    if len(recent) >= OTP_MAX_PER_HOUR:
        raise ApiError(400, {"email": ["Too many OTP requests for this email. Please try again after an hour."]})

    code = f"{secrets.randbelow(1_000_000):06d}"
    otp = StreEmailOtp(
        id=uuid.uuid4(), email=email, code_hash=_hash(code),
        expires_at=now + timedelta(minutes=OTP_VALID_MINUTES), created_at=now,
    )
    db.add(otp)
    await db.commit()
    return code


async def verify_otp(db: AsyncSession, email: str, code: str, *, token_salt: str) -> str:
    """OTP sahi ho to signed email token do (registration ke saath bhejna hota hai)."""
    otp = (await db.execute(
        select(StreEmailOtp).where(StreEmailOtp.email == email, StreEmailOtp.verified.is_(False)).order_by(StreEmailOtp.created_at.desc())
    )).scalars().first()
    if otp is None:
        raise ApiError(400, {"code": ["Please request an OTP first."]})
    if otp.expires_at < datetime.now(timezone.utc):
        raise ApiError(400, {"code": ["This OTP has expired. Request a new one."]})
    if otp.attempts >= OTP_MAX_ATTEMPTS:
        raise ApiError(400, {"code": ["Too many wrong attempts. Request a new OTP."]})
    if not hmac.compare_digest(otp.code_hash, _hash(code)):
        otp.attempts += 1
        await db.commit()
        left = OTP_MAX_ATTEMPTS - otp.attempts
        message = f"Wrong OTP. {left} attempt{'s' if left != 1 else ''} left." if left else "Too many wrong attempts. Request a new OTP."
        raise ApiError(400, {"code": [message]})
    otp.verified = True
    await db.commit()
    return make_email_token(email, salt=token_salt)

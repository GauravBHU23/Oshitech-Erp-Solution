"""Port of backend/apps/accounts/password_reset.py's PasswordResetRequestView/
PasswordResetConfirmView — forgot password (ERP portals): email OTP -> new password."""
import asyncio
import hashlib
import hmac
import logging
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import PasswordResetOtp, User
from app.accounts.schemas import (
    PasswordResetConfirmIn,
    PasswordResetConfirmOut,
    PasswordResetRequestIn,
    PasswordResetRequestOut,
)
from app.accounts.service import revoke_all_user_tokens
from app.config import Settings, get_settings
from app.core.audit import log_action
from app.core.emails import render
from app.core.deps import get_db_session
from app.core.errors import ApiError
from app.core.security.captcha import CaptchaError, check_captcha_and_turnstile
from app.core.security.csrf import CsrfError, enforce_csrf
from app.core.security.password_validation import user_similarity_attributes, validate_password_strength
from app.core.security.passwords import hash_password
from app.core.security.rate_limit import shared_ip_rate_limit

log = logging.getLogger(__name__)
router = APIRouter(tags=["accounts-password-reset"])

OTP_MINUTES = 10
RESEND_SECONDS = 60
MAX_PER_HOUR = 5
MAX_ATTEMPTS = 5
SENT = "A 6-digit code has been sent to your email. Check your inbox (and Spam)."
# Mirrors Django: unknown and other-portal emails get the SAME "no account in
# this portal" reply, which never names the portal that owns the address.
PORTAL_ROLES = {
    "student": "student", "teacher": "teacher", "school-admin": "school_admin", "admin": "school_admin",
    "super-admin": "super_admin", "exam-controller": "exam_controller", "stre-admin": "stre_admin",
    "accounts": "accountant", "parent": "parent",
}
PORTAL_LABELS = {
    "student": "Student", "teacher": "Teacher", "school_admin": "School Admin", "super_admin": "Super Admin",
    "exam_controller": "Exam Controller", "stre_admin": "STRE Exam", "accountant": "Accounts", "parent": "Parent",
}


def no_account_message(role):
    label = PORTAL_LABELS.get(role)
    return f"No account is linked to this email in the {label} portal. Use the portal for your account type." if label else "No account is linked to this email in this portal."
ROLE_LABELS = {
    "super_admin": "Super Admin", "school_admin": "School Admin", "accountant": "Accounts Staff",
    "teacher": "Teacher", "student": "Student", "parent": "Parent",
    "exam_controller": "Exam Controller", "stre_admin": "Exam Portal Admin",
}


def _enforce_csrf_or_raise(request: Request) -> None:
    try:
        enforce_csrf(request)
    except CsrfError as exc:
        raise ApiError(status.HTTP_403_FORBIDDEN, f"CSRF check failed: {exc}")


def _hash(settings: Settings, code: str) -> str:
    return hmac.new(settings.django_secret_key.encode(), f"pwreset:{code}".encode(), hashlib.sha256).hexdigest()


def _email_html(name: str, code: str, account_email: str, portal_label: str) -> str:
    """Password reset code, in the same clean layout as every other Oshitech email."""
    return render(
        preheader=f"Your password reset code is {code}. It expires in {OTP_MINUTES} minutes.",
        title="Reset your password", greeting=f"Hello {name},",
        intro=f"We received a request to reset the password of your {portal_label} account. Enter this code to continue.",
        highlight_label="Verification code", highlight_value=code,
        rows=[("Account", account_email), ("Code expires in", f"{OTP_MINUTES} minutes")],
        note=["Never share this code with anyone, including Oshitech staff.", "Didn't ask for this? Ignore this email. Your password stays the same."],
        brand="erp",
    )


def _send_code_sync(settings: Settings, to_email: str, name: str, code: str, portal_label: str) -> bool:
    subject = f"Oshitech ERP | {portal_label} password reset verification code"
    text = (
        f"Hello {name},\n\nA password reset was requested for your {portal_label} account.\nAccount: {to_email}\n"
        f"Action: Reset password\nVerification code: {code}\nIt expires in {OTP_MINUTES} minutes.\n\n"
        f"Never share this code. If you did not request this, ignore this email; your password has not changed.\n\n— Oshitech Education ERP"
    )
    message = MIMEMultipart("alternative")
    message["Subject"] = subject
    message["From"] = settings.noreply_from_email or settings.default_from_email
    if settings.noreply_reply_to:
        message["Reply-To"] = settings.noreply_reply_to
    message["To"] = to_email
    message.attach(MIMEText(text, "plain"))
    message.attach(MIMEText(_email_html(name, code, to_email, portal_label), "html"))

    if not settings.email_host_user:
        log.info("Email (no SMTP configured) to=%s subject=%s\n%s", to_email, subject, text)
        return True
    try:
        if settings.email_use_ssl:
            with smtplib.SMTP_SSL(settings.email_host, settings.email_port, timeout=15) as server:
                server.login(settings.email_host_user, settings.email_host_password)
                server.send_message(message)
        else:
            with smtplib.SMTP(settings.email_host, settings.email_port, timeout=15) as server:
                if settings.email_use_tls:
                    server.starttls()
                server.login(settings.email_host_user, settings.email_host_password)
                server.send_message(message)
        return True
    except Exception:
        log.exception("Password reset email delivery failed")
        return False


@router.post(
    "/forgot-password/",
    response_model=PasswordResetRequestOut,
    dependencies=[Depends(shared_ip_rate_limit(scope="login", limit=10, window_seconds=60))],
)
async def password_reset_request(
    payload: PasswordResetRequestIn, request: Request,
    db: AsyncSession = Depends(get_db_session), settings: Settings = Depends(get_settings),
):
    _enforce_csrf_or_raise(request)
    try:
        await check_captcha_and_turnstile(
            db, payload.captcha_id, payload.captcha, payload.turnstile_token,
            request.client.host if request.client else None,
        )
    except CaptchaError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"captcha": [str(exc)]})

    email = payload.email.strip().lower()
    if "@" not in email or len(email) > 254:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": "Enter a valid email address."})

    accepted = PasswordResetRequestOut(detail=SENT, resend_after=RESEND_SECONDS)

    user = (await db.execute(select(User).where(func.lower(User.email) == email))).scalar_one_or_none()
    role = PORTAL_ROLES.get(payload.portal.strip())
    if user is None or not user.is_active or role is None or user.role != role:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": no_account_message(role)})

    now = datetime.now(timezone.utc)
    recent = (
        await db.execute(
            select(PasswordResetOtp).where(PasswordResetOtp.user_id == user.id, PasswordResetOtp.created_at >= now - timedelta(hours=1)).order_by(PasswordResetOtp.created_at.desc())
        )
    ).scalars().all()
    if (recent and (now - recent[0].created_at).total_seconds() < RESEND_SECONDS) or len(recent) >= MAX_PER_HOUR:
        return accepted

    code = f"{secrets.randbelow(1_000_000):06d}"
    otp = PasswordResetOtp(user_id=user.id, code_hash=_hash(settings, code), expires_at=now + timedelta(minutes=OTP_MINUTES))
    db.add(otp)
    await db.flush()
    name = user.first_name or user.email
    portal_label = ROLE_LABELS.get(user.role, "Oshitech ERP")
    sent = await asyncio.to_thread(_send_code_sync, settings, user.email, name, code, portal_label)
    if not sent:
        await db.delete(otp)
    await db.commit()
    return accepted


@router.post("/forgot-password/confirm/", response_model=PasswordResetConfirmOut)
async def password_reset_confirm(
    payload: PasswordResetConfirmIn, request: Request,
    db: AsyncSession = Depends(get_db_session), settings: Settings = Depends(get_settings),
):
    _enforce_csrf_or_raise(request)
    email = payload.email.strip().lower()
    code = "".join(ch for ch in payload.code if ch.isdigit())
    if len(code) != 6:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"code": "Enter the 6-digit code from your email."})
    invalid = ApiError(status.HTTP_400_BAD_REQUEST, {"code": "The code is wrong or has expired. Request a new code."})

    role = PORTAL_ROLES.get(payload.portal.strip())
    user = (await db.execute(select(User).where(func.lower(User.email) == email, User.is_active.is_(True)))).scalar_one_or_none()
    if user is None or role is None or user.role != role:
        raise invalid

    otp = (
        await db.execute(select(PasswordResetOtp).where(PasswordResetOtp.user_id == user.id, PasswordResetOtp.used.is_(False)).order_by(PasswordResetOtp.created_at.desc()))
    ).scalars().first()
    now = datetime.now(timezone.utc)
    if otp is None or otp.expires_at < now or otp.attempts >= MAX_ATTEMPTS:
        raise invalid
    if not hmac.compare_digest(otp.code_hash, _hash(settings, code)):
        otp.attempts += 1
        await db.commit()
        left = MAX_ATTEMPTS - otp.attempts
        message = f"Wrong code. {left} attempt{'s' if left != 1 else ''} left." if left else "Too many wrong attempts. Request a new code."
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"code": message})

    password_errors = validate_password_strength(
        payload.new_password, user_similarity_attributes(first_name=user.first_name, last_name=user.last_name, email=user.email),
    )
    if password_errors:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"new_password": password_errors})

    user.password = hash_password(payload.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    await db.execute(
        PasswordResetOtp.__table__.update().where(PasswordResetOtp.user_id == user.id, PasswordResetOtp.used.is_(False)).values(used=True)
    )
    await revoke_all_user_tokens(db, user)  # baaki sab devices se logout
    await log_action(db, request, "account_password_reset_self", user_id=user.id, model_name="User", object_id=user.id, school_id=user.school_id, changes={"role": user.role})
    return PasswordResetConfirmOut(detail="Your password has been changed. Sign in with your new password.")

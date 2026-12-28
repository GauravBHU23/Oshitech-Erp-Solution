"""Forgot password (ERP portals): email OTP se naya password."""
import hashlib
import hmac
import logging
import secrets
from datetime import timedelta
from html import escape

from apps.stre.emails import render

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.stre import security as captcha_security

from apps.core.audit import get_client_ip, log_action
from apps.core.throttles import AtomicAnonRateThrottle

from .models import PasswordResetOtp

log = logging.getLogger(__name__)
User = get_user_model()

OTP_MINUTES = 10
RESEND_SECONDS = 60
MAX_PER_HOUR = 5
MAX_ATTEMPTS = 5
SENT = "A 6-digit code has been sent to your email. Check your inbox (and Spam)."
# Reset stays scoped to the portal the user selected. An unknown email and an
# account of another portal get the SAME "no account in this portal" reply, so
# it never reveals which other portal owns an address (captcha + Turnstile +
# throttle keep guessing expensive).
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


class ResetThrottle(AtomicAnonRateThrottle):
    scope = "login"


def _hash(code):
    return hmac.new(settings.SECRET_KEY.encode(), f"pwreset:{code}".encode(), hashlib.sha256).hexdigest()


def _email_html(name, code, account_email, portal_label):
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


def _send_code(user, code):
    name = user.first_name or user.email
    portal_label = user.get_role_display() if hasattr(user, "get_role_display") else "Oshitech ERP"
    message = EmailMultiAlternatives(
        f"Oshitech ERP | {portal_label} password reset verification code",
        f"Hello {name},\n\nA password reset was requested for your {portal_label} account.\nAccount: {user.email}\nAction: Reset password\nVerification code: {code}\nIt expires in {OTP_MINUTES} minutes.\n\nNever share this code. If you did not request this, ignore this email; your password has not changed.\n\n— Oshitech Education ERP",
        getattr(settings, "NOREPLY_FROM_EMAIL", None) or getattr(settings, "DEFAULT_FROM_EMAIL", None),
        [user.email],
        reply_to=[r for r in [getattr(settings, "NOREPLY_REPLY_TO", "")] if r],
    )
    message.attach_alternative(_email_html(name, code, user.email, portal_label), "text/html")
    try:
        message.send(fail_silently=False)
        return True
    except Exception:  # noqa: BLE001 — user ko retry ka message dikhega
        log.exception("Password reset email delivery failed")
        return False


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ResetThrottle]

    def post(self, request):
        captcha_security.check_captcha_and_turnstile(
            request.data.get("captcha_id"), request.data.get("captcha"),
            request.data.get("turnstile_token"), get_client_ip(request),
        )
        email = str(request.data.get("email", "")).strip().lower()
        if "@" not in email or len(email) > 254:
            raise ValidationError({"email": "Enter a valid email address."})
        user = User.objects.filter(email__iexact=email).first()
        role = PORTAL_ROLES.get(str(request.data.get("portal", "")).strip())

        def accepted():
            return Response({"detail": SENT, "resend_after": RESEND_SECONDS})

        if user is None or not user.is_active or role is None or user.role != role:
            # Same message for unknown and other-portal emails: never names the other portal.
            raise ValidationError({"email": no_account_message(role)})
        now = timezone.now()
        recent = PasswordResetOtp.objects.filter(user=user, created_at__gte=now - timedelta(hours=1))
        last = recent.first()
        if (last and (now - last.created_at).total_seconds() < RESEND_SECONDS) or recent.count() >= MAX_PER_HOUR:
            return accepted()
        code = f"{secrets.randbelow(1_000_000):06d}"
        otp = PasswordResetOtp.objects.create(user=user, code_hash=_hash(code), expires_at=now + timedelta(minutes=OTP_MINUTES))
        if not _send_code(user, code):
            otp.delete()
        return accepted()


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ResetThrottle]

    def post(self, request):
        from .views import _revoke_user_refresh_tokens

        email = str(request.data.get("email", "")).strip().lower()
        code = "".join(ch for ch in str(request.data.get("code", "")) if ch.isdigit())
        password = str(request.data.get("new_password", ""))
        if len(code) != 6:
            raise ValidationError({"code": "Enter the 6-digit code from your email."})
        invalid = ValidationError({"code": "The code is wrong or has expired. Request a new code."})
        role = PORTAL_ROLES.get(str(request.data.get("portal", "")).strip())
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user is None or role is None or user.role != role:
            raise invalid
        otp = PasswordResetOtp.objects.filter(user=user, used=False).first()
        if otp is None or otp.expires_at < timezone.now() or otp.attempts >= MAX_ATTEMPTS:
            raise invalid
        if not hmac.compare_digest(otp.code_hash, _hash(code)):
            otp.attempts += 1
            otp.save(update_fields=["attempts"])
            left = MAX_ATTEMPTS - otp.attempts
            raise ValidationError({"code": f"Wrong code. {left} attempt{'s' if left != 1 else ''} left." if left else "Too many wrong attempts. Request a new code."})
        try:
            password_validation.validate_password(password, user)
        except DjangoValidationError as exc:
            raise ValidationError({"new_password": exc.messages}) from exc
        with transaction.atomic():
            user.set_password(password)
            user.failed_login_attempts = 0
            user.locked_until = None
            user.save(update_fields=["password", "failed_login_attempts", "locked_until"])
            PasswordResetOtp.objects.filter(user=user, used=False).update(used=True)
            _revoke_user_refresh_tokens(user)  # baaki sab devices se logout
            log_action(request, "account_password_reset_self", user, {"role": user.role})
        return Response({"detail": "Your password has been changed. Sign in with your new password."}, status=status.HTTP_200_OK)

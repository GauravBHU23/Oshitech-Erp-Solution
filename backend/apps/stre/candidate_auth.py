"""STRE candidate portal login: registration no. (username) + date of birth as
DDMMYYYY (password). Separate, single-cookie JWT session — intentionally NOT
built on apps.accounts (that's for staff `User` rows; candidates are
StreRegistration rows, a different identity entirely). One token, no refresh:
a 12-hour exam-day session is enough and keeps this self-contained.

Existing access_token-link flow (status/admit-card/exam pages) is untouched —
this is an additional way in, not a replacement."""
import time

from django.conf import settings
from rest_framework import exceptions, status
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from rest_framework import exceptions as drf_exceptions
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from apps.core.audit import get_client_ip, record_security_event
from apps.core.models import SecurityEvent
from apps.core.throttles import AtomicScopedRateThrottle

from . import emails
from .models import StreRegistration
from . import security as captcha_security

REG_ID_CLAIM = "stre_reg_id"
PASSWORD_RESET_SALT = "stre-candidate-password-reset"
PASSWORD_RESET_TOKEN_MAX_AGE = 15 * 60  # 15 minutes to actually set a new password after OTP


class StreCandidateToken(AccessToken):
    """Own token_type (never confused with a staff access/refresh token) and its
    own lifetime, independent of SIMPLE_JWT['ACCESS_TOKEN_LIFETIME']."""

    token_type = "stre_candidate"

    @property
    def lifetime(self):
        from datetime import timedelta

        return timedelta(hours=settings.STRE_CANDIDATE_SESSION_HOURS)


def _issue_cookie(response, reg):
    token = StreCandidateToken()
    token[REG_ID_CLAIM] = str(reg.pk)
    token["auth_time"] = int(time.time())
    response.set_cookie(
        settings.STRE_CANDIDATE_COOKIE, str(token),
        max_age=settings.STRE_CANDIDATE_SESSION_HOURS * 3600, path="/",
        httponly=True, secure=settings.AUTH_COOKIE_SECURE, samesite=settings.AUTH_COOKIE_SAMESITE,
        domain=settings.AUTH_COOKIE_DOMAIN,
    )


class StreCandidateJWTAuthentication(BaseAuthentication):
    """Reads the candidate cookie and resolves a StreRegistration (never a User).
    request.user is set to the StreRegistration instance."""

    def authenticate(self, request):
        raw = request.COOKIES.get(settings.STRE_CANDIDATE_COOKIE)
        if raw is None:
            return None
        try:
            validated = StreCandidateToken(raw)
        except TokenError as exc:
            raise exceptions.AuthenticationFailed("Your session has expired. Please sign in again.") from exc
        reg_id = validated.get(REG_ID_CLAIM)
        if not reg_id:
            raise exceptions.AuthenticationFailed("Invalid session.")
        try:
            reg = StreRegistration.objects.select_related("exam").get(pk=reg_id)
        except (StreRegistration.DoesNotExist, ValueError, TypeError) as exc:
            raise exceptions.AuthenticationFailed("Invalid session.") from exc
        if not reg.login_enabled:
            raise exceptions.AuthenticationFailed("Portal login has been disabled for this registration. Contact the exam cell.")
        return reg, validated

    def authenticate_header(self, request):
        return "Bearer"


class IsStreCandidate(BasePermission):
    message = "Please sign in to the candidate portal."

    def has_permission(self, request, view):
        return isinstance(request.user, StreRegistration)


class StreCandidateLoginThrottle(AtomicScopedRateThrottle):
    scope = "stre_candidate_login"


class StreCandidateThrottle(AtomicScopedRateThrottle):
    scope = "stre"


class StreCandidateLoginView(APIView):
    """POST {registration_no, password, captcha_id, captcha, turnstile_token} ->
    sets the candidate session cookie. password = date_of_birth as DDMMYYYY."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreCandidateLoginThrottle]

    def post(self, request):
        captcha_security.check_captcha_and_turnstile(
            request.data.get("captcha_id"), request.data.get("captcha"),
            request.data.get("turnstile_token"), get_client_ip(request),
        )
        registration_no = str(request.data.get("registration_no", "")).strip().upper()
        password = str(request.data.get("password", "")).strip()
        if not registration_no or not password:
            raise exceptions.ValidationError({"detail": "Enter your registration number and password."})

        reg = StreRegistration.objects.filter(registration_no=registration_no).select_related("exam").first()
        valid = False
        if reg is not None:
            if reg.password_hash:
                valid = check_password(password, reg.password_hash)
            elif reg.date_of_birth:
                valid = password == reg.date_of_birth.strftime("%d%m%Y")
        if not valid:
            record_security_event(request, SecurityEvent.Kind.LOGIN_FAILURE, email="", details={"reason": "stre_candidate_invalid_credentials", "registration_no": registration_no})
            return Response({"detail": "Invalid registration number or password."}, status=status.HTTP_401_UNAUTHORIZED)
        if not reg.login_enabled:
            return Response({"detail": "Portal login is not enabled for this registration. Contact the exam cell."}, status=status.HTTP_403_FORBIDDEN)

        response = Response({"detail": "Logged in.", "registration_no": reg.registration_no, "full_name": reg.full_name})
        _issue_cookie(response, reg)
        return response


class StreCandidateLogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        response = Response({"detail": "Logged out."})
        response.delete_cookie(settings.STRE_CANDIDATE_COOKIE, path="/", domain=settings.AUTH_COOKIE_DOMAIN)
        return response


class StreCandidateMeView(APIView):
    """What the dashboard needs right after login — same shape as the token-link
    status endpoint's core fields, reused so the frontend can share one view model."""

    permission_classes = [IsStreCandidate]
    authentication_classes = [StreCandidateJWTAuthentication]
    throttle_classes = [StreCandidateThrottle]

    def get(self, request):
        reg = request.user
        return Response({
            "registration_no": reg.registration_no, "full_name": reg.full_name, "roll_no": reg.roll_no,
            "status": reg.status, "status_label": reg.get_status_display(), "exam_mode": reg.exam_mode,
            "exam_title": reg.exam.title, "exam_date": reg.exam.exam_date,
            "access_token": reg.access_token,  # dashboard reuses existing token-link pages (exam/admit-card/status) under the hood
        })


# ---------------------------------------------------------------- forgot registration no. / forgot password
#
# Two separate self-service flows, both gated by the existing email-OTP mechanism
# (apps.stre.security) so an attacker can't recover/reset using just a guessed
# registration number — they must also control the registered email inbox.
# Own send-OTP endpoint (distinct token_salt + distinct from StreOtpSendView, which
# is for *new* registrations and explicitly refuses already-registered emails).


class StreRecoveryOtpSendThrottle(AtomicScopedRateThrottle):
    scope = "stre_otp_send"


class StreRecoveryOtpSendView(APIView):
    """POST {email} -> sends a 6-digit OTP for the forgot-registration-no. /
    forgot-password flows. Always returns the same response whether or not the
    email actually has any registrations, so this can't be used to enumerate emails."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreRecoveryOtpSendThrottle]

    def post(self, request):
        from django.core.exceptions import ValidationError as DjangoValidationError
        from django.core.validators import validate_email

        email = str(request.data.get("email", "")).strip().lower()
        try:
            validate_email(email)
        except DjangoValidationError as exc:
            raise drf_exceptions.ValidationError({"email": "Enter a valid email address, e.g. name@example.com."}) from exc
        code = captcha_security.create_otp(email)
        emails.send_otp(email, code, purpose="STRE account recovery")
        return Response({"detail": f"If {email} has a registration, an OTP has been sent to it.", "resend_after": captcha_security.OTP_RESEND_SECONDS})


class StreForgotRegNoThrottle(AtomicScopedRateThrottle):
    scope = "stre_otp_send"  # shares the OTP-send budget — it also triggers an OTP email


class StreForgotRegNoView(APIView):
    """POST {email} -> if that email has a verified OTP (the normal registration-OTP
    flow, reused here), email every registration_no found under it."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StreForgotRegNoThrottle]

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        code = "".join(ch for ch in str(request.data.get("code", "")) if ch.isdigit())
        if not email or len(code) != 6:
            raise drf_exceptions.ValidationError({"detail": "Enter your email and the 6-digit OTP."})
        captcha_security.verify_otp(email, code, token_salt=PASSWORD_RESET_SALT)
        regs = list(StreRegistration.objects.filter(email=email).order_by("-created_at").values_list("registration_no", flat=True))
        if regs:
            emails.send_registration_numbers(email, regs)
        # Same response whether or not registrations exist — don't reveal which emails are registered.
        return Response({"detail": f"If {email} has any STRE registrations, the registration number has been emailed to it."})


class StrePasswordResetVerifyThrottle(AtomicScopedRateThrottle):
    scope = "stre_otp_verify"  # shares the OTP-verify budget — guards the same 6-digit code by request volume


class StrePasswordResetVerifyView(APIView):
    """POST {registration_no, email, code} -> OTP must already be verified for that
    email (via the shared otp/send endpoint, token_salt below), and the
    registration_no + email pair must actually belong to the same registration.
    Returns a short-lived signed reset_token to actually set the new password with."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StrePasswordResetVerifyThrottle]

    def post(self, request):
        registration_no = str(request.data.get("registration_no", "")).strip().upper()
        email = str(request.data.get("email", "")).strip().lower()
        code = "".join(ch for ch in str(request.data.get("code", "")) if ch.isdigit())
        if not registration_no or not email or len(code) != 6:
            raise drf_exceptions.ValidationError({"detail": "Enter your registration number, email, and the 6-digit OTP."})
        reg = StreRegistration.objects.filter(registration_no=registration_no, email=email).first()
        if reg is None:
            raise drf_exceptions.ValidationError({"detail": "No registration found with that registration number and email."})
        captcha_security.verify_otp(email, code, token_salt=PASSWORD_RESET_SALT)
        reset_token = signing.dumps({"reg_id": str(reg.pk)}, salt=PASSWORD_RESET_SALT)
        return Response({"reset_token": reset_token, "detail": "Verified. You can now set a new password."})


class StrePasswordResetConfirmThrottle(AtomicScopedRateThrottle):
    scope = "stre_candidate_login"


class StrePasswordResetConfirmView(APIView):
    """POST {reset_token, new_password} -> sets password_hash. reset_token is only
    valid for a short window after OTP verification and is single-purpose (separate
    signing salt from the registration-email-verify token)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [StrePasswordResetConfirmThrottle]

    def post(self, request):
        reset_token = str(request.data.get("reset_token", ""))
        new_password = str(request.data.get("new_password", ""))
        if len(new_password) < 8:
            raise drf_exceptions.ValidationError({"new_password": "Choose a password with at least 8 characters."})
        try:
            data = signing.loads(reset_token, salt=PASSWORD_RESET_SALT, max_age=PASSWORD_RESET_TOKEN_MAX_AGE)
        except signing.SignatureExpired as exc:
            raise drf_exceptions.ValidationError({"detail": "This reset link expired. Please verify your email again."}) from exc
        except signing.BadSignature as exc:
            raise drf_exceptions.ValidationError({"detail": "Invalid reset request. Please start again."}) from exc
        reg = StreRegistration.objects.filter(pk=data.get("reg_id")).first()
        if reg is None:
            raise drf_exceptions.ValidationError({"detail": "Invalid reset request. Please start again."})
        reg.password_hash = make_password(new_password)
        reg.save(update_fields=["password_hash"])
        return Response({"detail": "Your password has been reset. You can now sign in with your new password."})

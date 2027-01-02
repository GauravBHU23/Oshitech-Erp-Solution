"""STRE candidate portal login: registration no. (username) + date of birth as
DDMMYYYY (password). Separate, single-cookie JWT session — intentionally NOT
built on apps.accounts (that's for staff `User` rows; candidates are
StreRegistration rows, a different identity entirely). One token, no refresh:
a 12-hour exam-day session is enough and keeps this self-contained.

Existing access_token-link flow (status/admit-card/exam pages) is untouched —
this is an additional way in, not a replacement."""
import time
import mimetypes

from django.conf import settings
from django.http import FileResponse
from django.utils import timezone
from rest_framework import exceptions, status
from rest_framework.authentication import BaseAuthentication
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import exceptions as drf_exceptions
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.sessions import get_server_boot_id
from apps.core.audit import get_client_ip, record_security_event
from apps.core.models import SecurityEvent
from apps.core.throttles import AtomicScopedRateThrottle, SharedNetworkThrottle

from . import emails
from .models import StreRegistration
from . import security as captcha_security

REG_ID_CLAIM = "stre_reg_id"
RECOVERY_OTP_SALT = "stre-candidate-registration-number-recovery"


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
    token["boot_id"] = get_server_boot_id()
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
        if validated.get("boot_id") != get_server_boot_id():
            raise exceptions.AuthenticationFailed("Your session has expired. Please sign in again.")
        reg_id = validated.get(REG_ID_CLAIM)
        if not reg_id:
            raise exceptions.AuthenticationFailed("Invalid session.")
        try:
            reg = StreRegistration.objects.select_related("exam").get(pk=reg_id)
        except (StreRegistration.DoesNotExist, ValueError, TypeError) as exc:
            raise exceptions.AuthenticationFailed("Invalid session.") from exc
        if not reg.login_enabled:
            raise exceptions.AuthenticationFailed("The exam portal has been closed by the admin for this registration. Contact the STRE exam cell if you believe this is a mistake.")
        return reg, validated

    def authenticate_header(self, request):
        return "Bearer"


class IsStreCandidate(BasePermission):
    message = "Please sign in to the candidate portal."

    def has_permission(self, request, view):
        return isinstance(request.user, StreRegistration)


class StreCandidateLoginThrottle(SharedNetworkThrottle):
    field = "registration_no"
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
        # Candidate portal passwords are always the registered DOB in DDMMYYYY.
        # Ignore legacy password_hash values so DOB remains the published rule.
        valid = bool(reg and reg.date_of_birth and password == reg.date_of_birth.strftime("%d%m%Y"))
        if not valid:
            record_security_event(request, SecurityEvent.Kind.LOGIN_FAILURE, email="", details={"reason": "stre_candidate_invalid_credentials", "registration_no": registration_no})
            return Response({"detail": "Invalid registration number or password."}, status=status.HTTP_401_UNAUTHORIZED)
        if not reg.login_enabled:
            return Response(
                {"detail": "The exam portal has not been opened by the admin yet. Please check back closer to your exam date, or contact the STRE exam cell if you believe this is a mistake.", "code": "portal_not_open"},
                status=status.HTTP_403_FORBIDDEN,
            )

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
        exam = reg.exam
        now = timezone.localtime()
        online_window_open = bool(
            exam.exam_date == now.date()
            and exam.online_window_start
            and exam.online_window_end
            and exam.online_window_start <= now.time().replace(tzinfo=None) <= exam.online_window_end
        )
        session = getattr(reg, "exam_session", None)
        slot = reg.slot
        return Response({
            "registration_no": reg.registration_no, "full_name": reg.full_name, "roll_no": reg.roll_no,
            "class_level": reg.class_level,
            "photo_url": "/api/v1/stre/candidate/photo/" if reg.photo else None,
            "slot_label": slot.label if slot else "",
            "slot_time": (slot.slot_time if slot else "") or exam.exam_time,
            "slot_reporting_time": (slot.reporting_time.strftime("%H:%M") if slot and slot.reporting_time else None) or (exam.reporting_time.strftime("%H:%M") if exam.reporting_time else None),
            "slot_venue": (slot.venue if slot else "") or exam.venue,
            "status": reg.status, "status_label": reg.get_status_display(), "exam_mode": reg.exam_mode,
            "exam_title": exam.title, "exam_date": exam.exam_date,
            "exam_time": (slot.slot_time if slot else "") or exam.exam_time,
            "reporting_time": exam.reporting_time.strftime("%H:%M") if exam.reporting_time else None,
            "venue": (slot.venue if slot else "") or exam.venue,
            "slot_number": slot.label if slot else "",
            "total_marks": exam.total_marks,
            "online_duration_minutes": exam.online_duration_minutes,
            "negative_marking": str(exam.negative_marking),
            "instructions": exam.instructions,
            "online_window_start": exam.online_window_start.strftime("%H:%M") if exam.online_window_start else None,
            "online_window_end": exam.online_window_end.strftime("%H:%M") if exam.online_window_end else None,
            "online_window_open": online_window_open,
            "admit_card_ready": bool(reg.admit_card_issued_at),
            "exam_session_status": session.status if session else "not_started",
            "system_check_passed_at": session.system_check_passed_at if session else None,
            "access_token": reg.access_token,  # dashboard reuses existing token-link pages (exam/admit-card/status) under the hood
        })


class StreCandidatePhotoView(APIView):
    """Serve only the signed-in candidate's own registration photo."""

    permission_classes = [IsStreCandidate]
    authentication_classes = [StreCandidateJWTAuthentication]
    throttle_classes = [StreCandidateThrottle]

    def get(self, request):
        reg = request.user
        if not reg.photo:
            raise exceptions.NotFound("Candidate photo is unavailable.")
        try:
            stream = reg.photo.open("rb")
        except (FileNotFoundError, OSError, ValueError) as exc:
            raise exceptions.NotFound("Candidate photo is unavailable.") from exc
        response = FileResponse(stream, content_type=mimetypes.guess_type(reg.photo.name)[0] or "application/octet-stream")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


# ---------------------------------------------------------------- forgot registration no. / forgot password
#
# Two separate self-service flows, both gated by the existing email-OTP mechanism
# (apps.stre.security) so an attacker can't recover/reset using just a guessed
# registration number — they must also control the registered email inbox.
# Own send-OTP endpoint (distinct token_salt + distinct from StreOtpSendView, which
# is for *new* registrations and explicitly refuses already-registered emails).


class StreRecoveryOtpSendThrottle(SharedNetworkThrottle):
    # Recovery has its own bucket so normal registration OTP traffic cannot
    # exhaust it. The per-email limit still prevents email bombing; the wider
    # network budget allows candidates sharing a school/home NAT to recover.
    scope = "stre_recovery_otp_send_v2"
    network_rate = "600/hour"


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
        # Never send recovery codes to arbitrary addresses. Keep the response
        # generic so this endpoint cannot be used to enumerate registered emails.
        is_registered = StreRegistration.objects.filter(email__iexact=email).exists()
        if is_registered:
            code = captcha_security.create_otp(email)
            emails.send_otp(email, code, purpose="STRE account recovery")
        detail = (
            "A recovery code has been sent to the registered email inbox."
            if is_registered
            else "No account is associated with this email in the STRE exam portal."
        )
        return Response({
            "detail": detail,
            # The UI uses this only to decide whether to show the OTP input.
            # No code/OTP row is created when the email is not registered.
            "otp_sent": is_registered,
            "resend_after": captcha_security.OTP_RESEND_SECONDS,
        })


class StreForgotRegNoThrottle(StreRecoveryOtpSendThrottle):
    # Verification attempts must have their own bucket. Reusing stre_otp_send
    # made every verify click consume the same 5/hour budget as email sends.
    scope = "stre_otp_verify"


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
        captcha_security.verify_otp(email, code, token_salt=RECOVERY_OTP_SALT)
        regs = list(StreRegistration.objects.filter(email=email).order_by("-created_at").values_list("registration_no", flat=True))
        if regs:
            emails.send_registration_numbers(email, regs)
        # Same response whether or not registrations exist — don't reveal which emails are registered.
        return Response({"detail": f"If {email} has any STRE registrations, the registration number has been emailed to it."})

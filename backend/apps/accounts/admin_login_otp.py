"""Admin-portal sign-in: email OTP second step, sign-in history and alert emails.

Only School Admin and Super Admin accounts go through this. After the password (and the
authenticator app, if enrolled) is correct, a 6-digit code is emailed; the session is issued
only when that code is entered. Every successful admin sign-in is recorded with device, IP
and location, and the account owner gets a "new sign-in" email.
"""
import hashlib
import hmac
import logging
import re
import secrets
import time

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import get_client_ip, record_security_event
from apps.core.models import SecurityEvent
from apps.core.roles import Role
from apps.core.throttles import AtomicScopedRateThrottle

from .admin_mfa import MFA_ROLES
from .models import AdminLoginRecord

log = logging.getLogger(__name__)
User = get_user_model()

OTP_TTL_SECONDS = 10 * 60
RESEND_AFTER_SECONDS = 60
MAX_ATTEMPTS = 5
MAX_SENDS = 5
ROLE_LABELS = {Role.SUPER_ADMIN: "Super Admin", Role.SCHOOL_ADMIN: "School Admin"}


def requires_email_otp(user):
    return user.role in MFA_ROLES


# ---------------------------------------------------------------- device / place


def parse_user_agent(ua):
    ua = ua or ""
    if re.search(r"Edg(e|A|iOS)?/", ua):
        browser = "Microsoft Edge"
    elif re.search(r"OPR/|Opera", ua):
        browser = "Opera"
    elif "SamsungBrowser" in ua:
        browser = "Samsung Internet"
    elif re.search(r"Firefox/|FxiOS/", ua):
        browser = "Firefox"
    elif re.search(r"Chrome/|CriOS/", ua):
        browser = "Chrome"
    elif "Safari/" in ua and "Version/" in ua:
        browser = "Safari"
    elif "Oshitech" in ua or "okhttp" in ua or "Dart" in ua:
        browser = "Oshitech app"
    else:
        browser = "Unknown browser"

    if "Windows NT" in ua:
        os_name = "Windows"
    elif re.search(r"iPhone|iPad|iPod", ua):
        os_name = "iOS"
    elif "Android" in ua:
        os_name = "Android"
    elif "Mac OS X" in ua or "Macintosh" in ua:
        os_name = "macOS"
    elif "CrOS" in ua:
        os_name = "ChromeOS"
    elif "Linux" in ua:
        os_name = "Linux"
    else:
        os_name = "Unknown OS"

    if re.search(r"iPad|Tablet", ua) or ("Android" in ua and "Mobile" not in ua):
        device = "Tablet"
    elif re.search(r"Mobi|iPhone|iPod", ua):
        device = "Mobile"
    elif ua:
        device = "Desktop"
    else:
        device = "Unknown"
    return browser, os_name, device


def request_location(request):
    """City / state / country from Cloudflare's visitor-location headers, when Cloudflare sends them."""
    if not getattr(settings, "TRUST_CLOUDFLARE_CLIENT_IP", False):
        return "", "", ""
    meta = request.META

    def clean(key, limit=80):
        value = str(meta.get(key, "") or "").strip()
        return "" if value.upper() in {"", "XX", "T1"} else value[:limit]

    return clean("HTTP_CF_IPCITY"), clean("HTTP_CF_REGION"), clean("HTTP_CF_IPCOUNTRY")


def describe_request(request):
    ua = str(request.META.get("HTTP_USER_AGENT", ""))[:400]
    browser, os_name, device = parse_user_agent(ua)
    city, region, country = request_location(request)
    return {
        "ip_address": get_client_ip(request), "user_agent": ua, "browser": browser, "os": os_name,
        "device": device, "city": city, "region": region, "country": country,
    }


def _location_text(info):
    return ", ".join(part for part in (info.get("city"), info.get("region"), info.get("country")) if part) or "Not available"


def _when_text(moment):
    return timezone.localtime(moment).strftime("%d %b %Y, %I:%M %p")


# ---------------------------------------------------------------- email


def _send_email(user, subject, text_lines, html):
    text = "\n\n".join([*text_lines, "— Oshitech Education ERP"])
    message = EmailMultiAlternatives(subject, text, getattr(settings, "NOREPLY_FROM_EMAIL", None) or getattr(settings, "DEFAULT_FROM_EMAIL", None), [user.email],
                                     reply_to=[r for r in [getattr(settings, "NOREPLY_REPLY_TO", "")] if r])
    message.attach_alternative(html, "text/html")
    try:
        message.send(fail_silently=False)
        return True
    except Exception:  # noqa: BLE001 — caller decides what a failed send means
        log.exception("Admin sign-in email delivery failed")
        return False


def _device_rows(info, moment):
    return [
        ("Time", _when_text(moment)),
        ("Device", f"{info['device']} · {info['os']}"),
        ("Browser", info["browser"]),
        ("IP address", info["ip_address"] or "Not available"),
        ("Location", _location_text(info)),
    ]


def send_otp_email(user, code, info):
    from apps.stre.emails import render

    now = timezone.now()
    rows = _device_rows(info, now)
    html = render(
        brand="erp",
        preheader=f"Your admin sign-in code is {code}",
        badge="Admin sign-in", badge_color="#4f46e5",
        title="Confirm it's you", greeting=f"Hello {user.get_full_name() or user.email},",
        intro=f"Someone entered the correct password for your {ROLE_LABELS.get(user.role, 'admin')} account. "
              f"Enter this code to finish signing in. It is valid for {OTP_TTL_SECONDS // 60} minutes.",
        highlight_label="Sign-in code", highlight_value=" ".join(code),
        rows=rows,
        note=["Never share this code. Oshitech staff will never ask for it.",
              "If this was not you, change your password right away — your password is known to someone else."],
    )
    text = [f"Your Oshitech admin sign-in code is {code}.", f"It is valid for {OTP_TTL_SECONDS // 60} minutes.",
            *[f"{label}: {value}" for label, value in rows],
            "If this was not you, change your password right away."]
    return _send_email(user, f"Oshitech Admin | {code} is your sign-in code", text, html)


def send_signin_alert(user, record):
    from apps.stre.emails import render

    info = {f: getattr(record, f) for f in ("ip_address", "browser", "os", "device", "city", "region", "country")}
    rows = _device_rows(info, record.created_at)
    portal = getattr(settings, "SITE_URL", "https://oshitech.in").rstrip("/")
    html = render(
        brand="erp",
        preheader="New sign-in to your Oshitech admin account",
        badge="Security alert", badge_color="#dc2626",
        title="New sign-in to your account", greeting=f"Hello {user.get_full_name() or user.email},",
        intro=f"Your {ROLE_LABELS.get(user.role, 'admin')} account was just signed in to. Details are below.",
        rows=rows,
        cta=("Review sign-in activity", f"{portal}/login"),
        note=["If this was you, no action is needed.",
              "If you don't recognise this sign-in, change your password immediately and inform the Super Admin."],
    )
    text = ["New sign-in to your Oshitech admin account.", *[f"{label}: {value}" for label, value in rows],
            "If you don't recognise this sign-in, change your password immediately."]
    return _send_email(user, "Oshitech Admin | New sign-in to your account", text, html)


# ---------------------------------------------------------------- challenge


def _key(challenge_id):
    return f"auth:admin-login-otp:{challenge_id}"


def _hash(code):
    return hmac.new(settings.SECRET_KEY.encode(), code.encode(), hashlib.sha256).hexdigest()


def mask_email(email):
    name, _, domain = email.partition("@")
    shown = name[:2] if len(name) > 3 else name[:1]
    return f"{shown}{'•' * max(2, len(name) - len(shown))}@{domain}"


def start_challenge(request, user):
    """Password is correct: email a code and tell the browser to ask for it."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge_id = secrets.token_urlsafe(32)
    info = describe_request(request)
    if not send_otp_email(user, code, info):
        return Response({"detail": "We could not send the sign-in code email. Please try again in a minute."},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE)
    cache.set(_key(challenge_id), {
        "user_id": str(user.pk), "code": _hash(code), "attempts": 0, "sends": 1, "sent_at": time.time(),
        "portal_role": user.role,
    }, timeout=OTP_TTL_SECONDS)
    return Response({
        "code": "admin_email_otp_required",
        "detail": f"We sent a 6-digit sign-in code to {mask_email(user.email)}.",
        "challenge_id": challenge_id,
        "email_hint": mask_email(user.email),
        "expires_in": OTP_TTL_SECONDS,
        "resend_after": RESEND_AFTER_SECONDS,
    }, status=status.HTTP_202_ACCEPTED)


def record_signin(request, user):
    """Save the sign-in and return the previous one (for "last signed in"). No alert email:
    every admin sign-in already needs the emailed OTP, and the history is shown in the portal."""
    previous = AdminLoginRecord.objects.filter(user=user).first()
    record = AdminLoginRecord.objects.create(user=user, **describe_request(request))
    return record, previous


def serialize_record(record):
    if record is None:
        return None
    return {
        "id": str(record.id), "created_at": record.created_at, "ip_address": record.ip_address,
        "browser": record.browser, "os": record.os, "device": record.device,
        "city": record.city, "region": record.region, "country": record.country, "location": record.location,
    }


class AdminOtpThrottle(AtomicScopedRateThrottle):
    scope = "admin_login_otp"


class AdminLoginOtpVerifyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AdminOtpThrottle]

    def post(self, request):
        from .views import complete_login, enforce_csrf

        enforce_csrf(request)
        challenge_id = str(request.data.get("challenge_id", ""))[:100]
        code = "".join(ch for ch in str(request.data.get("code", "")) if ch.isdigit())
        state = cache.get(_key(challenge_id)) if challenge_id else None
        if not state:
            return Response({"detail": "This sign-in code has expired. Please sign in again.", "code": "admin_otp_expired"},
                            status=status.HTTP_400_BAD_REQUEST)
        user = User.objects.filter(pk=state["user_id"], is_active=True).select_related("school").first()
        if user is None or user.role != state["portal_role"] or user.is_locked:
            cache.delete(_key(challenge_id))
            return Response({"detail": "This account can't sign in right now. Please try again later."},
                            status=status.HTTP_403_FORBIDDEN)
        if len(code) != 6 or not hmac.compare_digest(state["code"], _hash(code)):
            state["attempts"] += 1
            user.register_failed_login()
            record_security_event(request, SecurityEvent.Kind.MFA_FAILURE, email=user.email, user=user, details={"reason": "invalid_email_otp"})
            left = MAX_ATTEMPTS - state["attempts"]
            if left <= 0 or type(user).objects.get(pk=user.pk).is_locked:
                cache.delete(_key(challenge_id))
                return Response({"detail": "Too many wrong codes. Please sign in again.", "code": "admin_otp_expired"},
                                status=status.HTTP_400_BAD_REQUEST)
            cache.set(_key(challenge_id), state, timeout=max(1, int(OTP_TTL_SECONDS - (time.time() - state["sent_at"]))))
            return Response({"detail": f"Wrong code. {left} attempt{'s' if left != 1 else ''} left."}, status=status.HTTP_400_BAD_REQUEST)
        cache.delete(_key(challenge_id))
        user.reset_failed_logins()
        return complete_login(request, user)


class AdminLoginOtpResendView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AdminOtpThrottle]

    def post(self, request):
        from .views import enforce_csrf

        enforce_csrf(request)
        challenge_id = str(request.data.get("challenge_id", ""))[:100]
        state = cache.get(_key(challenge_id)) if challenge_id else None
        if not state:
            return Response({"detail": "This sign-in has expired. Please sign in again.", "code": "admin_otp_expired"},
                            status=status.HTTP_400_BAD_REQUEST)
        wait = int(RESEND_AFTER_SECONDS - (time.time() - state["sent_at"]))
        if wait > 0:
            return Response({"detail": f"Please wait {wait} seconds before asking for a new code.", "resend_after": wait},
                            status=status.HTTP_429_TOO_MANY_REQUESTS)
        if state["sends"] >= MAX_SENDS:
            return Response({"detail": "Too many codes sent. Please sign in again."}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        user = User.objects.filter(pk=state["user_id"], is_active=True).first()
        if user is None:
            cache.delete(_key(challenge_id))
            return Response({"detail": "This sign-in has expired. Please sign in again.", "code": "admin_otp_expired"},
                            status=status.HTTP_400_BAD_REQUEST)
        code = f"{secrets.randbelow(1_000_000):06d}"
        if not send_otp_email(user, code, describe_request(request)):
            return Response({"detail": "We could not send the code email. Please try again in a minute."},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        state.update(code=_hash(code), attempts=0, sends=state["sends"] + 1, sent_at=time.time())
        cache.set(_key(challenge_id), state, timeout=OTP_TTL_SECONDS)
        return Response({"detail": f"A new code was sent to {mask_email(user.email)}.", "resend_after": RESEND_AFTER_SECONDS,
                         "expires_in": OTP_TTL_SECONDS})


class AdminLoginActivityView(APIView):
    """An admin's own sign-in history: last sign-in before this one, and recent sign-ins."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role not in MFA_ROLES:
            raise PermissionDenied("Sign-in activity is available to admin accounts only.")
        records = list(AdminLoginRecord.objects.filter(user=request.user)[:20])
        return Response({
            "current": serialize_record(records[0]) if records else None,
            "previous": serialize_record(records[1]) if len(records) > 1 else None,
            "recent": [serialize_record(r) for r in records],
        })


class AllAdminLoginsView(APIView):
    """Super Admin: who signed in to the admin portal, when, from where."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.role != Role.SUPER_ADMIN:
            raise PermissionDenied("Only the Super Admin can see every admin sign-in.")
        rows = AdminLoginRecord.objects.select_related("user", "user__school")[:200]
        return Response({"results": [{
            **serialize_record(r),
            "user": {"id": str(r.user_id), "name": r.user.get_full_name() or r.user.email, "email": r.user.email,
                     "role": r.user.role, "school": getattr(r.user.school, "name", "") if r.user.school_id else ""},
        } for r in rows]})

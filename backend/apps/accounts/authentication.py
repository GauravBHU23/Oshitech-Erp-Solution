from django.conf import settings
import time
from rest_framework import exceptions
from rest_framework.authentication import CSRFCheck
from rest_framework_simplejwt.authentication import JWTAuthentication

from .sessions import touch_session

SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def enforce_csrf(request):
    # A native app never sends a browser Referer, and Django's CSRF middleware
    # rejects any HTTPS request outright when both Origin and Referer are
    # missing — so give it the Origin it would already accept (its own host,
    # which CsrfViewMiddleware._origin_verified trusts with no extra config).
    # The actual anti-forgery check — that the request also carries the right
    # csrftoken cookie + X-CSRFToken pair — still runs unchanged below; this
    # only supplies the header a browser would have sent for free.
    if request.META.get("HTTP_X_CLIENT") == "mobile" and "HTTP_ORIGIN" not in request.META:
        request.META["HTTP_ORIGIN"] = request.build_absolute_uri("/").rstrip("/")
    check = CSRFCheck(lambda r: None)
    check.process_request(request)
    reason = check.process_view(request, None, (), {})
    if reason:
        raise exceptions.PermissionDenied(f"CSRF check failed: {reason}")


class CookieJWTAuthentication(JWTAuthentication):
    """httpOnly cookie se JWT padhta hai (localStorage use nahi hota).
    Cookie auth me unsafe methods par CSRF token zaroori hai.
    Header (Bearer) bhi chalega: mobile app ke liye."""

    def authenticate(self, request):
        header = self.get_header(request)
        if header is not None:
            raw = self.get_raw_token(header)
        else:
            raw = request.COOKIES.get(settings.AUTH_COOKIE_ACCESS)
        if raw is None:
            return None
        validated = self.get_validated_token(raw)
        user = self.get_user(validated)
        try:
            auth_time = int(validated.get("auth_time", 0))
        except (TypeError, ValueError) as exc:
            raise exceptions.AuthenticationFailed("Invalid session.") from exc
        if not auth_time or time.time() - auth_time > settings.SESSION_MAX_HOURS * 3600:
            raise exceptions.AuthenticationFailed("Your session has expired. Please sign in again.")
        if header is None and request.method not in SAFE_METHODS:
            enforce_csrf(request)
        if not touch_session(user.pk, validated.get("sid")):
            raise exceptions.AuthenticationFailed("Your session has expired. Please sign in again.")
        return user, validated

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if user.school_id and not user.school.is_active:
            raise exceptions.AuthenticationFailed("This school account is inactive.")
        return user



class OptionalCookieJWTAuthentication(CookieJWTAuthentication):
    """Public files ke liye: purana/expired cookie ho to error nahi, bas anonymous maan lo."""

    def authenticate(self, request):
        try:
            return super().authenticate(request)
        except Exception:  # noqa: BLE001 — InvalidToken / AuthenticationFailed
            return None

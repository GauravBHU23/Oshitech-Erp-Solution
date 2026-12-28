"""Every API request gets a short reference ID; unexpected errors become clear JSON.

Without this, an unhandled error in a view returns Django's bare "Server Error (500)" HTML
page: the browser can't show a useful message and nobody can match a user's report to the
log line. Now the user sees a plain message plus a reference (e.g. "Reference: 7F3A9C21"),
the same reference is in the X-Request-ID header and in backend-errors.log next to the
traceback, so a developer can find the exact failure.
"""
import logging
import secrets

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DatabaseError, IntegrityError, InterfaceError, OperationalError
from django.db.models import ProtectedError, RestrictedError
from django.http import JsonResponse

log = logging.getLogger("oshitech.errors")

BUSY_MESSAGE = ("The server is under heavy load or briefly unavailable. Please wait a few seconds and try again. "
                "Your data is safe.")
SERVER_MESSAGE = "Something went wrong on our side. Please try again. If it keeps happening, share the reference with support."


def _is_api(request):
    return request.path.startswith("/api/")


class RequestIdMiddleware:
    """Tag each request with a reference ID and convert unhandled API errors to JSON."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.META.get("HTTP_X_REQUEST_ID", "")
        request.request_id = incoming[:32] if incoming.isalnum() and 8 <= len(incoming) <= 32 else secrets.token_hex(4).upper()
        response = self.get_response(request)
        response["X-Request-ID"] = request.request_id
        return response

    def process_exception(self, request, exception):
        if not _is_api(request):
            return None
        reference = getattr(request, "request_id", secrets.token_hex(4).upper())
        where = f"{request.method} {request.path}"
        user = getattr(request, "user", None)
        who = getattr(user, "pk", None) if getattr(user, "is_authenticated", False) else "anonymous"

        if isinstance(exception, DjangoValidationError):
            # e.g. "?exam=abc" where an ID is expected — a bad request, not a server failure.
            log.warning("ref=%s %s user=%s invalid input: %s", reference, where, who, exception)
            messages = [str(m) for m in getattr(exception, "messages", [])] or ["Some of the values sent are not valid."]
            return JsonResponse({"detail": " ".join(messages), "code": "invalid", "reference": reference}, status=400)
        if isinstance(exception, (ProtectedError, RestrictedError)):
            log.warning("ref=%s %s user=%s blocked delete: %s", reference, where, who, exception)
            return JsonResponse({
                "detail": "This record is still linked to other data (for example messages, marks or payments), so it can't be deleted. "
                          "Deactivate it instead, or remove the linked records first.",
                "code": "protected", "reference": reference,
            }, status=409)
        if isinstance(exception, IntegrityError):
            log.warning("ref=%s %s user=%s integrity error: %s", reference, where, who, exception)
            return JsonResponse({
                "detail": "This would create a duplicate or conflicting record. Refresh the page and check the existing data.",
                "code": "conflict", "reference": reference,
            }, status=409)
        if isinstance(exception, (OperationalError, InterfaceError)):
            log.error("ref=%s %s user=%s database unavailable", reference, where, who, exc_info=exception)
            response = JsonResponse({"detail": BUSY_MESSAGE, "code": "service_busy", "reference": reference}, status=503)
            response["Retry-After"] = "5"
            return response
        if isinstance(exception, DatabaseError):
            log.error("ref=%s %s user=%s database error", reference, where, who, exc_info=exception)
        else:
            log.error("ref=%s %s user=%s unhandled error", reference, where, who, exc_info=exception)
        return JsonResponse({"detail": SERVER_MESSAGE, "code": "server_error", "reference": reference}, status=500)

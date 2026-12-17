"""Port of backend/apps/subscriptions/access.py's subscription_allows /
backend/apps/core/permissions.py's SubscriptionAccessPermission — Django applies
this as a DRF permission class on ~20 ViewSets (library, fees, exams, attendance,
academics, teachers, students, notices, timetable, homework, id_cards, imports,
promotion). Retrofitting every one of those FastAPI routers individually would be
a much larger, higher-regression-risk change for the same net effect, so this is
ported as ASGI middleware instead: it inspects request.path + the authenticated
user's role/school exactly like Django's module_for_path() + subscription_allows(),
and blocks with 402/403 before the request ever reaches a route handler.

This duplicates one JWT-decode + two DB lookups that app/core/deps.py's
get_current_user() will also do moments later in the same request — acceptable
here (both are cheap, indexed lookups) because it keeps this gate fully
self-contained and lets every existing router stay untouched.

Any failure to resolve a valid authenticated user here is NOT an auth error —
it just means this gate has nothing to check, and the route's own
get_current_user dependency (which runs after this middleware) is the one
responsible for the real 401, exactly like Django's AnonymousUser short-circuit
in subscription_allows()'s first line.
"""
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.accounts.models import User
from app.config import get_settings
from app.core.roles import Role
from app.core.security.jwt import TokenError, decode_token
from app.db.base import async_session_maker
from app.schools.models import School
from app.subscriptions.access import access_snapshot
from app.subscriptions.models import SubscriptionStatus
from app.subscriptions.plans import PLAN_CATALOG

_PATH_MODULE_MARKERS = (
    ("/library-", "library"), ("/fee-", "fees"), ("/fees", "fees"),
    ("/exams", "exams"), ("/schedules", "exams"), ("/admit-cards", "exams"), ("/results", "exams"),
    ("/id-cards", "id_cards"), ("/students-import", "imports"), ("/promotion", "promotion"),
    ("/attendance", "attendance"), ("/academics/", "academics"), ("/teachers", "people"), ("/students", "people"),
    ("/notices", "notices"), ("/timetable", "timetable"), ("/homework", "homework"),
)
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _module_for_path(path: str) -> str | None:
    path = path.lower()
    for marker, module in _PATH_MODULE_MARKERS:
        if marker in path:
            return module
    return None


async def _resolve_user(request: Request):
    settings = get_settings()
    auth_header = request.headers.get("authorization")
    if auth_header is not None:
        if not auth_header.lower().startswith("bearer "):
            return None
        raw = auth_header[7:].strip()
    else:
        raw = request.cookies.get(settings.auth_cookie_access)
    if not raw:
        return None
    try:
        payload = decode_token(raw, expected_type="access")
    except TokenError:
        return None

    from sqlalchemy import select

    async with async_session_maker() as db:
        user = (await db.execute(select(User).where(User.id == payload.get("user_id")))).scalar_one_or_none()
        if user is None or not user.is_active:
            return None
        if not user.school_id:
            return user, None
        school = (await db.execute(select(School).where(School.id == user.school_id))).scalar_one_or_none()
        return user, school


class SubscriptionAccessMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        module = _module_for_path(request.url.path)
        if module is None:
            return await call_next(request)

        resolved = await _resolve_user(request)
        if resolved is None:
            return await call_next(request)
        user, school = resolved
        if user.role in (Role.SUPER_ADMIN.value, Role.STRE_ADMIN.value) or school is None:
            return await call_next(request)

        async with async_session_maker() as db:
            snapshot = await access_snapshot(db, school)
            await db.commit()  # persists access_snapshot()'s lazy EXPIRED transition, if any

        allowed = True
        if module not in PLAN_CATALOG[snapshot["plan"]]["modules"]:
            allowed = False
        elif snapshot["status"] == SubscriptionStatus.EXPIRED and request.method.upper() not in _SAFE_METHODS:
            allowed = False
        elif snapshot["status"] in (SubscriptionStatus.FAILED, SubscriptionStatus.CANCELLED):
            allowed = False

        if not allowed:
            # Matches Django's DRF BasePermission -> False: a flat 403 with the
            # same generic message every other permission denial in this app uses
            # (see app/core/crud_base.py's check_roles) — Django's
            # SubscriptionAccessPermission has no custom message/status override.
            return JSONResponse({"detail": "You do not have permission to perform this action."}, status_code=403)

        return await call_next(request)

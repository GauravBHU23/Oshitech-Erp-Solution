"""Port of backend/apps/accounts/admin_login_otp.py — admin email OTP, sign-in history and alerts.

The OTP challenge lives in the shared Redis cache with Django's key format and pickle
encoding, so a code issued by either backend can be verified by the other.
"""
import hashlib
import hmac
from ipaddress import ip_address
import re
import secrets
import time
from datetime import datetime, timezone as dt_timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts import service
from app.accounts.admin_mfa import MFA_ROLES
from app.accounts.models import AdminLoginRecord, User
from app.config import Settings, get_settings
from app.core.audit import get_client_ip, record_security_event
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.emails import _send, noreply_from, render
from app.core.errors import ApiError
from app.core.roles import Role
from app.core.security.rate_limit import shared_ip_rate_limit
from app.core.security.sessions import _django_cache_key, _dumps, _loads, get_redis

router = APIRouter()

OTP_TTL_SECONDS = 10 * 60
RESEND_AFTER_SECONDS = 60
MAX_ATTEMPTS = 5
MAX_SENDS = 5
ROLE_LABELS = {Role.SUPER_ADMIN.value: "Super Admin", Role.SCHOOL_ADMIN.value: "School Admin"}
IST = ZoneInfo("Asia/Kolkata")


def requires_email_otp(user: User) -> bool:
    return user.role in MFA_ROLES


def parse_user_agent(ua: str):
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


def _client_ip(request: Request) -> str | None:
    cloudflare = (request.headers.get("cf-connecting-ip") or "").strip()
    peer = get_client_ip(request, use_x_forwarded_for=False, num_proxies=None)
    for address in (cloudflare, peer):
        if address:
            try:
                return str(ip_address(address))
            except ValueError:
                continue
    return None


def describe_request(request: Request) -> dict:
    ua = (request.headers.get("user-agent") or "")[:400]
    browser, os_name, device = parse_user_agent(ua)

    def clean(name):
        value = (request.headers.get(name) or "").strip()
        return "" if value.upper() in {"", "XX", "T1"} else value[:80]

    return {"ip_address": _client_ip(request), "user_agent": ua, "browser": browser, "os": os_name, "device": device,
            "city": clean("cf-ipcity"), "region": clean("cf-region"), "country": clean("cf-ipcountry")}


def _location_text(info) -> str:
    return ", ".join(p for p in (info.get("city"), info.get("region"), info.get("country")) if p) or "Not available"


def _device_rows(info, moment: datetime):
    return [
        ("Time", moment.astimezone(IST).strftime("%d %b %Y, %I:%M %p")),
        ("Device", f"{info['device']} · {info['os']}"),
        ("Browser", info["browser"]),
        ("IP address", info["ip_address"] or "Not available"),
        ("Location", _location_text(info)),
    ]


def _full_name(user: User) -> str:
    return f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email


async def send_otp_email(user: User, code: str, info: dict) -> bool:
    rows = _device_rows(info, datetime.now(dt_timezone.utc))
    html = render(
        brand="erp",
        preheader=f"Your admin sign-in code is {code}", badge="Admin sign-in", badge_color="#4f46e5",
        title="Confirm it's you", greeting=f"Hello {_full_name(user)},",
        intro=f"Someone entered the correct password for your {ROLE_LABELS.get(user.role, 'admin')} account. "
              f"Enter this code to finish signing in. It is valid for {OTP_TTL_SECONDS // 60} minutes.",
        highlight_label="Sign-in code", highlight_value=" ".join(code), rows=rows,
        note=["Never share this code. Oshitech staff will never ask for it.",
              "If this was not you, change your password right away — your password is known to someone else."],
    )
    text = [f"Your Oshitech admin sign-in code is {code}.", f"It is valid for {OTP_TTL_SECONDS // 60} minutes.",
            *[f"{label}: {value}" for label, value in rows], "If this was not you, change your password right away."]
    ok, _ = await _send(user.email, f"Oshitech Admin | {code} is your sign-in code", text, html, from_email=noreply_from())
    return ok


async def send_signin_alert(user: User, record: AdminLoginRecord, settings: Settings) -> bool:
    info = {f: getattr(record, f) for f in ("ip_address", "browser", "os", "device", "city", "region", "country")}
    rows = _device_rows(info, record.created_at)
    html = render(
        brand="erp",
        preheader="New sign-in to your Oshitech admin account", badge="Security alert", badge_color="#dc2626",
        title="New sign-in to your account", greeting=f"Hello {_full_name(user)},",
        intro=f"Your {ROLE_LABELS.get(user.role, 'admin')} account was just signed in to. Details are below.",
        rows=rows, cta=("Review sign-in activity", f"{settings.site_url.rstrip('/')}/login"),
        note=["If this was you, no action is needed.",
              "If you don't recognise this sign-in, change your password immediately and inform the Super Admin."],
    )
    text = ["New sign-in to your Oshitech admin account.", *[f"{label}: {value}" for label, value in rows],
            "If you don't recognise this sign-in, change your password immediately."]
    ok, _ = await _send(user.email, "Oshitech Admin | New sign-in to your account", text, html, from_email=noreply_from())
    return ok


def _key(challenge_id: str) -> str:
    return _django_cache_key(f"auth:admin-login-otp:{challenge_id}")


def _hash(code: str, settings: Settings) -> str:
    return hmac.new(settings.django_secret_key.encode(), code.encode(), hashlib.sha256).hexdigest()


def mask_email(email: str) -> str:
    name, _, domain = email.partition("@")
    shown = name[:2] if len(name) > 3 else name[:1]
    return f"{shown}{'•' * max(2, len(name) - len(shown))}@{domain}"


async def _get_state(challenge_id: str):
    if not challenge_id:
        return None
    value = _loads(await get_redis().get(_key(challenge_id)), admin_otp=True)
    return value if isinstance(value, dict) else None


async def _set_state(challenge_id: str, state: dict, ttl: int):
    await get_redis().set(_key(challenge_id), _dumps(state), ex=max(1, ttl))


async def start_challenge(request: Request, user: User, settings: Settings) -> Response:
    from fastapi.responses import JSONResponse

    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge_id = secrets.token_urlsafe(32)
    if not await send_otp_email(user, code, describe_request(request)):
        raise ApiError(status.HTTP_503_SERVICE_UNAVAILABLE, "We could not send the sign-in code email. Please try again in a minute.")
    await _set_state(challenge_id, {"user_id": str(user.id), "code": _hash(code, settings), "attempts": 0, "sends": 1,
                                    "sent_at": time.time(), "portal_role": user.role}, OTP_TTL_SECONDS)
    return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content={
        "code": "admin_email_otp_required", "detail": f"We sent a 6-digit sign-in code to {mask_email(user.email)}.",
        "challenge_id": challenge_id, "email_hint": mask_email(user.email),
        "expires_in": OTP_TTL_SECONDS, "resend_after": RESEND_AFTER_SECONDS,
    })


def serialize_record(record: AdminLoginRecord | None):
    if record is None:
        return None
    return {"id": str(record.id), "created_at": record.created_at.isoformat(), "ip_address": str(record.ip_address) if record.ip_address else None,
            "browser": record.browser, "os": record.os, "device": record.device, "city": record.city,
            "region": record.region, "country": record.country, "location": record.location}


async def record_signin(db: AsyncSession, request: Request, user: User, settings: Settings):
    previous = (await db.execute(select(AdminLoginRecord).where(AdminLoginRecord.user_id == user.id)
                                 .order_by(AdminLoginRecord.created_at.desc()).limit(1))).scalar_one_or_none()
    record = AdminLoginRecord(user_id=user.id, created_at=datetime.now(dt_timezone.utc), **describe_request(request))
    db.add(record)
    await db.flush()
    # No alert email: every admin sign-in already needs the emailed OTP; history is shown in the portal.
    return record, previous


@router.post("/login/verify-otp/", dependencies=[Depends(shared_ip_rate_limit(scope="admin_login_otp", limit=20, window_seconds=60))])
async def verify_otp(request: Request, response: Response, db: AsyncSession = Depends(get_db_session), settings: Settings = Depends(get_settings)):
    from app.accounts.router_auth import _enforce_csrf_or_raise, complete_login

    _enforce_csrf_or_raise(request)
    body = await request.json()
    challenge_id = str(body.get("challenge_id", ""))[:100]
    code = "".join(ch for ch in str(body.get("code", "")) if ch.isdigit())
    state = await _get_state(challenge_id)
    if not state:
        raise ApiError(400, {"detail": "This sign-in code has expired. Please sign in again.", "code": "admin_otp_expired"})
    user = await db.get(User, __import__("uuid").UUID(state["user_id"]))
    if user is None or not user.is_active or user.role != state["portal_role"] or service.is_locked(user):
        await get_redis().delete(_key(challenge_id))
        raise ApiError(403, "This account can't sign in right now. Please try again later.")
    if len(code) != 6 or not hmac.compare_digest(state["code"], _hash(code, settings)):
        state["attempts"] += 1
        await service.register_failed_login(db, user, settings)
        await record_security_event(db, request, "mfa_failure", email=user.email, user=user, details={"reason": "invalid_email_otp"})
        await db.commit()
        left = MAX_ATTEMPTS - state["attempts"]
        if left <= 0 or service.is_locked(user):
            await get_redis().delete(_key(challenge_id))
            raise ApiError(400, {"detail": "Too many wrong codes. Please sign in again.", "code": "admin_otp_expired"})
        await _set_state(challenge_id, state, int(OTP_TTL_SECONDS - (time.time() - state["sent_at"])))
        raise ApiError(400, f"Wrong code. {left} attempt{'s' if left != 1 else ''} left.")
    await get_redis().delete(_key(challenge_id))
    await service.reset_failed_logins(db, user)
    return await complete_login(db, request, response, user, settings)


@router.post("/login/resend-otp/", dependencies=[Depends(shared_ip_rate_limit(scope="admin_login_otp", limit=20, window_seconds=60))])
async def resend_otp(request: Request, db: AsyncSession = Depends(get_db_session), settings: Settings = Depends(get_settings)):
    from app.accounts.router_auth import _enforce_csrf_or_raise
    from fastapi.responses import JSONResponse

    _enforce_csrf_or_raise(request)
    body = await request.json()
    challenge_id = str(body.get("challenge_id", ""))[:100]
    state = await _get_state(challenge_id)
    if not state:
        raise ApiError(400, {"detail": "This sign-in has expired. Please sign in again.", "code": "admin_otp_expired"})
    wait = int(RESEND_AFTER_SECONDS - (time.time() - state["sent_at"]))
    if wait > 0:
        return JSONResponse(status_code=429, content={"detail": f"Please wait {wait} seconds before asking for a new code.", "resend_after": wait})
    if state["sends"] >= MAX_SENDS:
        return JSONResponse(status_code=429, content={"detail": "Too many codes sent. Please sign in again."})
    user = await db.get(User, __import__("uuid").UUID(state["user_id"]))
    if user is None or not user.is_active:
        await get_redis().delete(_key(challenge_id))
        raise ApiError(400, {"detail": "This sign-in has expired. Please sign in again.", "code": "admin_otp_expired"})
    code = f"{secrets.randbelow(1_000_000):06d}"
    if not await send_otp_email(user, code, describe_request(request)):
        raise ApiError(503, "We could not send the code email. Please try again in a minute.")
    state.update(code=_hash(code, settings), attempts=0, sends=state["sends"] + 1, sent_at=time.time())
    await _set_state(challenge_id, state, OTP_TTL_SECONDS)
    return {"detail": f"A new code was sent to {mask_email(user.email)}.", "resend_after": RESEND_AFTER_SECONDS, "expires_in": OTP_TTL_SECONDS}


@router.get("/login-activity/")
async def login_activity(db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(get_current_user)):
    if current.user.role not in MFA_ROLES:
        raise ApiError(403, "Sign-in activity is available to admin accounts only.")
    records = (await db.execute(select(AdminLoginRecord).where(AdminLoginRecord.user_id == current.user.id)
                                .order_by(AdminLoginRecord.created_at.desc()).limit(20))).scalars().all()
    return {"current": serialize_record(records[0]) if records else None,
            "previous": serialize_record(records[1]) if len(records) > 1 else None,
            "recent": [serialize_record(r) for r in records]}


@router.get("/admin-logins/")
async def all_admin_logins(db: AsyncSession = Depends(get_db_session), current: AuthenticatedUser = Depends(get_current_user)):
    from app.schools.models import School

    if current.user.role != Role.SUPER_ADMIN.value:
        raise ApiError(403, "Only the Super Admin can see every admin sign-in.")
    rows = (await db.execute(select(AdminLoginRecord, User, School.name).join(User, User.id == AdminLoginRecord.user_id)
                             .outerjoin(School, School.id == User.school_id)
                             .order_by(AdminLoginRecord.created_at.desc()).limit(200))).all()
    return {"results": [{**serialize_record(r), "user": {"id": str(u.id), "name": _full_name(u), "email": u.email, "role": u.role, "school": school or ""}}
                        for r, u, school in rows]}

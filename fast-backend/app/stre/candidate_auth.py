"""Ports backend/apps/stre/candidate_auth.py — registration no. (username) + date of
birth as DDMMYYYY (password). Separate, single-cookie JWT session — intentionally NOT
built on app.accounts (that's for staff User rows; candidates are StreRegistration
rows, a different identity entirely). One token, no refresh: a 12-hour exam-day
session is enough and keeps this self-contained.

Existing access_token-link flow (status/admit-card/exam pages) is untouched — this is
an additional way in, not a replacement."""
import time
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response, status
from jose import JWTError, jwt as jose_jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.audit import record_security_event
from app.core.deps import get_db_session
from app.core.errors import ApiError
from app.core.security.captcha import CaptchaError, check_captcha_and_turnstile
from app.core.security.jwt import ALGORITHM
from app.core.security.rate_limit import shared_school_limit
from app.core.security.sessions import get_server_boot_id
from app.stre.models import StreExam, StreRegistration
from app.stre.schemas import StreCandidateLoginIn, StreCandidateLoginOut, StreCandidateMeOut

SECURITY_EVENT_STRE_CANDIDATE_LOGIN_FAILURE = "stre_candidate_login_failure"
TOKEN_TYPE = "stre_candidate"
REG_ID_CLAIM = "stre_reg_id"

router = APIRouter(prefix="/candidate", tags=["stre-candidate"])


async def _issue_token(reg: StreRegistration, settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "token_type": TOKEN_TYPE,
        "exp": now + timedelta(hours=settings.stre_candidate_session_hours),
        "iat": now,
        "jti": uuid.uuid4().hex,
        REG_ID_CLAIM: str(reg.id),
        "auth_time": int(time.time()),
        "boot_id": await get_server_boot_id(),
    }
    return jose_jwt.encode(payload, settings.django_secret_key, algorithm=ALGORITHM)


def _set_candidate_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        settings.stre_candidate_cookie, token,
        max_age=settings.stre_candidate_session_hours * 3600, path="/",
        httponly=True, secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite, domain=settings.auth_cookie_domain,
    )


async def get_current_candidate(
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> StreRegistration:
    raw = request.cookies.get(settings.stre_candidate_cookie)
    if not raw:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Please sign in to the candidate portal.")
    try:
        payload = jose_jwt.decode(raw, settings.django_secret_key, algorithms=[ALGORITHM])
    except JWTError:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Your session has expired. Please sign in again.")
    if payload.get("token_type") != TOKEN_TYPE:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Invalid session.")
    if payload.get("boot_id") != await get_server_boot_id():
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Your session has expired. Please sign in again.")
    reg_id = payload.get(REG_ID_CLAIM)
    if not reg_id:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Invalid session.")
    try:
        reg_uuid = uuid.UUID(str(reg_id))
    except (ValueError, TypeError):
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Invalid session.")
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.id == reg_uuid))).scalar_one_or_none()
    if reg is None:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Invalid session.")
    if not reg.login_enabled:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "The exam portal has been closed by the admin for this registration. Contact the STRE exam cell if you believe this is a mistake.")
    return reg


@router.post(
    "/login/",
    response_model=StreCandidateLoginOut,
    dependencies=[Depends(shared_school_limit("stre_candidate_login", "registration_no", 10, 120))],
)
async def candidate_login(
    body: StreCandidateLoginIn,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
):
    try:
        await check_captcha_and_turnstile(
            db, body.captcha_id, body.captcha, body.turnstile_token,
            request.client.host if request.client else None,
        )
    except CaptchaError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"captcha": [str(exc)]})

    registration_no = body.registration_no.strip().upper()
    password = body.password.strip()
    if not registration_no or not password:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Enter your registration number and password.")

    reg = (await db.execute(select(StreRegistration).where(StreRegistration.registration_no == registration_no))).scalar_one_or_none()
    if reg is None or not reg.date_of_birth or password != reg.date_of_birth.strftime("%d%m%Y"):
        await record_security_event(
            db, request, SECURITY_EVENT_STRE_CANDIDATE_LOGIN_FAILURE,
            details={"reason": "stre_candidate_invalid_credentials", "registration_no": registration_no},
        )
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Invalid registration number or password.")
    if not reg.login_enabled:
        raise ApiError(status.HTTP_403_FORBIDDEN, {"detail": "The exam portal has not been opened by the admin yet. Please check back closer to your exam date, or contact the STRE exam cell if you believe this is a mistake.", "code": "portal_not_open"})

    token = await _issue_token(reg, settings)
    _set_candidate_cookie(response, token, settings)
    return StreCandidateLoginOut(detail="Logged in.", registration_no=reg.registration_no, full_name=f"{reg.first_name} {reg.last_name}".strip())


@router.post("/logout/")
async def candidate_logout(response: Response, settings: Settings = Depends(get_settings)):
    response.delete_cookie(settings.stre_candidate_cookie, path="/", domain=settings.auth_cookie_domain)
    return {"detail": "Logged out."}


@router.get("/me/", response_model=StreCandidateMeOut)
async def candidate_me(
    db: AsyncSession = Depends(get_db_session),
    reg: StreRegistration = Depends(get_current_candidate),
):
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    return StreCandidateMeOut(
        registration_no=reg.registration_no,
        full_name=f"{reg.first_name} {reg.last_name}".strip(),
        roll_no=reg.roll_no,
        status=reg.status,
        status_label=reg.STATUS_LABELS.get(reg.status, reg.status),
        exam_mode=reg.exam_mode,
        exam_title=exam.title,
        exam_date=exam.exam_date,
        access_token=reg.access_token,
    )

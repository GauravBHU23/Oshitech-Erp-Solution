"""Ports backend/apps/accounts/views.py's CsrfView/LoginCaptchaView/LoginView/
RefreshView/LogoutView/MeView/PasswordChangeView — response shapes, cookie
attributes, and error messages all verified against the Django source directly."""
from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts import service
from app.accounts.admin_mfa import verify_admin_factor
from app.accounts.admin_login_otp import record_signin as record_admin_signin, requires_email_otp, serialize_record as serialize_login_record, start_challenge as start_admin_email_otp
from app.accounts.models import RegistrationRequest, User
from app.accounts.schemas import LoginIn, LoginOut, MeOut, MobileTokensOut, PasswordChangeIn, SessionInfoOut, UserOut
from app.config import Settings, get_settings
from app.core.audit import record_security_event
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.roles import Role
from app.core.security import csrf
from app.core.security.captcha import CaptchaError, check_captcha_and_turnstile, new_captcha
from app.core.security.jwt import TokenError, auth_time_expired, decode_token
from app.core.security.password_validation import user_similarity_attributes, validate_password_strength
from app.core.security.passwords import hash_password, verify_password
from app.core.security.rate_limit import shared_ip_rate_limit
from app.core.security.sessions import acquire_refresh_lock, revoke_session, session_is_active, touch_session
from app.schools.models import School
from app.students.models import Student
from app.teachers.models import Teacher

SECURITY_EVENT_LOGIN_FAILURE = "login_failure"
SECURITY_EVENT_ACCOUNT_LOCKED = "account_locked"
SECURITY_EVENT_MFA_FAILURE = "mfa_failure"

router = APIRouter()


def _set_cookies(response: Response, settings: Settings, access: str, refresh: str | None = None) -> None:
    common = dict(httponly=True, secure=settings.auth_cookie_secure, samesite=settings.auth_cookie_samesite, domain=settings.auth_cookie_domain)
    response.set_cookie(settings.auth_cookie_access, access, max_age=settings.access_token_lifetime_minutes * 60, path="/", **common)
    if refresh:
        response.set_cookie(settings.auth_cookie_refresh, refresh, max_age=settings.session_idle_minutes * 60, path=settings.auth_refresh_cookie_path, **common)
    response.delete_cookie("access_token", path="/", domain=settings.auth_cookie_domain)
    response.delete_cookie("refresh_token", path=settings.auth_refresh_cookie_path, domain=settings.auth_cookie_domain)


def _clear_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(settings.auth_cookie_access, path="/", domain=settings.auth_cookie_domain)
    response.delete_cookie(settings.auth_cookie_refresh, path=settings.auth_refresh_cookie_path, domain=settings.auth_cookie_domain)
    response.delete_cookie("access_token", path="/", domain=settings.auth_cookie_domain)
    response.delete_cookie("refresh_token", path=settings.auth_refresh_cookie_path, domain=settings.auth_cookie_domain)


def _is_mobile_client(request: Request) -> bool:
    return request.headers.get("x-client", "").strip().lower() == "mobile"


def _enforce_csrf_or_raise(request: Request) -> None:
    try:
        csrf.enforce_csrf(request)
    except csrf.CsrfError as exc:
        raise ApiError(status.HTTP_403_FORBIDDEN, f"CSRF check failed: {exc}")


@router.get("/csrf/")
async def csrf_cookie(response: Response, settings: Settings = Depends(get_settings)):
    """Matches Django's @ensure_csrf_cookie CsrfView — issues the non-httpOnly
    csrftoken cookie the frontend reads via JS to send as X-CSRFToken."""
    token = csrf.generate_csrf_token()
    response.set_cookie(
        csrf.CSRF_COOKIE_NAME, token, httponly=False,
        secure=settings.auth_cookie_secure, samesite=settings.csrf_cookie_samesite, domain=settings.csrf_cookie_domain,
    )
    return {"detail": "CSRF cookie set."}


@router.get(
    "/captcha/",
    dependencies=[Depends(shared_ip_rate_limit(scope="login_captcha", limit=60, window_seconds=60))],
)
async def captcha(db: AsyncSession = Depends(get_db_session)):
    """Matches Django's LoginCaptchaView — issues a fresh text captcha for the
    login form (captcha_id + inline SVG)."""
    record, svg = await new_captcha(db)
    return {"id": str(record.id), "svg": svg}


@router.post(
    "/login/",
    response_model=LoginOut,
    dependencies=[Depends(shared_ip_rate_limit(scope="login", limit=10, window_seconds=60))],
)
async def login(
    payload: LoginIn,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
):
    _enforce_csrf_or_raise(request)
    # Captcha + Turnstile before any account lookup — every attempt faces the same
    # challenge, matching Django's LoginView ordering exactly.
    try:
        await check_captcha_and_turnstile(
            db, payload.captcha_id, payload.captcha, payload.turnstile_token,
            request.client.host if request.client else None,
        )
    except CaptchaError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"captcha": [str(exc)]})

    email = payload.email.lower()
    existing = await service.get_user_by_email(db, email)
    invalid_credentials = ApiError(status.HTTP_401_UNAUTHORIZED, "Invalid email or password.")

    if payload.portal_role and (existing is None or existing.role != payload.portal_role):
        # Same reply for unknown and other-portal emails (never names the other portal) — mirrors Django.
        from app.accounts.password_reset import no_account_message
        await record_security_event(db, request, SECURITY_EVENT_LOGIN_FAILURE, email=email, user=existing, details={"reason": "portal_role_mismatch" if existing else "unknown_email"})
        raise ApiError(status.HTTP_401_UNAUTHORIZED, no_account_message(payload.portal_role))
    if existing and service.is_locked(existing):
        await record_security_event(db, request, SECURITY_EVENT_ACCOUNT_LOCKED, email=email, user=existing, details={"reason": "already_locked"})
        raise ApiError(status.HTTP_423_LOCKED, "This account is temporarily locked. Please try again later.")

    if existing is None or not existing.is_active or not verify_password(existing.password, payload.password):
        if existing and not existing.is_active and verify_password(existing.password, payload.password):
            # Approved-but-not-yet-activated accounts get a specific status message,
            # not the generic invalid-credentials response.
            if existing.role == Role.STUDENT.value:
                student = (await db.execute(select(Student).where(Student.user_id == existing.id, Student.is_active.is_(False)))).scalar_one_or_none()
                if student:
                    raise ApiError(status.HTTP_403_FORBIDDEN, "Your registration is approved. The school must assign your classroom and activate your profile before you can sign in.")
            if existing.role == Role.TEACHER.value:
                teacher = (await db.execute(select(Teacher).where(Teacher.user_id == existing.id, Teacher.is_active.is_(False)))).scalar_one_or_none()
                if teacher:
                    raise ApiError(status.HTTP_403_FORBIDDEN, "Your registration is approved. The school must assign your classes and activate your profile before you can sign in.")
            raise ApiError(status.HTTP_403_FORBIDDEN, "Portal login is disabled. Contact your school administrator.")
        if existing:
            await service.register_failed_login(db, existing, settings)
            await record_security_event(db, request, SECURITY_EVENT_LOGIN_FAILURE, email=email, user=existing, details={"reason": "invalid_credentials"})
            if service.is_locked(existing):
                await record_security_event(db, request, SECURITY_EVENT_ACCOUNT_LOCKED, email=email, user=existing, details={"reason": "failed_login_threshold"})
        else:
            pending = (await db.execute(
                select(RegistrationRequest).where(RegistrationRequest.email == email, RegistrationRequest.status == "pending")
            )).scalar_one_or_none()
            if pending and pending.password_hash and verify_password(pending.password_hash, payload.password):
                if payload.portal_role and pending.role != payload.portal_role:
                    raise invalid_credentials
                raise ApiError(status.HTTP_403_FORBIDDEN, "Your registration is waiting for school admin approval. You can sign in after your school approves it.")
            await record_security_event(db, request, SECURITY_EVENT_LOGIN_FAILURE, email=email, details={"reason": "unknown_account"})
        # Same message: attacker ko pata na chale ki email exist karta hai ya nahi
        raise invalid_credentials

    user = existing
    if user.school_id:
        school_active = await db.scalar(select(School.is_active).where(School.id == user.school_id))
        if not school_active:
            raise ApiError(status.HTTP_403_FORBIDDEN, "This school account is inactive.")

    if not await verify_admin_factor(db, settings, user, payload.authenticator_code):
        await service.register_failed_login(db, user, settings)
        await record_security_event(db, request, SECURITY_EVENT_MFA_FAILURE, email=email, user=user, details={"reason": "invalid_mfa"})
        if service.is_locked(user):
            await record_security_event(db, request, SECURITY_EVENT_ACCOUNT_LOCKED, email=email, user=user, details={"reason": "mfa_failure_threshold"})
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": "Enter a valid authenticator or recovery code.", "code": "admin_mfa_required"})

    if requires_email_otp(user):
        # Admin portal: password is right, now the emailed code is the second step.
        return await start_admin_email_otp(request, user, settings)
    await service.reset_failed_logins(db, user)
    return await complete_login(db, request, response, user, settings)


async def complete_login(db: AsyncSession, request: Request, response: Response, user: User, settings: Settings):
    """Issue the session after every check has passed (password, authenticator, email OTP)."""
    # Match Django: one active login per account across both API backends.
    await service.revoke_all_user_tokens(db, user)
    access, refresh, refresh_payload = await service.issue_session(db, user)
    _set_cookies(response, settings, access, refresh)
    tokens = MobileTokensOut(access=access, refresh=refresh) if _is_mobile_client(request) else None
    out = LoginOut(user=UserOut.model_validate(user), session=SessionInfoOut(**service.session_info(settings, refresh_payload)), tokens=tokens)
    if requires_email_otp(user):
        _record, previous = await record_admin_signin(db, request, user, settings)
        await db.commit()
        out.last_sign_in = serialize_login_record(previous)
    return out


@router.post("/refresh/")
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
):
    _enforce_csrf_or_raise(request)
    token = request.cookies.get(settings.auth_cookie_refresh)
    if not token and _is_mobile_client(request):
        # Mobile has no httpOnly cookie jar to rely on — it resends the refresh
        # token it stored itself (from login's `tokens.refresh`) in the body.
        body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
        token = body.get("refresh")
    if not token:
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "No refresh token.")

    try:
        payload = decode_token(token, expected_type="refresh")
    except TokenError:
        _clear_cookies(response, settings)
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Your session has expired. Please sign in again.")

    if await service.is_jti_blacklisted(db, payload.get("jti")):
        _clear_cookies(response, settings)
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Your session has expired. Please sign in again.")

    if not await acquire_refresh_lock(payload.get("jti")):
        raise ApiError(status.HTTP_409_CONFLICT, "This refresh token is already being used. Please retry shortly.")

    if auth_time_expired(payload, session_max_hours=settings.session_max_hours):
        await service.blacklist_jti(db, payload.get("jti"))
        await db.commit()
        _clear_cookies(response, settings)
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Your session has ended. Please sign in again.")

    if not await session_is_active(payload.get("user_id"), payload.get("sid")):
        _clear_cookies(response, settings)
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Your session has expired. Please sign in again.")

    user = (await db.execute(select(User).where(User.id == payload.get("user_id")))).scalar_one_or_none()
    school_active = True
    if user and user.school_id:
        school_active = bool(await db.scalar(select(School.is_active).where(School.id == user.school_id)))
    if user is None or not user.is_active or not school_active:
        if user is not None:
            await service.revoke_all_user_tokens(db, user)
        else:
            await revoke_session(payload.get("user_id"), payload.get("sid"))
        _clear_cookies(response, settings)
        raise ApiError(status.HTTP_401_UNAUTHORIZED, "Your account is no longer active. Please contact your administrator.")

    new_access, new_refresh, new_payload = await service.rotate_session(db, payload)
    await touch_session(payload.get("user_id"), payload.get("sid"))
    _set_cookies(response, settings, new_access, new_refresh)
    result = {"detail": "refreshed", "session": service.session_info(settings, payload)}
    if _is_mobile_client(request):
        result["tokens"] = {"access": new_access, "refresh": new_refresh}
    return result


@router.post("/logout/")
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
):
    _enforce_csrf_or_raise(request)
    refresh_cookie = request.cookies.get(settings.auth_cookie_refresh)
    if refresh_cookie:
        try:
            payload = decode_token(refresh_cookie, expected_type="refresh")
            await service.blacklist_jti(db, payload.get("jti"))
            await db.commit()
            await revoke_session(payload.get("user_id"), payload.get("sid"))
        except TokenError:
            pass
    access_cookie = request.cookies.get(settings.auth_cookie_access)
    if access_cookie:
        try:
            access_payload = decode_token(access_cookie, expected_type="access")
            await revoke_session(access_payload.get("user_id"), access_payload.get("sid"))
        except TokenError:
            pass
    _clear_cookies(response, settings)
    return {"detail": "Logged out."}


@router.get("/me/", response_model=MeOut)
async def me(current: AuthenticatedUser = Depends(get_current_user), settings: Settings = Depends(get_settings)):
    data = UserOut.model_validate(current.user).model_dump()
    data["session"] = service.session_info(settings)
    return data


@router.post("/change-password/")
async def change_password(
    payload: PasswordChangeIn,
    response: Response,
    db: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    current: AuthenticatedUser = Depends(get_current_user),
):
    user = current.user
    if not verify_password(user.password, payload.current_password):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"current_password": ["Current password is incorrect."]})
    if verify_password(user.password, payload.new_password):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"new_password": ["Choose a password different from your current password."]})
    strength_errors = validate_password_strength(
        payload.new_password, user_similarity_attributes(first_name=user.first_name, last_name=user.last_name, email=user.email),
    )
    if strength_errors:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"new_password": strength_errors})

    user.password = hash_password(payload.new_password)
    await db.commit()
    await service.revoke_all_user_tokens(db, user)
    access, refresh_token, refresh_payload = await service.issue_session(db, user)
    _set_cookies(response, settings, access, refresh_token)
    return {"detail": "Password updated. Other signed-in sessions have been revoked.", "session": service.session_info(settings, refresh_payload)}

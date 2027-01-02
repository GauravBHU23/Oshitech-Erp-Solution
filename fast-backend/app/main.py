"""FastAPI entrypoint — mirrors backend/config/urls.py's top-level wiring
(health check, CORS, /api/v1/ prefix) and backend/config/settings/base.py's
CORS_ALLOW_CREDENTIALS=True (the frontend's fetch() always sends credentials:"include")."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.academics.router import (
    academic_year_router, classroom_router, course_router, extra_router as academics_extra_router,
    subject_router, teaching_assignment_router,
)
from app.accounts.admin_mfa import router as admin_mfa_router
from app.accounts.password_reset import router as accounts_password_reset_router
from app.accounts.router_auth import router as auth_router
from app.accounts.admin_login_otp import router as admin_login_otp_router
from app.accounts.router_profile import router as accounts_profile_router
from app.accounts.router_registration import router as accounts_registration_router
from app.attendance.router import router as attendance_router
from app.campus.router import (
    appointment_router as campus_appointment_router,
    homework_router as campus_homework_router,
    inventory_item_router as campus_inventory_item_router,
    inventory_transaction_router as campus_inventory_transaction_router,
    leave_router as campus_leave_router,
    library_book_router as campus_library_book_router,
    library_loan_router as campus_library_loan_router,
    notice_router as campus_notice_router,
    public_notice_router as campus_public_notice_router,
    payroll_run_router as campus_payroll_run_router,
    payslip_router as campus_payslip_router,
    salary_structure_router as campus_salary_structure_router,
    timetable_router as campus_timetable_router,
    transport_assignment_router as campus_transport_assignment_router,
    transport_route_router as campus_transport_route_router,
    transport_stop_router as campus_transport_stop_router,
    transport_vehicle_router as campus_transport_vehicle_router,
)
from app.campus.fee_checkout_router import checkout_router as campus_fee_checkout_router
from app.campus.fees_router import (
    invoice_router as campus_fee_invoice_router,
    payment_router as campus_fee_payment_router,
    structure_router as campus_fee_structure_router,
)
from app.campus.tasks import run_fee_checkout_reconciliation_loop
from app.config import Settings, get_settings, validate_production_security
from app.core.errors import register_exception_handlers
from app.core.router import communication_router, scheduled_report_router
from app.core.router_admin import router as admin_router
from app.core.router_notifications import router as notifications_router
from app.core.router_public import router as core_public_router
from app.core.router_mentors import router as core_mentors_router
from app.core.router_webteam import router as core_webteam_router
from app.core.router_feedback import router as core_feedback_router
from app.core.router_support import router as support_router
from app.students.router_parent import router as students_parent_router
from app.students.router_parent_portal import router as parent_portal_router
from app.core.tasks import (
    run_chat_purge_loop,
    run_due_family_notification_loop,
    run_notification_email_loop,
    run_scheduled_communication_loop,
    run_scheduled_report_loop,
)
from app.core.security.sessions import get_redis, rotate_server_boot_id
from app.db.base import async_session_maker, engine
from app.exams.router import router as exams_router
from app.schools.router import router as schools_router
from app.stre.admin_router import router as stre_admin_router
from app.stre.candidate_auth import router as stre_candidate_router
from app.stre.exam_router import router as stre_exam_router
from app.stre.public_router import router as stre_public_router
from app.stre.results_router import router as stre_results_router
from app.stre.tasks import run_security_purge_loop, run_stre_exam_auto_submit_loop, run_stre_payment_sync_loop
from app.students.router import router as students_router
from app.students.tasks import run_import_credential_purge_loop
from app.subscriptions.middleware import SubscriptionAccessMiddleware
from app.subscriptions.router import router as subscriptions_router
from app.subscriptions.tasks import run_subscription_expiry_reminder_loop
from app.teachers.router import router as teachers_router

settings = get_settings()

if settings.sentry_dsn:
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration

    def _sanitize_sentry_event(event, hint):
        request = event.get("request")
        if isinstance(request, dict):
            for key in ("cookies", "data", "query_string"):
                request.pop(key, None)
            url = request.get("url")
            if isinstance(url, str):
                request["url"] = url.split("?", 1)[0]
            headers = request.get("headers")
            if isinstance(headers, dict):
                request["headers"] = {
                    key: value for key, value in headers.items()
                    if key.lower() not in {"authorization", "cookie", "set-cookie", "x-csrftoken"}
                }
        return event

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        integrations=[FastApiIntegration()],
        send_default_pii=False,
        before_send=_sanitize_sentry_event,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_production_security(settings)
    try:
        await rotate_server_boot_id()
    except Exception:
        pass
    background_tasks = [
        asyncio.create_task(run_security_purge_loop()),
        asyncio.create_task(run_stre_payment_sync_loop()),
        asyncio.create_task(run_stre_exam_auto_submit_loop()),
        asyncio.create_task(run_chat_purge_loop()),
        asyncio.create_task(run_notification_email_loop()),
        asyncio.create_task(run_due_family_notification_loop()),
        asyncio.create_task(run_import_credential_purge_loop()),
        asyncio.create_task(run_fee_checkout_reconciliation_loop()),
        asyncio.create_task(run_scheduled_communication_loop()),
        asyncio.create_task(run_scheduled_report_loop()),
        asyncio.create_task(run_subscription_expiry_reminder_loop()),
    ]
    try:
        yield
    finally:
        for task in background_tasks:
            task.cancel()
        try:
            await rotate_server_boot_id()
        except Exception:
            pass
        await engine.dispose()


app = FastAPI(
    title="Oshitech Education ERP API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
)

register_exception_handlers(app)

# add_middleware() inserts at position 0, so the LAST one added here ends up
# OUTERMOST (runs first). Order below (innermost -> outermost, i.e. this list's
# first entry runs last, right before routing): SubscriptionAccessMiddleware,
# then CORSMiddleware, then TrustedHostMiddleware — so host/CORS checks still
# run before this gate even looks at the request.
app.add_middleware(SubscriptionAccessMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRFToken", "X-Client", "ngrok-skip-browser-warning"],
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts_list)

app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(admin_login_otp_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(accounts_profile_router, prefix="/api/v1/auth")
app.include_router(accounts_registration_router, prefix="/api/v1/auth")
app.include_router(accounts_password_reset_router, prefix="/api/v1/auth")
app.include_router(admin_mfa_router, prefix="/api/v1/auth")

app.include_router(academic_year_router, prefix="/api/v1/academics")
app.include_router(course_router, prefix="/api/v1/academics")
app.include_router(subject_router, prefix="/api/v1/academics")
app.include_router(classroom_router, prefix="/api/v1/academics")
app.include_router(teaching_assignment_router, prefix="/api/v1/academics")
app.include_router(academics_extra_router, prefix="/api/v1/academics")

app.include_router(teachers_router, prefix="/api/v1")
app.include_router(attendance_router, prefix="/api/v1")
app.include_router(schools_router, prefix="/api/v1")
app.include_router(exams_router, prefix="/api/v1/exams")
app.include_router(students_router, prefix="/api/v1")

app.include_router(campus_notice_router, prefix="/api/v1")
app.include_router(campus_public_notice_router, prefix="/api/v1")
app.include_router(campus_appointment_router, prefix="/api/v1")
app.include_router(campus_library_book_router, prefix="/api/v1")
app.include_router(campus_library_loan_router, prefix="/api/v1")
app.include_router(campus_transport_vehicle_router, prefix="/api/v1")
app.include_router(campus_transport_route_router, prefix="/api/v1")
app.include_router(campus_transport_stop_router, prefix="/api/v1")
app.include_router(campus_transport_assignment_router, prefix="/api/v1")
app.include_router(campus_inventory_item_router, prefix="/api/v1")
app.include_router(campus_inventory_transaction_router, prefix="/api/v1")
app.include_router(campus_salary_structure_router, prefix="/api/v1")
app.include_router(campus_payroll_run_router, prefix="/api/v1")
app.include_router(campus_payslip_router, prefix="/api/v1")
app.include_router(campus_timetable_router, prefix="/api/v1")
app.include_router(campus_homework_router, prefix="/api/v1")
app.include_router(campus_leave_router, prefix="/api/v1")
app.include_router(campus_fee_structure_router, prefix="/api/v1")
app.include_router(campus_fee_checkout_router, prefix="/api/v1")
app.include_router(campus_fee_invoice_router, prefix="/api/v1")
app.include_router(campus_fee_payment_router, prefix="/api/v1")

app.include_router(stre_admin_router, prefix="/api/v1/stre")
app.include_router(stre_results_router, prefix="/api/v1/stre")
app.include_router(stre_public_router, prefix="/api/v1/stre")
app.include_router(stre_exam_router, prefix="/api/v1/stre")
app.include_router(stre_candidate_router, prefix="/api/v1/stre")

app.include_router(subscriptions_router, prefix="/api/v1")

app.include_router(communication_router, prefix="/api/v1")
app.include_router(scheduled_report_router, prefix="/api/v1")
app.include_router(support_router, prefix="/api/v1")
app.include_router(admin_router, prefix="/api/v1")
app.include_router(core_public_router, prefix="/api/v1")
app.include_router(core_mentors_router, prefix="/api/v1")
app.include_router(core_webteam_router, prefix="/api/v1")
app.include_router(core_feedback_router, prefix="/api/v1")
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(students_parent_router, prefix="/api/v1")
app.include_router(parent_portal_router, prefix="/api/v1")


async def _readiness() -> JSONResponse:
    """Port of backend/config/urls.py's readiness() — checks DB (SELECT 1) and
    cache (Redis set+get round trip) connectivity, same as Django's version.
    /api/health/ and /api/ready/ are the SAME check in Django (health() just
    calls readiness()) — kept identical here too."""
    checks = {"database": False, "cache": False}
    try:
        async with async_session_maker() as db:
            checks["database"] = (await db.execute(select(1))).scalar() == 1
    except Exception:
        pass
    try:
        redis = get_redis()
        await redis.set("__oshitech_readiness__", b"ok", ex=5)
        checks["cache"] = (await redis.get("__oshitech_readiness__")) == b"ok"
    except Exception:
        pass
    ready = all(checks.values())
    return JSONResponse({"status": "ready" if ready else "not_ready", "checks": checks}, status_code=200 if ready else 503)


@app.get("/api/health/")
async def health() -> JSONResponse:
    return await _readiness()


@app.get("/api/ready/")
async def ready() -> JSONResponse:
    return await _readiness()


@app.get("/api/version/")
async def version(settings: Settings = Depends(get_settings)):
    return {"service": "oshitech-api", "release": settings.release_version.strip()[:80] or "local"}


@app.get("/api/app-version/")
async def app_version():
    import os

    def _int_env(name: str, default: int) -> int:
        try:
            return int(os.environ.get(name, str(default)).strip() or default)
        except ValueError:
            return default

    apk_url = os.environ.get("ANDROID_APK_URL", "").strip()
    if apk_url and not apk_url.startswith("https://"):
        apk_url = ""
    return {
        "platform": "android",
        "latest_version_code": _int_env("ANDROID_LATEST_VERSION_CODE", 1),
        "latest_version_name": os.environ.get("ANDROID_LATEST_VERSION_NAME", "1.0.0").strip() or "1.0.0",
        "min_version_code": _int_env("ANDROID_MIN_VERSION_CODE", 1),
        "force_update": os.environ.get("ANDROID_FORCE_UPDATE", "false").strip().lower() in ("1", "true", "yes"),
        "apk_url": apk_url,
        "play_store_url": os.environ.get("ANDROID_PLAY_STORE_URL", "https://play.google.com/store/apps/details?id=in.oshitech.erp").strip(),
        "release_notes": os.environ.get("ANDROID_RELEASE_NOTES", "").strip(),
    }

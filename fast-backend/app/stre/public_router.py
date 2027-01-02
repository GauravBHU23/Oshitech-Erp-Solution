"""Port of backend/apps/stre/views.py's public (candidate-facing, AllowAny)
endpoints: PublicInfoView, RegisterView, StatusView, PayOrderView, PayVerifyView,
PayFailedView, CashfreeWebhookView, PayManualView, AdmitCardView,
AdmitCardDownloadView, RegistrationDownloadView, CandidateFileView, VerifyRollView,
StreOtpSendView, StreOtpVerifyView, StreCaptchaView, StrePublicNoticesView,
StreNoticeFileView, StreSupportCreateView — everything a candidate can reach
without signing in. The STRE admin portal (Phase 3) lives in a separate router."""
import logging
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse, Response as RawResponse
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import phonepe
from app.core.audit import get_client_ip
from app.core.deps import AuthenticatedUser, get_current_user_optional, get_db_session
from app.core.emails import deliver, send_admit_card, send_payment_confirmed, send_test_email
from app.db.base import async_session_maker
from app.core.errors import ApiError
from app.core.pii import encrypt_aadhaar, encrypt_sensitive_id
from app.core.roles import Role
from app.core.security.captcha import CaptchaError, check_captcha_and_turnstile, new_captcha
from app.core.security.email_otp import OTP_RESEND_SECONDS, OTP_VALID_MINUTES, create_otp, verify_otp
from app.core.security.email_token import EmailTokenError, check_email_token
from app.core.security.rate_limit import shared_ip_rate_limit, shared_school_limit
from app.core.security.sessions import get_redis
from app.stre import payments
from app.stre.placeholders import exam_values, fill
from app.stre.files import save_registration_file, validate_registration_photo, validate_registration_signature
from app.stre.models import ExamMode, StreEmailLog, StreExam, StreExamSlot, StreNotice, StreQuestion, StreQuestionOption, StreRegistration, StreSubject, StreSupportTicket
from app.stre.schemas import INTEREST_OPTIONS, StreRegistrationCreate, StreSupportCreate, stre_public_registration_out

router = APIRouter(tags=["stre-public"])
log = logging.getLogger(__name__)

CONTENT_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}
EMAIL_TOKEN_SALT = "stre-email-verified"
EMAIL_TOKEN_MAX_AGE = 60 * 60


def _pydantic_errors_to_dict(exc: PydanticValidationError) -> dict:
    fields: dict[str, list[str]] = {}
    for err in exc.errors():
        loc = err.get("loc", ())
        field = str(loc[-1]) if loc else "non_field_errors"
        fields.setdefault(field, []).append(err.get("msg", "Invalid value."))
    return fields


async def _check_captcha_and_turnstile(db: AsyncSession, request: Request, captcha_id, captcha, turnstile_token) -> None:
    try:
        await check_captcha_and_turnstile(db, captcha_id, captcha, turnstile_token, get_client_ip(request, use_x_forwarded_for=False, num_proxies=None))
    except CaptchaError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"captcha": [str(exc)]}) from None


async def _current_exam(db: AsyncSession) -> StreExam | None:
    """Abhi registration le raha exam (sabse paas wala)."""
    today = date.today()
    return (await db.execute(
        select(StreExam).where(StreExam.registration_open.is_(True), StreExam.last_date >= today).order_by(StreExam.exam_date, StreExam.created_at)
    )).scalars().first()


async def _by_token(db: AsyncSession, token: str) -> StreRegistration:
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.access_token == str(token)))).scalar_one_or_none()
    if reg is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "This link is no longer valid. Contact the STRE exam cell if you think this is a mistake.")
    return reg


async def _exam_and_slot(db: AsyncSession, reg: StreRegistration) -> tuple[StreExam, StreExamSlot | None]:
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    slot = None
    if reg.slot_id:
        slot = (await db.execute(select(StreExamSlot).where(StreExamSlot.id == reg.slot_id))).scalar_one_or_none()
    return exam, slot


def _file_response(relative_path: str) -> FileResponse:
    path = Path(get_settings().media_root) / relative_path
    extension = path.suffix.lstrip(".").lower()
    return FileResponse(path, media_type=CONTENT_TYPES.get(extension, "application/octet-stream"))


# ---------------------------------------------------------------- payment mode helpers


def _safe_form_url() -> str:
    """Sirf HTTPS payment link (jaise payments.cashfree.com) public ko bhejo."""
    url = get_settings().stre_payment_form_url.strip()
    return url if url.startswith("https://") else ""


def payment_mode() -> str:
    """Effective mode: online (sirf site checkout, sab automatic) / link / both."""
    settings = get_settings()
    mode = settings.stre_payment_mode
    if mode not in ("online", "link", "both"):
        mode = "link" if _safe_form_url() else "online"
    if payments.provider() is None:
        return "link"  # gateway keys nahi to sirf link / UPI
    if mode in ("link", "both") and not _safe_form_url() and not settings.stre_upi_id:
        return "online"
    return mode


def online_checkout_enabled() -> bool:
    """Site par 'Pay online' (Cashfree checkout) dikhana hai ya nahi."""
    return payments.provider() is not None and payment_mode() in ("online", "both")


def manual_payment_enabled() -> bool:
    """Payment link / UPI + Payment ID (admin verify) wala raasta."""
    return payment_mode() in ("link", "both")


# ---------------------------------------------------------------- PublicInfoView


@router.get("/public/", dependencies=[Depends(shared_ip_rate_limit(scope="stre_public_info", limit=120, window_seconds=60))])
async def public_info(db: AsyncSession = Depends(get_db_session)):
    await auto_sync_payments(db)
    exam = await _current_exam(db)
    slots = []
    if exam is not None:
        rows = (await db.execute(select(StreExamSlot).where(StreExamSlot.exam_id == exam.id, StreExamSlot.is_active.is_(True)))).scalars().all()
        slots = [{"id": str(s.id), "label": s.label, "reporting_time": s.reporting_time, "slot_time": s.slot_time, "venue": s.venue} for s in rows]
    subjects = (await db.execute(select(StreSubject.name).where(StreSubject.is_active.is_(True)))).scalars().all()
    results_published = bool(await db.scalar(select(StreExam.id).where(StreExam.results_published.is_(True))))
    candidate_login_open = False
    if exam is not None:
        candidate_login_open = bool(await db.scalar(
            select(StreRegistration.id).where(
                StreRegistration.exam_id == exam.id,
                StreRegistration.login_enabled.is_(True),
                StreRegistration.status.in_([StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED]),
            ).limit(1)
        ))
    settings = get_settings()
    return {
        "exam": None if exam is None else {
            "title": exam.title, "code": exam.code, "exam_date": exam.exam_date, "exam_date_note": exam.exam_date_note, "exam_time": exam.exam_time,
            "last_date": exam.last_date, "fee": exam.fee, "venue": exam.venue, "instructions": exam.instructions,
            "online_window_start": exam.online_window_start, "online_window_end": exam.online_window_end,
        },
        "slots": slots,
        "subjects": list(subjects),
        "interest_options": INTEREST_OPTIONS,
        "results_published": results_published,
        "candidate_login_open": candidate_login_open,
        "admit_card_open": bool(exam is not None and exam.admit_card_open),
        "payment": {
            "online": online_checkout_enabled(),
            "provider": payments.provider() if online_checkout_enabled() else None,
            "cashfree_mode": payments.cashfree_mode() if payments.cashfree_enabled() else None,
            "upi_id": settings.stre_upi_id if manual_payment_enabled() else "",
            "form_url": _safe_form_url() if manual_payment_enabled() else "",
            "payee_name": settings.stre_payee_name,
        },
    }


# ---------------------------------------------------------------- RegisterView


REGISTRATION_FIELDS = [
    "first_name", "last_name", "email", "mobile", "father_name", "gender", "caste_category", "state_code",
    "school_name", "class_level", "address", "subject", "subject_interest", "interests", "aim_of_life",
]


@router.post("/register/", status_code=status.HTTP_201_CREATED, dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def register(
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
    captcha_id: str = Form(""),
    captcha: str = Form(""),
    turnstile_token: str = Form(""),
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    mobile: str = Form(...),
    date_of_birth: str = Form(...),
    father_name: str = Form(...),
    gender: str = Form(...),
    caste_category: str = Form(...),
    state_code: str = Form(...),
    school_name: str = Form(...),
    class_level: str = Form(...),
    address: str = Form(...),
    subject: str = Form(...),
    subject_interest: str = Form(""),
    interests: list[str] = Form(...),
    aim_of_life: str = Form(...),
    id_proof_type: str = Form(""),
    id_proof_number: str = Form(""),
    aadhaar_number: str = Form(""),
    slot: uuid.UUID | None = Form(None),
    email_token: str = Form(""),
    exam_mode: str = Form("offline"),
    photo: UploadFile = File(...),
    signature: UploadFile | None = File(None),
):
    await _check_captcha_and_turnstile(db, request, captcha_id, captcha, turnstile_token)
    exam = await _current_exam(db)
    if exam is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Registration is closed right now. Please check back later.")

    try:
        data = StreRegistrationCreate(
            first_name=first_name, last_name=last_name, email=email, mobile=mobile,
            date_of_birth=date_of_birth, father_name=father_name,
            gender=gender, caste_category=caste_category, state_code=state_code, school_name=school_name,
            class_level=class_level, address=address, subject=subject, subject_interest=subject_interest,
            interests=interests, aim_of_life=aim_of_life, id_proof_type=id_proof_type,
            id_proof_number=id_proof_number, aadhaar_number=aadhaar_number, slot=slot,
            exam_mode=exam_mode,
        )
    except PydanticValidationError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, _pydantic_errors_to_dict(exc)) from None

    try:
        check_email_token(data.email, email_token, salt=EMAIL_TOKEN_SALT, max_age_seconds=EMAIL_TOKEN_MAX_AGE)
    except EmailTokenError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": [str(exc)]}) from None

    if await db.scalar(select(StreRegistration.id).where(StreRegistration.exam_id == exam.id, StreRegistration.email == data.email)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["This email is already registered for this exam. Use 'Check status' to see your registration."]})
    if await db.scalar(select(StreRegistration.id).where(StreRegistration.exam_id == exam.id, StreRegistration.mobile == data.mobile)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"mobile": ["This mobile number is already registered for this exam."]})

    chosen_slot = None
    if data.slot is not None:
        chosen_slot = (await db.execute(select(StreExamSlot).where(StreExamSlot.id == data.slot, StreExamSlot.is_active.is_(True)))).scalar_one_or_none()
        if chosen_slot is None or chosen_slot.exam_id != exam.id:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"slot": ["Select a valid slot for this exam."]})
    elif await db.scalar(select(StreExamSlot.id).where(StreExamSlot.exam_id == exam.id, StreExamSlot.is_active.is_(True))):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"slot": ["Please select an exam slot."]})

    photo_bytes = await validate_registration_photo(photo)
    signature_bytes = await validate_registration_signature(signature) if signature is not None else None
    photo_path = save_registration_file(exam.id, "photo", photo_bytes)
    signature_path = save_registration_file(exam.id, "signature", signature_bytes) if signature_bytes is not None else ""

    reg = StreRegistration(
        id=uuid.uuid4(), exam_id=exam.id, slot_id=chosen_slot.id if chosen_slot else None,
        first_name=data.first_name, last_name=data.last_name, email=data.email, mobile=data.mobile,
        date_of_birth=data.date_of_birth, father_name=data.father_name, gender=data.gender, caste_category=data.caste_category,
        state_code=data.state_code, school_name=data.school_name, class_level=data.class_level,
        address=data.address, subject=data.subject, subject_interest=data.subject_interest,
        interests=data.interests, aim_of_life=data.aim_of_life, id_proof_type=data.id_proof_type,
        id_proof_number_encrypted=encrypt_sensitive_id(data.id_proof_number),
        id_proof_number_last4=data.id_proof_number[-4:],
        aadhaar_encrypted=encrypt_aadhaar(data.id_proof_number) if data.id_proof_type == "aadhaar" else "",
        aadhaar_last4=data.id_proof_number[-4:] if data.id_proof_type == "aadhaar" else "",
        photo=photo_path, signature=signature_path, amount=exam.fee,
        exam_mode=data.exam_mode,
    )
    if exam.fee <= 0:
        reg.status = StreRegistration.Status.PAID
        reg.payment_method = "free"
    reg.registration_no = await _next_registration_no(db, exam)
    db.add(reg)
    await db.flush()
    entry = StreEmailLog(registration_id=reg.id, kind=StreEmailLog.Kind.REGISTRATION, to_email=reg.email)
    db.add(entry)
    await db.commit()

    background_tasks.add_task(_deliver_registration, entry.id)
    if reg.is_paid:
        await _after_payment(db, reg, exam, send_receipt=False)
    return stre_public_registration_out(reg, exam, chosen_slot)


async def _deliver_registration(entry_id: uuid.UUID) -> None:
    # The request session may already be closed when the response is sent.
    async with async_session_maker() as db:
        entry = await db.get(StreEmailLog, entry_id)
        if not entry or entry.status != StreEmailLog.Status.QUEUED:
            return
        reg = await db.get(StreRegistration, entry.registration_id)
        if reg is None:
            return
        try:
            exam = await db.get(StreExam, reg.exam_id)
            await deliver(db, reg, exam, entry.kind, log_entry=entry)
        except Exception:
            log.exception("STRE confirmation delivery failed for log %s", entry_id)
            await db.rollback()
            entry = await db.get(StreEmailLog, entry_id)
            if entry and entry.status == StreEmailLog.Status.QUEUED:
                entry.status = StreEmailLog.Status.FAILED
                entry.error = "Registration confirmation could not be sent."
                await db.commit()


async def _next_registration_no(db: AsyncSession, exam: StreExam) -> str:
    """Matches Django's StreRegistration.save()'s locking numbering scheme —
    SELECT ... FOR UPDATE on the exam row serializes concurrent registrations
    for the same exam so two requests cannot reserve the same sequence number."""
    await db.execute(select(StreExam).where(StreExam.id == exam.id).with_for_update())
    last = (await db.execute(
        select(StreRegistration.registration_no).where(StreRegistration.exam_id == exam.id).order_by(StreRegistration.created_at.desc())
    )).scalars().first()
    seq = int(last.rsplit("-", 1)[-1]) + 1 if last else 1
    while await db.scalar(select(StreRegistration.id).where(StreRegistration.registration_no == f"{exam.code}-{seq:06d}")):
        seq += 1
    return f"{exam.code}-{seq:06d}"


# ---------------------------------------------------------------- roll number / admit card / after-payment


async def _assign_roll_no(db: AsyncSession, reg: StreRegistration, exam: StreExam) -> None:
    """Fee paid hote hi roll number (exam saal + 6 digit, jaise 26000007). Ek baar bana to kabhi nahi badalta."""
    if reg.roll_no or not reg.is_paid:
        return
    await db.execute(select(StreExam).where(StreExam.id == exam.id).with_for_update())
    fresh = (await db.execute(select(StreRegistration).where(StreRegistration.id == reg.id).with_for_update())).scalar_one()
    if not fresh.roll_no:
        prefix = f"{exam.exam_date:%y}"
        count = await db.scalar(select(func.count()).select_from(StreRegistration).where(StreRegistration.exam_id == exam.id, StreRegistration.roll_no != ""))
        seq = count + 1
        while await db.scalar(select(StreRegistration.id).where(StreRegistration.roll_no == f"{prefix}{seq:06d}")):
            seq += 1
        fresh.roll_no = f"{prefix}{seq:06d}"
        await db.commit()
    reg.roll_no = fresh.roll_no


async def _after_payment(db: AsyncSession, reg: StreRegistration, exam: StreExam, send_receipt: bool = True) -> None:
    """Fee milte hi roll number aur payment receipt. Admit card admin issue karega."""
    await _assign_roll_no(db, reg, exam)
    if send_receipt and reg.amount > 0:
        await send_payment_confirmed(db, reg, exam)


async def _issue_and_send_admit(db: AsyncSession, reg: StreRegistration, exam: StreExam) -> bool:
    from app.core.emails import send_admit_card

    await _assign_roll_no(db, reg, exam)
    reg.status = StreRegistration.Status.ADMIT_CARD_ISSUED
    reg.admit_card_issued_at = reg.admit_card_issued_at or datetime.now(timezone.utc)
    await db.commit()
    sent = await send_admit_card(db, reg, exam)
    if sent:
        reg.admit_card_sent_at = datetime.now(timezone.utc)
        await db.commit()
    return bool(sent)


async def _record_payment_issue(db: AsyncSession, reg: StreRegistration, payment_status: str, error: str = "") -> None:
    reg.last_payment_status = payment_status
    reg.last_payment_error = str(error)[:300]
    await db.commit()


# ---------------------------------------------------------------- auto payment sync
# Port of views.py's _auto_sync_worker/auto_sync_payments: a small page of stuck
# "payment_pending" Cashfree orders gets re-checked inline (no Celery here, so this
# runs directly on the calling request instead of a worker), plus a safety pass that
# assigns a roll number to any PAID registration that somehow doesn't have one yet.


async def _auto_sync_worker(db: AsyncSession) -> None:
    since = datetime.now(timezone.utc) - timedelta(days=7)
    pending = (await db.execute(
        select(StreRegistration).where(
            StreRegistration.status == StreRegistration.Status.PAYMENT_PENDING,
            StreRegistration.payment_method.in_(payments.GATEWAY_METHODS),
            StreRegistration.gateway_order_id != "",
            StreRegistration.created_at >= since,
        ).order_by(StreRegistration.updated_at.desc()).limit(50)
    )).scalars().all()
    for reg in pending:
        exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
        try:
            await _confirm_cashfree(db, reg, exam, reg.gateway_order_id)
        except ApiError:
            pass
        except Exception:  # noqa: BLE001 — a background-style sync must never break the caller
            log.exception("STRE auto payment sync failed for %s", reg.registration_no)
    # Closed/stuck registrations ko admit-card nahi auto issue kiya jayega — bas roll
    # number safety-net (matches Django's after_payment(reg, send_receipt=False) pass).
    paid = (await db.execute(select(StreRegistration).where(StreRegistration.status == StreRegistration.Status.PAID).limit(50))).scalars().all()
    for reg in paid:
        exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
        try:
            await _after_payment(db, reg, exam, send_receipt=False)
        except Exception:  # noqa: BLE001
            log.exception("Roll-number safety pass for %s failed", reg.registration_no)


async def auto_sync_payments(db: AsyncSession) -> None:
    """Debounced: at most one sync runs per 120s across all callers/processes (Redis
    lock, matches Django's cache.add("stre-auto-sync-enqueue", 1, 120))."""
    if not payments.gateway_enabled():
        return
    redis = get_redis()
    if not await redis.set("stre-auto-sync-enqueue", b"1", nx=True, ex=120):
        return
    try:
        await _auto_sync_worker(db)
    except Exception:  # noqa: BLE001 — never break the caller's request
        await redis.delete("stre-auto-sync-enqueue")
        log.exception("Could not run STRE payment sync")


# ---------------------------------------------------------------- StatusView


@router.post("/status/", dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def status_view(request: Request, body: dict, db: AsyncSession = Depends(get_db_session)):
    token = str(body.get("token", ""))
    if token:
        reg = await _by_token(db, token)
        exam, slot = await _exam_and_slot(db, reg)
        await _try_auto_confirm(db, reg, exam)
        return await _status_data(db, reg, exam)

    await _check_captcha_and_turnstile(db, request, body.get("captcha_id"), body.get("captcha"), body.get("turnstile_token"))
    reg_no = str(body.get("registration_no", "")).strip().upper()
    try:
        dob = date.fromisoformat(str(body.get("date_of_birth", "")).strip())
    except ValueError:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"date_of_birth": ["Enter your date of birth."]})
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.registration_no == reg_no, StreRegistration.date_of_birth == dob))).scalar_one_or_none()
    if reg is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "No registration found with this registration number and date of birth.")
    exam, slot = await _exam_and_slot(db, reg)
    await _try_auto_confirm(db, reg, exam)
    return await _status_data(db, reg, exam)


async def _status_data(db: AsyncSession, reg: StreRegistration, exam: StreExam) -> dict:
    return {
        "status": reg.status, "status_label": reg.status_label(), "access_token": reg.access_token,
        "registration_no": reg.registration_no, "roll_no": reg.roll_no, "full_name": reg.full_name,
        "date_of_birth": reg.date_of_birth.isoformat() if reg.date_of_birth else None,
        "amount": reg.amount, "payment_method": reg.payment_method,
        "payment_reference": reg.payment_reference or reg.gateway_payment_id or reg.razorpay_payment_id,
        "paid_at": reg.paid_at.isoformat() if reg.paid_at else None,
        "payment_attempts": reg.payment_attempts, "last_payment_status": reg.last_payment_status,
        "last_payment_error": reg.last_payment_error, "results_published": exam.results_published,
        "exam_mode": reg.exam_mode,
    }


async def _mode_change_block(db: AsyncSession, reg: StreRegistration, exam: StreExam, target: str | None = None) -> str:
    """Why this candidate cannot switch offline <-> online right now ("" = allowed)."""
    from app.stre.models import StreExamAttendance, StreExamSession

    if reg.status == StreRegistration.Status.CANCELLED:
        return "This registration was cancelled."
    if exam.exam_date and exam.exam_date < date.today():
        return "The exam date has passed."
    if await db.scalar(select(StreExamSession.id).where(StreExamSession.registration_id == reg.id)):
        return "The candidate has already opened the online exam. To change the mode, first reset their exam on the Attendance page (bin button)."
    if await db.scalar(select(StreExamAttendance.id).where(StreExamAttendance.registration_id == reg.id)):
        return "Attendance is already marked. To change the mode, first clear the mark on the Attendance page (bin button)."
    if (target or ("online" if reg.exam_mode != "online" else "offline")) == "online" and not (exam.online_window_start and exam.online_window_end):
        return "The online exam is not offered for this exam yet."
    return ""


# ---------------------------------------------------------------- Cashfree checkout/verify/webhook/razorpay


@router.post("/pay/order/", dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def pay_order(request: Request, body: dict, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.get("token", ""))
    exam, _slot = await _exam_and_slot(db, reg)
    if not online_checkout_enabled():
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Online checkout is turned off. Please pay using the payment link shown on this page.")
    if reg.is_paid or reg.status == StreRegistration.Status.CANCELLED:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "No payment is due for this registration.")

    if payments.phonepe_enabled():
        site = get_settings().site_url.rstrip("/")
        try:
            order_id, redirect_url = await payments.create_phonepe_order(
                reg, exam, return_url=f"{site}/stre/status?order={{order_id}}#token={reg.access_token}")
        except payments.PaymentError as exc:
            await _record_payment_issue(db, reg, "failed", f"Could not start: {exc}")
            raise ApiError(status.HTTP_400_BAD_REQUEST, f"Could not start the payment: {exc}") from None
        reg.gateway_order_id = order_id
        reg.payment_method = "phonepe"
        reg.payment_attempts += 1
        reg.last_payment_status = "started"
        reg.last_payment_error = ""
        reg.status = StreRegistration.Status.PAYMENT_PENDING
        await db.commit()
        return {"provider": "phonepe", "order_id": order_id, "redirect_url": redirect_url}

    if payments.cashfree_enabled():
        site = get_settings().site_url.rstrip("/")
        return_url = f"{site}/stre/status?cf_order={{order_id}}#token={reg.access_token}"
        try:
            order_id, session_id = await payments.create_cashfree_order(reg, exam, return_url=return_url)
        except payments.PaymentError as exc:
            await _record_payment_issue(db, reg, "failed", f"Could not start: {exc}")
            raise ApiError(status.HTTP_400_BAD_REQUEST, f"Could not start the payment: {exc}") from None
        reg.gateway_order_id = order_id
        reg.payment_method = "cashfree"
        reg.payment_attempts += 1
        reg.last_payment_status = "started"
        reg.last_payment_error = ""
        reg.status = StreRegistration.Status.PAYMENT_PENDING
        await db.commit()
        return {"provider": "cashfree", "mode": payments.cashfree_mode(), "order_id": order_id, "payment_session_id": session_id}

    if not payments.razorpay_enabled():
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Online payment is not available. Pay by UPI and submit the transaction ID.")
    try:
        reg.razorpay_order_id = await payments.create_order(reg)
    except payments.PaymentError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, str(exc)) from None
    await db.commit()
    settings = get_settings()
    return {
        "key_id": settings.razorpay_key_id, "order_id": reg.razorpay_order_id, "amount": int(reg.amount * 100),
        "currency": "INR", "name": reg.full_name, "email": reg.email, "mobile": reg.mobile,
        "description": f"{exam.title} — {reg.registration_no}",
    }


async def _confirm_cashfree(db: AsyncSession, reg: StreRegistration, exam: StreExam, order_id: str) -> StreRegistration:
    """Gateway (PhonePe / Cashfree, reg.payment_method se) se order ka asli haal poochho
    (browser par bharosa nahi) aur PAID ho to seat confirm."""
    if reg.is_paid:
        return reg
    method = reg.payment_method if reg.payment_method in payments.GATEWAY_METHODS else ""
    if not method or not order_id or order_id != reg.gateway_order_id or not payments.gateway_enabled(method):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Payment could not be verified for this registration. If money was deducted, contact the exam cell with your registration number.")
    try:
        gateway_status, payment_id, amount = await payments.fetch_gateway_payment(method, order_id)
    except payments.PaymentError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, f"Could not check the payment: {exc}") from None
    if gateway_status != "PAID":
        await _record_payment_issue(db, reg, "pending" if gateway_status == "ACTIVE" else "failed", f"Gateway status: {gateway_status or 'unknown'}")
        if gateway_status == "ACTIVE":
            raise ApiError(status.HTTP_400_BAD_REQUEST, "Payment is not completed yet. If money was deducted, it will be confirmed automatically in a few minutes.")
        raise ApiError(status.HTTP_400_BAD_REQUEST, f"Payment {gateway_status.lower() or 'failed'}. Please try again.")
    if round(amount, 2) < round(float(reg.amount), 2):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Paid amount does not match the fee. Contact the exam cell.")

    fresh = (await db.execute(select(StreRegistration).where(StreRegistration.id == reg.id).with_for_update())).scalar_one()
    if fresh.is_paid:
        return fresh
    fresh.gateway_payment_id = payment_id
    fresh.last_payment_status = "success"
    fresh.last_payment_error = ""
    fresh.status = StreRegistration.Status.ADMIT_CARD_ISSUED if fresh.admit_card_issued_at else StreRegistration.Status.PAID
    fresh.payment_method = method
    fresh.payment_reference = payment_id or order_id
    fresh.paid_at = datetime.now(timezone.utc)
    await db.commit()
    await _after_payment(db, fresh, exam)
    return fresh


async def _try_auto_confirm(db: AsyncSession, reg: StreRegistration, exam: StreExam) -> StreRegistration:
    """Cashfree order bana tha par confirm nahi hua: gateway se poochh ke confirm karo. Errors chupchaap ignore."""
    if reg.is_paid or reg.payment_method not in payments.GATEWAY_METHODS or not reg.gateway_order_id or not payments.gateway_enabled(reg.payment_method):
        return reg
    try:
        return await _confirm_cashfree(db, reg, exam, reg.gateway_order_id)
    except ApiError:
        return reg


@router.post("/pay/verify/", dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def pay_verify(request: Request, body: dict, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, body.get("token", ""))
    exam, slot = await _exam_and_slot(db, reg)
    cf_order = str(body.get("order_id", "") or body.get("cf_order_id", "") or "")
    if cf_order or (reg.payment_method in payments.GATEWAY_METHODS and not body.get("razorpay_order_id")):
        confirmed = await _confirm_cashfree(db, reg, exam, cf_order or reg.gateway_order_id)
        exam, slot = await _exam_and_slot(db, confirmed)
        return stre_public_registration_out(confirmed, exam, slot)

    order_id = str(body.get("razorpay_order_id", ""))
    payment_id = str(body.get("razorpay_payment_id", ""))
    if not reg.razorpay_order_id or order_id != reg.razorpay_order_id or not payments.razorpay_enabled():
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Payment could not be verified. If money was deducted, contact the exam cell with your registration number.")
    if not payments.verify_signature(order_id, payment_id, body.get("razorpay_signature", "")):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Payment signature is invalid. If money was deducted, contact the exam cell.")

    fresh = (await db.execute(select(StreRegistration).where(StreRegistration.id == reg.id).with_for_update())).scalar_one()
    if not fresh.is_paid:
        fresh.razorpay_payment_id = payment_id
        fresh.status = StreRegistration.Status.ADMIT_CARD_ISSUED if fresh.admit_card_issued_at else StreRegistration.Status.PAID
        fresh.payment_method = "razorpay"
        fresh.payment_reference = payment_id
        fresh.paid_at = datetime.now(timezone.utc)
        await db.commit()
        await _after_payment(db, fresh, exam)
    return stre_public_registration_out(fresh, exam, slot)


@router.post("/pay/failed/", dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def pay_failed(body: dict, db: AsyncSession = Depends(get_db_session)):
    """Browser me payment window band / fail hui: record rakho (admin 'Payment failed' me dekhe)."""
    reg = await _by_token(db, body.get("token", ""))
    exam, slot = await _exam_and_slot(db, reg)
    if not reg.is_paid:
        reason = str(body.get("reason", "") or "Payment not completed")[:300]
        payment_status = "cancelled" if "close" in reason.lower() or "cancel" in reason.lower() else "failed"
        await _record_payment_issue(db, reg, payment_status, reason)
    return stre_public_registration_out(reg, exam, slot)


@router.post("/pay/manual/", dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def pay_manual(body: dict, db: AsyncSession = Depends(get_db_session)):
    """UPI se pay karke UTR / transaction ID submit karo; admin verify karega."""
    reg = await _by_token(db, body.get("token", ""))
    exam, slot = await _exam_and_slot(db, reg)
    if not manual_payment_enabled():
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Please pay online on this page. Online payments are confirmed automatically.")
    if reg.is_paid or reg.status == StreRegistration.Status.CANCELLED:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "No payment is due for this registration.")
    reference = re.sub(r"\s", "", str(body.get("reference", ""))).upper()
    if not re.fullmatch(r"[A-Z0-9]{6,30}", reference):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"reference": ["Enter the UPI transaction ID / UTR (6–30 letters or numbers)."]})
    if await db.scalar(select(StreRegistration.id).where(StreRegistration.payment_reference == reference, StreRegistration.id != reg.id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"reference": ["This transaction ID has already been used for another registration."]})
    reg.payment_reference = reference
    reg.payment_method = "manual"
    reg.status = StreRegistration.Status.PAYMENT_SUBMITTED
    await db.commit()
    return stre_public_registration_out(reg, exam, slot)


@router.post("/pay/cashfree-webhook/", dependencies=[Depends(shared_ip_rate_limit(scope="stre_webhook", limit=600, window_seconds=3600))])
async def cashfree_webhook(request: Request, db: AsyncSession = Depends(get_db_session)):
    """Cashfree server-to-server khabar: browser band ho jaye tab bhi payment confirm ho."""
    raw = await request.body()
    if not payments.cashfree_enabled() or not payments.verify_cashfree_webhook(
        raw, request.headers.get("x-webhook-timestamp", ""), request.headers.get("x-webhook-signature", "")
    ):
        return JSONResponse(status_code=400, content={"detail": "Invalid signature."})
    try:
        import json

        payload = json.loads(raw)
        order_id = str(((payload.get("data") or {}).get("order") or {}).get("order_id", ""))
    except (ValueError, AttributeError):
        order_id = ""
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.gateway_order_id == order_id))).scalar_one_or_none() if order_id else None
    if reg and not reg.is_paid:
        exam, _slot = await _exam_and_slot(db, reg)
        try:
            await _confirm_cashfree(db, reg, exam, order_id)
        except ApiError:
            pass  # abhi PAID nahi; agla webhook / candidate verify karega
    return {"ok": True}


@router.post("/pay/phonepe-webhook/", dependencies=[Depends(shared_ip_rate_limit(scope="stre_webhook", limit=600, window_seconds=3600))])
async def phonepe_webhook(request: Request, db: AsyncSession = Depends(get_db_session)):
    """PhonePe server-to-server khabar. Authorization = SHA256(username:password); payload par
    bharosa nahi, order status API se confirm."""
    if not payments.phonepe_enabled() or not phonepe.verify_webhook(request.headers.get("authorization", "")):
        return JSONResponse(status_code=400, content={"detail": "Invalid signature."})
    try:
        body = await request.json()
        event_payload = (body.get("payload") or {}) if isinstance(body, dict) else {}
        order_id = str(event_payload.get("merchantOrderId", "") or "")[:60]
    except (ValueError, AttributeError):
        body, event_payload, order_id = {}, {}, ""
    if not order_id.startswith("STRE_"):
        # Oshitech ke PhonePe account ka ek hi webhook: ERP subscription (Autopay) ki khabar wahan bhejo.
        from app.subscriptions.router import handle_phonepe_event

        await handle_phonepe_event(db, str((body or {}).get("event", "") if isinstance(body, dict) else ""), event_payload)
        return {"ok": True}
    reg = (await db.execute(select(StreRegistration).where(
        StreRegistration.gateway_order_id == order_id, StreRegistration.payment_method == "phonepe",
    ))).scalar_one_or_none() if order_id else None
    if reg and not reg.is_paid:
        exam, _slot = await _exam_and_slot(db, reg)
        try:
            await _confirm_cashfree(db, reg, exam, order_id)
        except ApiError:
            pass  # abhi COMPLETED nahi; auto-sync / candidate verify karega
    return {"ok": True}


# ---------------------------------------------------------------- admit card / registration PDF / files / verify


@router.post("/admit-card/")
async def admit_card(request: Request, body: dict, db: AsyncSession = Depends(get_db_session)):
    token = str(body.get("token", ""))
    reg = await _by_token(db, token)
    if not reg.roll_no or reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The admit card has not been issued yet.")
    await _check_captcha_and_turnstile(db, request, body.get("captcha_id"), body.get("captcha"), body.get("turnstile_token"))
    exam, slot = await _exam_and_slot(db, reg)
    return {
        "registration_no": reg.registration_no, "roll_no": reg.roll_no, "full_name": reg.full_name,
        "father_name": reg.father_name, "email": reg.email, "mobile": reg.mobile, "subject": reg.subject,
        "school_name": reg.school_name, "address": reg.address, "class_level": reg.class_level,
        "aadhaar_last4": reg.aadhaar_last4, "issued_at": reg.admit_card_issued_at,
        "exam": {
            "title": exam.title, "code": exam.code, "exam_date": exam.exam_date, "exam_date_note": exam.exam_date_note,
            "exam_time": (slot.slot_time if slot else "") or exam.exam_time,
            "reporting_time": (slot.reporting_time if slot else None) or exam.reporting_time,
            "venue": (slot.venue if slot else "") or exam.venue, "instructions": exam.instructions,
        },
        "slot_label": slot.label if slot else "",
    }


@router.post("/admit-card/download/")
async def admit_card_download(body: dict, db: AsyncSession = Depends(get_db_session)):
    from app.stre.pdf import create_admit_card_pdf

    token = str(body.get("token", ""))
    reg = await _by_token(db, token)
    if not reg.roll_no or reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The admit card has not been issued yet.")
    exam, slot = await _exam_and_slot(db, reg)
    pdf_bytes = create_admit_card_pdf(reg, exam, slot, get_settings().site_url)
    return RawResponse(
        content=pdf_bytes, media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="STRE-Admit-Card-{reg.roll_no}.pdf"',
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/question-paper/download/")
async def question_paper_download(body: dict, db: AsyncSession = Depends(get_db_session)):
    """Study-copy PDF of the exam's question bank for offline candidates — same
    questions (text + options, never is_correct) the online exam serves."""
    from app.stre.pdf import create_question_paper_pdf

    token = str(body.get("token", ""))
    reg = await _by_token(db, token)
    if reg.exam_mode != ExamMode.OFFLINE:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The question paper download is only for offline candidates.")
    if reg.status not in (StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Your payment has not been confirmed yet. Please complete payment first.")
    exam, _slot = await _exam_and_slot(db, reg)
    from app.stre.exam_engine import class_band_for_level
    band = class_band_for_level(reg.class_level)
    questions = (
        await db.execute(
            select(StreQuestion)
            .where(StreQuestion.exam_id == exam.id, StreQuestion.is_active == True)  # noqa: E712
            .where(or_(StreQuestion.subject == "", StreQuestion.subject.ilike((reg.subject or "").strip())))
            .where(or_(StreQuestion.class_band == "all", StreQuestion.class_band == band))
            .order_by(StreQuestion.order, StreQuestion.created_at)
        )
    ).scalars().all()
    if not questions:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The question paper has not been published yet.")
    questions_with_options = []
    for question in questions:
        options = (
            await db.execute(
                select(StreQuestionOption)
                .where(StreQuestionOption.question_id == question.id)
                .order_by(StreQuestionOption.order)
            )
        ).scalars().all()
        questions_with_options.append((question, options))
    pdf_bytes = create_question_paper_pdf(exam, questions_with_options)
    return RawResponse(
        content=pdf_bytes, media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="STRE-Question-Paper-{exam.code}.pdf"',
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/registration/download/")
async def registration_download(body: dict, db: AsyncSession = Depends(get_db_session)):
    from app.stre.pdf import create_registration_pdf

    token = str(body.get("token", ""))
    reg = await _by_token(db, token)
    if reg.status == StreRegistration.Status.CANCELLED:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This registration was cancelled.")
    # Before payment this is a registration slip (fee pending, no roll number); after, the confirmation.
    exam, slot = await _exam_and_slot(db, reg)
    pdf_bytes = create_registration_pdf(reg, exam, get_settings().site_url, slot)
    kind = "Registration" if reg.status in (StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED) else "Registration-Slip"
    return RawResponse(
        content=pdf_bytes, media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="STRE-{kind}-{reg.registration_no}.pdf"',
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/receipt/download/")
async def receipt_download(body: dict, db: AsyncSession = Depends(get_db_session)):
    from app.stre.pdf import create_payment_receipt_pdf

    token = str(body.get("token", ""))
    reg = await _by_token(db, token)
    if reg.status == StreRegistration.Status.CANCELLED:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This registration was cancelled.")
    if reg.status not in (StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Payment has not been confirmed yet. Receipt is available after payment.")
    exam, _slot = await _exam_and_slot(db, reg)
    pdf_bytes = create_payment_receipt_pdf(reg, exam, get_settings().site_url)
    return RawResponse(
        content=pdf_bytes, media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="STRE-Fee-Receipt-{reg.registration_no}.pdf"',
            "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/files/{token}/{kind}/")
async def candidate_file(token: str, kind: str, db: AsyncSession = Depends(get_db_session)):
    reg = await _by_token(db, token)
    relative_path = reg.photo if kind == "photo" else reg.signature if kind == "signature" else None
    if not relative_path:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return _file_response(relative_path)


@router.get("/verify/{roll_no}/")
async def verify_roll(roll_no: str, db: AsyncSession = Depends(get_db_session)):
    """Admit card QR verify: sirf naam aur exam."""
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.roll_no == roll_no.upper(), StreRegistration.status == StreRegistration.Status.ADMIT_CARD_ISSUED))).scalar_one_or_none()
    if reg is None:
        return JSONResponse(status_code=404, content={"valid": False})
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    return {"valid": True, "full_name": reg.full_name, "roll_no": reg.roll_no, "exam": exam.title, "exam_date": exam.exam_date}


# ---------------------------------------------------------------- OTP + captcha


@router.post("/otp/send/", dependencies=[Depends(shared_school_limit("stre_otp_send", "email", 5, 60, 3600))])
async def otp_send(body: dict, db: AsyncSession = Depends(get_db_session)):
    email = str(body.get("email", "")).strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["Enter a valid email address, e.g. name@example.com."]})
    exam = await _current_exam(db)
    if exam and await db.scalar(select(StreRegistration.id).where(StreRegistration.exam_id == exam.id, StreRegistration.email == email)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["This email is already registered for this exam. Use 'Check status' to see your registration."]})
    code = await create_otp(db, email)
    from app.core.emails import send_otp

    if not await send_otp(email, code):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["Could not send the OTP email. Please check the address and try again."]})
    return {"detail": f"OTP sent to {email}. It is valid for {OTP_VALID_MINUTES} minutes.", "resend_after": OTP_RESEND_SECONDS}


@router.post("/otp/verify/", dependencies=[Depends(shared_school_limit("stre_otp_verify", "email", 10, 120, 600))])
async def otp_verify(body: dict, db: AsyncSession = Depends(get_db_session)):
    email = str(body.get("email", "")).strip().lower()
    code = "".join(ch for ch in str(body.get("code", "")) if ch.isdigit())
    if len(code) != 6:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"code": ["Enter the 6-digit OTP from your email."]})
    token = await verify_otp(db, email, code, token_salt=EMAIL_TOKEN_SALT)
    return {"email_token": token, "detail": "Email verified."}


@router.get("/captcha/", dependencies=[Depends(shared_ip_rate_limit(scope="stre_captcha", limit=60, window_seconds=60))])
async def captcha_view(db: AsyncSession = Depends(get_db_session)):
    captcha, svg = await new_captcha(db)
    return {"id": str(captcha.id), "svg": svg}


# ---------------------------------------------------------------- notices


async def _notice_exam(db: AsyncSession) -> StreExam | None:
    """The exam whose dates fill {exam_date} etc. in notices: the one taking registrations,
    else the next/latest one."""
    return await _current_exam(db) or (await db.execute(select(StreExam).order_by(StreExam.exam_date.desc()))).scalars().first()


async def _active_stre_notices(db: AsyncSession):
    today = date.today()
    stmt = (
        select(StreNotice).where(StreNotice.is_active.is_(True), StreNotice.publish_on <= today)
        .where(or_(StreNotice.expires_on.is_(None), StreNotice.expires_on >= today))
        .order_by(StreNotice.is_pinned.desc(), StreNotice.publish_on.desc(), StreNotice.created_at.desc())
    )
    return (await db.execute(stmt)).scalars().all()


@router.get("/notices/", dependencies=[Depends(shared_ip_rate_limit(scope="stre_public_notices", limit=60, window_seconds=60))])
async def public_notices(db: AsyncSession = Depends(get_db_session)):
    notices = (await _active_stre_notices(db))[:20]
    values = exam_values(await _notice_exam(db))
    return [
        {
            "id": str(n.id), "title": fill(n.title, values), "body": fill(n.body, values), "is_pinned": n.is_pinned, "is_active": n.is_active,
            "publish_on": n.publish_on, "expires_on": n.expires_on, "created_at": n.created_at,
            "attachment_url": f"/api/v1/stre/notice-files/{n.id}/" if n.attachment else None,
            "attachment_name": n.attachment.rsplit("/", 1)[-1] if n.attachment else None,
        }
        for n in notices
    ]


@router.get("/notice-files/{notice_id}/", dependencies=[Depends(shared_ip_rate_limit(scope="public_media", limit=240, window_seconds=60))])
async def notice_file(
    notice_id: uuid.UUID, download: str = "",
    current: AuthenticatedUser | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db_session),
):
    """STRE notice ki PDF: active notice ho to koi bhi dekhe; STRE admin hamesha."""
    notice = (await db.execute(select(StreNotice).where(StreNotice.id == notice_id))).scalar_one_or_none()
    if notice is None or not notice.attachment:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    is_admin = current is not None and current.user.role in (Role.STRE_ADMIN.value, Role.SUPER_ADMIN.value)
    if not is_admin:
        active_ids = {n.id for n in await _active_stre_notices(db)}
        if notice.id not in active_ids:
            raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    path = Path(get_settings().media_root) / notice.attachment
    if not path.is_file():
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    name = notice.attachment.rsplit("/", 1)[-1]
    return FileResponse(
        path, media_type="application/pdf", filename=name if download == "1" else None,
        headers={"Cache-Control": "private, max-age=300"},
    )


# ---------------------------------------------------------------- support


@router.post("/support/", dependencies=[Depends(shared_ip_rate_limit(scope="stre", limit=150, window_seconds=3600))])
async def support_create(request: Request, body: dict, db: AsyncSession = Depends(get_db_session)):
    await _check_captcha_and_turnstile(db, request, body.get("captcha_id"), body.get("captcha"), body.get("turnstile_token"))
    try:
        data = StreSupportCreate(**{k: v for k, v in body.items() if k in StreSupportCreate.model_fields})
    except PydanticValidationError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, _pydantic_errors_to_dict(exc)) from None

    reg = None
    if data.registration_no:
        reg = (await db.execute(select(StreRegistration).where(StreRegistration.registration_no == data.registration_no, StreRegistration.mobile == data.mobile))).scalar_one_or_none()
    ticket = StreSupportTicket(
        id=uuid.uuid4(), registration_id=reg.id if reg else None, registration_no=data.registration_no,
        name=data.name, email=data.email, mobile=data.mobile, category=data.category, subject=data.subject, message=data.message,
    )
    ticket.ticket_no = await _next_ticket_no(db)
    db.add(ticket)
    await db.commit()

    from app.core.emails import send_support_ack

    await send_support_ack(ticket)
    return JSONResponse(
        status_code=201,
        content={"ticket_no": ticket.ticket_no, "detail": f"Request {ticket.ticket_no} received. We will reply on {ticket.email}."},
    )


async def _next_ticket_no(db: AsyncSession) -> str:
    from app.stre.models import StreSupportTicketCounter

    counter = (await db.execute(select(StreSupportTicketCounter).where(StreSupportTicketCounter.name == "tickets").with_for_update())).scalar_one_or_none()
    if counter is None:
        counter = StreSupportTicketCounter(name="tickets", next_value=1)
        db.add(counter)
        await db.flush()
    ticket_no = f"STRE-T{counter.next_value:05d}"
    counter.next_value += 1
    await db.commit()
    return ticket_no

"""Port of backend/apps/stre/views.py's admin (IsStreAdmin-gated) surface:
StreExamViewSet, StreSubjectViewSet, StreExamSlotViewSet, StreRegistrationAdminViewSet,
StreDashboardView, StreEmailStatusView, StreBulkEmailView, StreEmailLogViewSet,
StreSupportAdminViewSet, StreNoticeAdminViewSet. STRE models have no school_id, so
app/core/crud_base.py's tenant_router() factory does not apply here — this is a fully
custom router, matching the pattern already used by app/campus/fee_checkout_router.py.

Celery's sync_stre_payments/process_stre_email_logs become synchronous calls here
(no Celery in this backend); the public_router already runs public-facing Cashfree
auto-confirm the same way, so bulk actions here just do the work inline."""
import logging
import uuid
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Body, Depends, File, Form, Query, Request, Response, UploadFile, status
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_action
from app.core.crud_base import check_roles
from app.core.csv_export import csv_download
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.emails import deliver, send_admit_card, send_test_email
from app.core.errors import ApiError
from app.core.pagination import Page, PageParams, paginate
from app.core.pii import decrypt_aadhaar, decrypt_sensitive_id, encrypt_aadhaar, encrypt_sensitive_id
from app.core.roles import Role
from app.stre import payments
from app.stre.placeholders import window_label
from app.stre.exam_engine import _question_payload, answer_sheet, class_band_for_level, exam_readiness
from app.stre.files import (
    delete_notice_attachment,
    delete_registration_file,
    save_notice_attachment,
    save_registration_file,
    validate_notice_attachment,
    validate_registration_photo,
    validate_registration_signature,
)
from app.stre.models import (
    StreEmailLog,
    StreExam,
    StreExamSlot,
    StreExamSession,
    StreExamAttendance,
    StreExamAnswer,
    StreFeedback,
    StreProctorSnapshot,
    StreNotice,
    StreQuestion,
    StreQuestionOption,
    StreRegistration,
    StreResult,
    StreSubject,
    StreSupportTicket,
    class_level_label,
)
from app.stre.public_router import _after_payment, _assign_roll_no, _confirm_cashfree, _file_response, auto_sync_payments
from app.stre.schemas import (
    StreAdminRegistrationOut,
    StreSnapshotOut,
    StreAdminRegistrationUpdate,
    StreEmailLogOut,
    StreExamCreate,
    StreExamOut,
    StreExamSlotCreate,
    StreExamSlotOut,
    StreExamSlotUpdate,
    StreExamUpdate,
    StreNoticeCreate,
    StreNoticeOut,
    StreNoticeUpdate,
    StreQuestionCreate,
    StreQuestionOptionOut,
    StreQuestionOut,
    StreQuestionUpdate,
    StreSubjectCreate,
    StreSubjectOut,
    StreSubjectUpdate,
    StreSupportTicketOut,
    StreSupportTicketUpdate,
    stre_admin_registration_out,
)

log = logging.getLogger(__name__)

router = APIRouter(prefix="/admin", tags=["stre-admin"])

ADMIN_ROLES = [Role.STRE_ADMIN, Role.SUPER_ADMIN]


def _require_admin(current: AuthenticatedUser) -> None:
    """Matches IsStreAdmin: only stre_admin / super_admin, no school-based check_roles fallback."""
    if current.user.role not in {r.value for r in ADMIN_ROLES}:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Only the exam portal administrator can do this.")


# ---------------------------------------------------------------- exam / subject / slot CRUD


def _exam_out(exam: StreExam, registration_count: int = 0) -> StreExamOut:
    out = StreExamOut.model_validate(exam)
    out.registration_count = registration_count
    out.is_accepting = _is_accepting(exam)
    out.label = f"{exam.title} ({exam.code})"
    return out


def _is_accepting(exam: StreExam) -> bool:
    return exam.registration_open and exam.last_date >= date.today()


@router.get("/exams/", response_model=Page[StreExamOut])
async def list_exams(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = select(StreExam).order_by(StreExam.exam_date.desc())
    page = await paginate(db, stmt, params, request)
    counts = dict((await db.execute(
        select(StreRegistration.exam_id, func.count()).group_by(StreRegistration.exam_id)
    )).all())
    page["results"] = [_exam_out(exam, counts.get(exam.id, 0)) for exam in page["results"]]
    return page


@router.get("/exams/{exam_id}/", response_model=StreExamOut)
async def retrieve_exam(exam_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    exam = await _get_exam_or_404(db, exam_id)
    count = await db.scalar(select(func.count()).select_from(StreRegistration).where(StreRegistration.exam_id == exam.id))
    return _exam_out(exam, count or 0)


async def _get_exam_or_404(db: AsyncSession, exam_id: uuid.UUID) -> StreExam:
    exam = (await db.execute(select(StreExam).where(StreExam.id == exam_id))).scalar_one_or_none()
    if exam is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return exam


@router.post("/exams/", response_model=StreExamOut, status_code=status.HTTP_201_CREATED)
async def create_exam(
    request: Request, body: StreExamCreate,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    if body.exam_date < date.today():
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"exam_date": ["The exam date cannot be in the past."]})
    if body.registration_open and body.last_date < date.today():
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"last_date": [f"The last date has already passed (today is {date.today():%d %b %Y}). Choose today or a future date, otherwise registration stays closed."]})
    if await db.scalar(select(StreExam.id).where(StreExam.code == body.code)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"code": ["An exam with this code already exists."]})
    exam = StreExam(id=uuid.uuid4(), **body.model_dump())
    exam.exam_time = window_label(exam.online_window_start, exam.online_window_end) or exam.exam_time
    db.add(exam)
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="StreExam", object_id=exam.id)
    await db.refresh(exam)
    return _exam_out(exam)


@router.patch("/exams/{exam_id}/", response_model=StreExamOut)
async def update_exam(
    request: Request, exam_id: uuid.UUID, body: StreExamUpdate,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    exam = await _get_exam_or_404(db, exam_id)
    data = body.model_dump(exclude_unset=True)
    last_date = data.get("last_date", exam.last_date)
    exam_date_val = data.get("exam_date", exam.exam_date)
    is_open = data.get("registration_open", exam.registration_open)
    if is_open and "last_date" in data and last_date and last_date < date.today():
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"last_date": [f"The last date has already passed (today is {date.today():%d %b %Y}). Choose today or a future date, otherwise registration stays closed."]})
    if last_date and exam_date_val and last_date > exam_date_val:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"last_date": ["The last date to register must be on or before the exam date."]})
    if "code" in data and data["code"] != exam.code and await db.scalar(select(StreExam.id).where(StreExam.code == data["code"])):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"code": ["An exam with this code already exists."]})
    section_limits = data.get("section_time_limits", exam.section_time_limits or {}) or {}
    duration = data.get("online_duration_minutes", exam.online_duration_minutes)
    if sum(section_limits.values()) > duration:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"section_time_limits": ["The sum of section times cannot exceed the online exam duration."]})
    if data.get("section_time_limits", {}) is None:
        data["section_time_limits"] = {}
    for field, value in data.items():
        setattr(exam, field, value)
    exam.exam_time = window_label(exam.online_window_start, exam.online_window_end) or exam.exam_time
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="StreExam", object_id=exam.id)
    await db.refresh(exam)
    count = await db.scalar(select(func.count()).select_from(StreRegistration).where(StreRegistration.exam_id == exam.id))
    return _exam_out(exam, count or 0)


@router.delete("/exams/{exam_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exam(request: Request, exam_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    exam = await _get_exam_or_404(db, exam_id)
    if await db.scalar(select(StreRegistration.id).where(StreRegistration.exam_id == exam.id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": "This exam has registrations and cannot be deleted. Use \"Clear all exam data\" first."})
    await db.delete(exam)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="StreExam", object_id=exam_id)


@router.post("/exams/{exam_id}/clear-data/")
async def clear_exam_data(request: Request, exam_id: uuid.UUID, body: dict | None = None, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    exam = await _get_exam_or_404(db, exam_id)
    if str((body or {}).get("confirm", "")).strip().upper() != exam.code.upper():
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": f"Type the exam code {exam.code} to confirm."})
    reg_ids = select(StreRegistration.id).where(StreRegistration.exam_id == exam.id)
    session_ids = select(StreExamSession.id).where(StreExamSession.registration_id.in_(reg_ids))
    regs = (await db.execute(select(StreRegistration).where(StreRegistration.exam_id == exam.id))).scalars().all()
    files = [f for reg in regs for f in (reg.photo, reg.signature) if f]
    files.extend(img for img in (await db.execute(select(StreProctorSnapshot.image).where(StreProctorSnapshot.session_id.in_(session_ids)))).scalars() if img)
    await db.execute(delete(StreExamAnswer).where(StreExamAnswer.session_id.in_(session_ids)))
    await db.execute(delete(StreProctorSnapshot).where(StreProctorSnapshot.session_id.in_(session_ids)))
    await db.execute(delete(StreExamSession).where(StreExamSession.registration_id.in_(reg_ids)))
    for model in (StreExamAttendance, StreResult, StreFeedback, StreEmailLog):
        await db.execute(delete(model).where(model.registration_id.in_(reg_ids)))
    tickets = (await db.execute(delete(StreSupportTicket).where(StreSupportTicket.registration_id.in_(reg_ids)))).rowcount or 0
    await db.execute(delete(StreResult).where(StreResult.exam_id == exam.id))
    await db.execute(delete(StreRegistration).where(StreRegistration.exam_id == exam.id))
    await db.flush()
    counts = {"registrations": len(regs), "support_tickets": tickets}
    await log_action(db, request, "stre_exam_data_cleared", user_id=current.user.id, model_name="StreExam", object_id=exam.id, changes=counts)
    for f in files:
        delete_registration_file(f)
    return {"detail": f"Cleared {len(regs)} registrations and {tickets} support tickets for {exam.code}.", **counts}


@router.get("/subjects/", response_model=Page[StreSubjectOut])
async def list_subjects(
    request: Request, params: PageParams = Depends(), search: str = "",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = select(StreSubject).order_by(StreSubject.name)
    if search:
        stmt = stmt.where(StreSubject.name.ilike(f"%{search}%"))
    return await paginate(db, stmt, params, request)


@router.post("/subjects/", response_model=StreSubjectOut, status_code=status.HTTP_201_CREATED)
async def create_subject(request: Request, body: StreSubjectCreate, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    if await db.scalar(select(StreSubject.id).where(func.lower(StreSubject.name) == body.name.lower())):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"name": ["This subject already exists."]})
    subject = StreSubject(id=uuid.uuid4(), **body.model_dump())
    db.add(subject)
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="StreSubject", object_id=subject.id)
    await db.refresh(subject)
    return subject


@router.patch("/subjects/{subject_id}/", response_model=StreSubjectOut)
async def update_subject(request: Request, subject_id: uuid.UUID, body: StreSubjectUpdate, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    subject = (await db.execute(select(StreSubject).where(StreSubject.id == subject_id))).scalar_one_or_none()
    if subject is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    data = body.model_dump(exclude_unset=True)
    if "name" in data and data["name"].lower() != subject.name.lower() and await db.scalar(select(StreSubject.id).where(func.lower(StreSubject.name) == data["name"].lower(), StreSubject.id != subject.id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"name": ["This subject already exists."]})
    for field, value in data.items():
        setattr(subject, field, value)
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="StreSubject", object_id=subject.id)
    await db.refresh(subject)
    return subject


@router.delete("/subjects/{subject_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subject(request: Request, subject_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    subject = (await db.execute(select(StreSubject).where(StreSubject.id == subject_id))).scalar_one_or_none()
    if subject is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    await db.delete(subject)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="StreSubject", object_id=subject_id)


@router.get("/exam-slots/", response_model=Page[StreExamSlotOut])
async def list_exam_slots(
    request: Request, params: PageParams = Depends(), exam: uuid.UUID | None = None,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = select(StreExamSlot).order_by(StreExamSlot.label)
    if exam:
        stmt = stmt.where(StreExamSlot.exam_id == exam)
    return await paginate(db, stmt, params, request)


@router.post("/exam-slots/", response_model=StreExamSlotOut, status_code=status.HTTP_201_CREATED)
async def create_exam_slot(request: Request, body: StreExamSlotCreate, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    if not await db.scalar(select(StreExam.id).where(StreExam.id == body.exam_id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"exam": ["A valid exam is required."]})
    slot = StreExamSlot(id=uuid.uuid4(), **body.model_dump())
    db.add(slot)
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="StreExamSlot", object_id=slot.id)
    await db.refresh(slot)
    return slot


@router.patch("/exam-slots/{slot_id}/", response_model=StreExamSlotOut)
async def update_exam_slot(request: Request, slot_id: uuid.UUID, body: StreExamSlotUpdate, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    slot = (await db.execute(select(StreExamSlot).where(StreExamSlot.id == slot_id))).scalar_one_or_none()
    if slot is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    data = body.model_dump(exclude_unset=True)
    if "exam_id" in data and not await db.scalar(select(StreExam.id).where(StreExam.id == data["exam_id"])):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"exam": ["A valid exam is required."]})
    for field, value in data.items():
        setattr(slot, field, value)
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="StreExamSlot", object_id=slot.id)
    await db.refresh(slot)
    return slot


@router.delete("/exam-slots/{slot_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exam_slot(request: Request, slot_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    slot = (await db.execute(select(StreExamSlot).where(StreExamSlot.id == slot_id))).scalar_one_or_none()
    if slot is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    await db.delete(slot)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="StreExamSlot", object_id=slot_id)


# ---------------------------------------------------------------- question bank (online exam)


async def _question_out(db: AsyncSession, question: StreQuestion) -> StreQuestionOut:
    options = (await db.execute(select(StreQuestionOption).where(StreQuestionOption.question_id == question.id).order_by(StreQuestionOption.order))).scalars().all()
    return StreQuestionOut(
        id=question.id, exam_id=question.exam_id, subject=question.subject, class_band=question.class_band, section=question.section, text=question.text, marks=question.marks, order=question.order,
        is_active=question.is_active, created_at=question.created_at,
        options=[StreQuestionOptionOut.model_validate(opt) for opt in options],
    )


@router.get("/questions/", response_model=Page[StreQuestionOut])
async def list_questions(
    request: Request, params: PageParams = Depends(), exam: uuid.UUID | None = None, is_active: bool | None = None,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = select(StreQuestion).order_by(StreQuestion.order, StreQuestion.created_at)
    if exam:
        stmt = stmt.where(StreQuestion.exam_id == exam)
    if is_active is not None:
        stmt = stmt.where(StreQuestion.is_active == is_active)
    page = await paginate(db, stmt, params, request)
    page["results"] = [await _question_out(db, q) for q in page["results"]]
    return page


@router.post("/questions/", response_model=StreQuestionOut, status_code=status.HTTP_201_CREATED)
async def create_question(request: Request, body: StreQuestionCreate, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    if not await db.scalar(select(StreExam.id).where(StreExam.id == body.exam_id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"exam_id": ["A valid exam is required."]})
    question = StreQuestion(id=uuid.uuid4(), exam_id=body.exam_id, subject=body.subject.strip(), class_band=body.class_band, section=body.section.strip() or "General", text=body.text, marks=body.marks, order=body.order, is_active=body.is_active)
    db.add(question)
    await db.flush()
    for i, opt in enumerate(body.options):
        db.add(StreQuestionOption(id=uuid.uuid4(), question_id=question.id, text=opt.text, is_correct=opt.is_correct, order=opt.order or i))
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="StreQuestion", object_id=question.id)
    return await _question_out(db, question)


@router.patch("/questions/{question_id}/", response_model=StreQuestionOut)
async def update_question(request: Request, question_id: uuid.UUID, body: StreQuestionUpdate, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    question = (await db.execute(select(StreQuestion).where(StreQuestion.id == question_id))).scalar_one_or_none()
    if question is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    data = body.model_dump(exclude_unset=True, exclude={"options"})
    for field, value in data.items():
        setattr(question, field, value)
    if body.options is not None:
        await db.execute(delete(StreQuestionOption).where(StreQuestionOption.question_id == question.id))
        await db.flush()
        for i, opt in enumerate(body.options):
            db.add(StreQuestionOption(id=uuid.uuid4(), question_id=question.id, text=opt.text, is_correct=opt.is_correct, order=opt.order or i))
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="StreQuestion", object_id=question.id)
    return await _question_out(db, question)


@router.delete("/questions/{question_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(request: Request, question_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    question = (await db.execute(select(StreQuestion).where(StreQuestion.id == question_id))).scalar_one_or_none()
    if question is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    await db.delete(question)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="StreQuestion", object_id=question_id)


@router.get("/questions/import-template/")
async def question_import_template(exam: str, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    from fastapi.responses import Response

    from app.stre import question_import

    return Response(
        content=question_import.template_file(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="STRE-Question-Template.xlsx"'},
    )


@router.post("/questions/import/")
async def question_import_commit(
    request: Request, exam: str, file: UploadFile, dry_run: str = Form("true"), section: str = Form(""), class_band: str = Form(""),
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    from app.stre import question_import

    exam_row = await _get_exam_or_404(db, uuid.UUID(exam))
    raw = await file.read()
    rows, header_error = question_import.parse_rows(file.filename or "", raw)
    if header_error:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"file": [header_error]})
    question_import.apply_overrides(rows, section, class_band)
    valid, errors = question_import.validate_rows(rows)
    is_dry_run = str(dry_run).lower() != "false"
    if is_dry_run or errors:
        return {
            "total": len(rows), "valid": len(valid), "invalid": len(errors),
            "errors": errors[:300],
            "preview": [{"question": r["question"], "subject": r.get("subject", ""), "class_band": r.get("class_band", "all"), "section": r.get("section", "General"), "options": r["options"], "correct": r["correct"], "marks": str(r["marks"])} for r in valid[:15]],
        }
    imported = await question_import.import_rows(db, exam_row, valid)
    await log_action(db, request, "stre_questions_imported", user_id=current.user.id, model_name="StreExam", object_id=exam_row.id, changes={"exam": exam_row.code, "rows": imported, "file": file.filename})
    return {"imported": imported, "detail": f"{imported} question(s) imported."}


# ---------------------------------------------------------------- registration admin


def _masked_aadhaar(reg: StreRegistration) -> str:
    try:
        aadhaar = decrypt_aadhaar(reg.aadhaar_encrypted) if reg.aadhaar_encrypted else ""
        return f"XXXX XXXX {aadhaar[-4:]}" if aadhaar else ""
    except Exception:  # noqa: BLE001 — bad/legacy ciphertext falls back to the last-4 we kept separately
        return f"XXXX XXXX {reg.aadhaar_last4}" if reg.aadhaar_last4 else ""


def _masked_id_proof(reg: StreRegistration) -> str:
    last4 = reg.id_proof_number_last4 or reg.aadhaar_last4
    if not last4:
        try:
            number = decrypt_sensitive_id(reg.id_proof_number_encrypted) if reg.id_proof_number_encrypted else ""
            last4 = number[-4:]
        except Exception:  # noqa: BLE001
            last4 = ""
    return f"•••• {last4}" if last4 else ""


async def _reg_out(db: AsyncSession, reg: StreRegistration) -> StreAdminRegistrationOut:
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    slot = None
    if reg.slot_id:
        slot = (await db.execute(select(StreExamSlot).where(StreExamSlot.id == reg.slot_id))).scalar_one_or_none()
    return stre_admin_registration_out(
        reg, exam, slot, aadhaar_number=_masked_aadhaar(reg),
        id_proof_type=reg.id_proof_type or ("aadhaar" if reg.aadhaar_last4 else ""),
        id_proof_number=_masked_id_proof(reg),
    )


async def _get_reg_or_404(db: AsyncSession, reg_id: uuid.UUID) -> StreRegistration:
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.id == reg_id))).scalar_one_or_none()
    if reg is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return reg


def _reg_search_filter(stmt, search: str):
    like = f"%{search}%"
    return stmt.where(or_(
        StreRegistration.registration_no.ilike(like), StreRegistration.roll_no.ilike(like),
        StreRegistration.first_name.ilike(like), StreRegistration.last_name.ilike(like),
        StreRegistration.email.ilike(like), StreRegistration.mobile.ilike(like),
        StreRegistration.father_name.ilike(like), StreRegistration.payment_reference.ilike(like),
    ))


def _registrations_base_stmt(exam: uuid.UUID | None, reg_status: str | None, subject: str | None, payment_issue: str | None, search: str, hide_online_unpaid: bool = False):
    stmt = select(StreRegistration)
    if exam:
        stmt = stmt.where(StreRegistration.exam_id == exam)
    if payment_issue == "failed":
        stmt = stmt.where(StreRegistration.status == StreRegistration.Status.PAYMENT_PENDING, StreRegistration.last_payment_status.in_(["failed", "cancelled"]))
    else:
        if reg_status:
            stmt = stmt.where(StreRegistration.status == reg_status)
        elif hide_online_unpaid:
            # Export: online ke adhoore (unpaid) attempt nahi; offline wale cash dete hain, isliye rehte hain.
            stmt = stmt.where(or_(StreRegistration.status != StreRegistration.Status.PAYMENT_PENDING, StreRegistration.exam_mode != "online"))
    if subject:
        stmt = stmt.where(StreRegistration.subject == subject)
    if search:
        stmt = _reg_search_filter(stmt, search)
    return stmt


@router.get("/registrations/", response_model=Page[StreAdminRegistrationOut])
async def list_registrations(
    request: Request, params: PageParams = Depends(), exam: uuid.UUID | None = None, reg_status: str | None = None,
    subject: str | None = None, payment_issue: str | None = None, search: str = "",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    await auto_sync_payments(db)
    stmt = _registrations_base_stmt(exam, reg_status, subject, payment_issue, search).order_by(StreRegistration.created_at.desc())
    page = await paginate(db, stmt, params, request)
    page["results"] = [await _reg_out(db, reg) for reg in page["results"]]
    return page


@router.get("/registrations/stats/")
async def registration_stats(
    exam: uuid.UUID | None = None, reg_status: str | None = None, subject: str | None = None,
    payment_issue: str | None = None, search: str = "",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = _registrations_base_stmt(exam, reg_status, subject, payment_issue, search)
    rows = (await db.execute(stmt.with_only_columns(
        StreRegistration.status, func.count()
    ).group_by(StreRegistration.status))).all()
    by_status = dict(rows)
    collected_stmt = stmt.where(StreRegistration.status.in_([StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED]))
    collected = await db.scalar(collected_stmt.with_only_columns(
        func.coalesce(func.sum(StreRegistration.amount), 0)
    )) or 0

    unpaid_stmt = stmt.where(StreRegistration.status == StreRegistration.Status.PAYMENT_PENDING)
    failed = await db.scalar(select(func.count()).select_from(unpaid_stmt.where(StreRegistration.last_payment_status.in_(["failed", "cancelled"])).subquery())) or 0
    by_status["payment_pending"] = await db.scalar(select(func.count()).select_from(unpaid_stmt.subquery())) or 0
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    email_failed_stmt = select(func.count()).select_from(StreEmailLog).where(
        StreEmailLog.registration_id.in_(stmt.with_only_columns(StreRegistration.id)),
        StreEmailLog.status == StreEmailLog.Status.FAILED,
    )
    email_failed = await db.scalar(email_failed_stmt) or 0
    login_eligible_stmt = stmt.where(StreRegistration.status.in_([StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED]))
    login_eligible = await db.scalar(select(func.count()).select_from(login_eligible_stmt.subquery())) or 0
    login_enabled = await db.scalar(select(func.count()).select_from(login_eligible_stmt.where(StreRegistration.login_enabled.is_(True)).subquery())) or 0
    return {
        "total": total, "by_status": by_status, "collected": collected, "payment_failed": failed, "email_failed": email_failed,
        "auto_sync": payments.gateway_enabled(), "last_payment_check": None,
        "login_eligible": login_eligible, "login_enabled": login_enabled,
    }


@router.get("/online-monitor/")
async def online_exam_monitor(
    exam: uuid.UUID | None = None,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = (select(StreRegistration, StreExam, StreExamSlot, StreExamSession)
            .join(StreExam, StreExam.id == StreRegistration.exam_id)
            .outerjoin(StreExamSlot, StreExamSlot.id == StreRegistration.slot_id)
            .outerjoin(StreExamSession, StreExamSession.registration_id == StreRegistration.id)
            .where(StreRegistration.exam_mode == "online", StreRegistration.status != StreRegistration.Status.CANCELLED))
    if exam:
        stmt = stmt.where(StreRegistration.exam_id == exam)
    rows = (await db.execute(stmt.order_by(StreRegistration.registration_no))).all()
    session_ids = [session.id for _, _, _, session in rows if session]
    answered_map = {}
    if session_ids:
        answered_map = dict((await db.execute(
            select(StreExamAnswer.session_id, func.count()).where(
                StreExamAnswer.session_id.in_(session_ids), StreExamAnswer.selected_option_id.is_not(None)
            ).group_by(StreExamAnswer.session_id)
        )).all())
    question_counts = {}
    for reg, exam_obj, _, _ in rows:
        key = (exam_obj.id, (reg.subject or "").casefold(), class_band_for_level(reg.class_level))
        if key not in question_counts:
            question_counts[key] = await db.scalar(select(func.count()).select_from(StreQuestion).where(
                StreQuestion.exam_id == exam_obj.id, StreQuestion.is_active.is_(True),
                or_(StreQuestion.subject == "", StreQuestion.subject.ilike((reg.subject or "").strip())),
                or_(StreQuestion.class_band == "all", StreQuestion.class_band == key[2]),
            )) or 0
    now = datetime.now(timezone.utc)
    counts = {"total": 0, "not_entered": 0, "opened": 0, "system_check": 0, "in_progress": 0, "active": 0, "disconnected": 0, "expired": 0, "submitted": 0, "issues": 0}
    results = []
    for reg, exam_obj, slot, session in rows:
        issue_open = bool(session and session.issue_reported_at and not session.issue_resolved_at)
        if session is None:
            state = "not_entered"
        elif session.status in (StreExamSession.Status.SUBMITTED, StreExamSession.Status.AUTO_SUBMITTED):
            state = "submitted"
        elif session.status == StreExamSession.Status.IN_PROGRESS:
            seen = session.last_seen_at
            if session.ends_at and session.ends_at <= now:
                state = "expired"
            else:
                state = "active" if seen and now - seen <= timedelta(seconds=90) else "disconnected"
            counts["in_progress"] += 1
        elif session.system_check_passed_at:
            state = "system_check"
        else:
            state = "opened"
        counts["total"] += 1
        counts[state] += 1
        counts["issues"] += int(issue_open)
        results.append({"id": str(reg.id), "exam_id": str(reg.exam_id), "registration_no": reg.registration_no,
                        "roll_no": reg.roll_no, "name": reg.full_name, "mobile": reg.mobile, "email": reg.email,
                        "school_name": reg.school_name, "class_level": reg.class_level, "slot": slot.label if slot else "",
                        "registration_status": reg.status, "exam_state": state, "session_status": session.status if session else "",
                        "opened_at": session.created_at if session else None, "system_check_at": session.system_check_passed_at if session else None,
                        "started_at": session.started_at if session else None, "last_seen_at": session.last_seen_at if session else None,
                        "submitted_at": session.submitted_at if session else None, "answered": answered_map.get(session.id, 0) if session else 0,
                        "total_questions": question_counts.get((exam_obj.id, (reg.subject or "").casefold(), class_band_for_level(reg.class_level)), 0), "issue_note": session.issue_note if issue_open else "",
                        "issue_reported_at": session.issue_reported_at if issue_open else None,
                        "warning_count": (session.warning_count or 0) if session else 0,
                        "last_warning": session.warnings[-1]["kind"] if session and session.warnings else "",
                        "auto_submit_reason": (session.auto_submit_reason or "") if session else ""})
    exam_stmt = select(StreExam).where(StreExam.id == exam) if exam else select(StreExam).where(
        StreExam.id.in_(select(StreRegistration.exam_id).where(StreRegistration.exam_mode == "online")))
    exams = (await db.execute(exam_stmt.order_by(StreExam.exam_date.desc()))).scalars().all()
    readiness = [exam_readiness(e) for e in exams]
    return {"counts": counts, "results": results, "readiness": readiness}


@router.post("/online-monitor/{reg_id}/resolve/")
async def resolve_online_exam_issue(
    reg_id: uuid.UUID, request: Request,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    session = (await db.execute(select(StreExamSession).join(StreRegistration).where(
        StreExamSession.registration_id == reg_id, StreRegistration.exam_mode == "online"
    ).with_for_update())).scalar_one_or_none()
    if session is None or not session.issue_reported_at or session.issue_resolved_at:
        raise ApiError(404, "There is no open issue for this candidate.")
    session.issue_resolved_at = datetime.now(timezone.utc)
    await log_action(db, request, "stre_exam_issue_resolved", user_id=current.user.id,
                     model_name="StreRegistration", object_id=reg_id,
                     changes={"registration_id": str(reg_id)})
    return {"detail": "Issue marked as resolved."}


@router.get("/online-monitor/{reg_id}/answers/")
async def online_exam_answer_sheet(
    reg_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    """Which questions this candidate attempted, and the option they picked."""
    _require_admin(current)
    row = (await db.execute(select(StreExamSession, StreRegistration).join(StreRegistration).where(
        StreExamSession.registration_id == reg_id))).first()
    if row is None:
        raise ApiError(404, "This candidate has not opened the exam.")
    session, reg = row
    rows = answer_sheet(await _question_payload(db, session))
    return {"registration_no": reg.registration_no, "name": reg.full_name, "status": session.status,
            "answered": sum(r["answered"] for r in rows), "total": len(rows), "questions": rows}


@router.post("/online-monitor/{reg_id}/extend/")
async def extend_online_exam_time(
    reg_id: uuid.UUID, request: Request, body: dict = Body(...),
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    """Give one candidate extra minutes while their online exam is running."""
    from app.stre import exam_engine

    _require_admin(current)
    try:
        minutes = int(body.get("minutes"))
    except (TypeError, ValueError):
        raise ApiError(400, {"minutes": ["Enter between 1 and 60 minutes."]})
    row = (await db.execute(select(StreExamSession, StreRegistration).join(StreRegistration).where(
        StreExamSession.registration_id == reg_id, StreRegistration.exam_mode == "online").with_for_update(of=StreExamSession))).first()
    if row is None:
        raise ApiError(400, "This candidate has not opened the exam.")
    session, reg = row
    exam_engine.extend_time(session, minutes)
    await db.flush()
    await log_action(db, request, "stre_exam_time_extended", user_id=current.user.id, model_name="StreRegistration", object_id=reg_id,
                     changes={"registration_no": reg.registration_no, "minutes": minutes, "ends_at": session.ends_at.isoformat()})
    local = session.ends_at.astimezone(exam_engine.IST)
    return {"detail": f"{minutes} minute(s) added. New end time: {local:%I:%M %p}.", "ends_at": session.ends_at}


@router.post("/online-monitor/{reg_id}/reset/")
async def reset_online_exam_attempt(
    reg_id: uuid.UUID, request: Request,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    """Clear one candidate's online attempt (answers, camera photos, result, feedback) so they
    can take the exam again — for test runs. The registration itself stays."""
    from app.stre.models import StreExamAnswer, StreFeedback, StreResult

    _require_admin(current)
    row = (await db.execute(select(StreExamSession, StreRegistration).join(StreRegistration).where(
        StreExamSession.registration_id == reg_id, StreRegistration.exam_mode == "online"))).first()
    if row is None:
        raise ApiError(400, "This candidate has not opened the exam, so there is nothing to reset.")
    session, reg = row
    info = {"registration_no": reg.registration_no, "status": str(session.status), "score": str(session.score) if session.score is not None else None}
    snapshots = (await db.execute(_snapshots_for(reg_id))).scalars().all()
    files = [s.image for s in snapshots if s.image]
    for snapshot in snapshots:
        await db.delete(snapshot)
    await db.execute(delete(StreExamAnswer).where(StreExamAnswer.session_id == session.id))
    await db.delete(session)
    await db.execute(delete(StreResult).where(StreResult.registration_id == reg_id))
    await db.execute(delete(StreFeedback).where(StreFeedback.registration_id == reg_id))
    await db.flush()
    await log_action(db, request, "stre_exam_attempt_reset", user_id=current.user.id, model_name="StreRegistration", object_id=reg_id, changes=info)
    for f in files:
        delete_registration_file(f)
    return {"detail": "Attempt cleared. The candidate can take the exam again."}


@router.get("/registrations/export/")
async def export_registrations(
    exam: uuid.UUID | None = None, reg_status: str | None = None, subject: str | None = None,
    payment_issue: str | None = None, search: str = "",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = _registrations_base_stmt(exam, reg_status, subject, payment_issue, search, hide_online_unpaid=True).order_by(StreRegistration.created_at.desc())
    regs = (await db.execute(stmt)).scalars().all()
    from app.core.demographics import CASTE_CATEGORY_LABELS, STATE_LABELS
    from app.stre.models import GENDER_CHOICES

    gender_labels = dict(GENDER_CHOICES)
    rows = [
        [
            r.registration_no, r.roll_no, r.first_name, r.last_name, r.father_name,
            gender_labels.get(r.gender, r.gender), CASTE_CATEGORY_LABELS.get(r.caste_category, r.caste_category),
            STATE_LABELS.get(r.state_code, r.state_code), class_level_label(r.class_level), r.school_name, r.address,
            r.email, r.mobile, r.subject, ", ".join(r.interests or []), r.aim_of_life, r.status_label(), r.amount,
            r.payment_reference or r.razorpay_payment_id, r.created_at.strftime("%d-%m-%Y %H:%M"),
        ]
        for r in regs
    ]
    headers = ["Registration no", "Roll no", "First name", "Last name", "Father's name", "Gender", "Caste category", "State", "Class / Qualification", "School / College", "Address", "Email", "Mobile", "Subject", "Interests", "Aim of life", "Status", "Amount", "Payment ref", "Registered on"]
    return csv_download("stre-registrations.csv", headers, rows)


ONLINE_PAYMENT_METHODS = ("phonepe", "cashfree", "razorpay")


@router.get("/registrations/{reg_id}/receipt/")
async def registration_receipt_pdf(
    reg_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    from fastapi.responses import Response as RawResponse
    from app.config import get_settings
    from app.stre.pdf import create_payment_receipt_pdf

    _require_admin(current)
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.id == reg_id))).scalar_one_or_none()
    if reg is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if reg.status not in (StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Payment has not been confirmed yet. Receipt is available after payment.")
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    pdf_bytes = create_payment_receipt_pdf(reg, exam, get_settings().site_url)
    return RawResponse(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="STRE-Fee-Receipt-{reg.registration_no}.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/registrations/payments/")
async def payment_ledger(
    exam: uuid.UUID | None = None, method: str = "", mode: str = "", q: str = "", export: str = "",
    date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    """Port of Django payments ledger: every received fee, who paid, how, when, recorded by whom."""
    from app.accounts.models import User
    from app.core.models import AuditLog
    from app.stre.registration_slip_layout import METHOD_LABELS

    _require_admin(current)
    stmt = select(StreRegistration, StreExam.title).join(StreExam, StreExam.id == StreRegistration.exam_id).where(
        StreRegistration.paid_at.is_not(None), StreRegistration.status != StreRegistration.Status.CANCELLED)
    if exam:
        stmt = stmt.where(StreRegistration.exam_id == exam)
    method = method.strip().lower()
    if method == "online":
        stmt = stmt.where(StreRegistration.payment_method.in_(ONLINE_PAYMENT_METHODS))
    elif method == "manual":
        stmt = stmt.where(StreRegistration.payment_method.not_in(ONLINE_PAYMENT_METHODS))
    elif method:
        stmt = stmt.where(StreRegistration.payment_method == method)
    if mode in ("online", "offline"):
        stmt = stmt.where(StreRegistration.exam_mode == mode)
    paid_day = func.date(func.timezone("Asia/Kolkata", StreRegistration.paid_at))
    if date_from:
        stmt = stmt.where(paid_day >= date_from)
    if date_to:
        stmt = stmt.where(paid_day <= date_to)
    q = q.strip()
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(StreRegistration.first_name.ilike(like), StreRegistration.last_name.ilike(like),
                              StreRegistration.registration_no.ilike(like), StreRegistration.roll_no.ilike(like),
                              StreRegistration.mobile.ilike(like), StreRegistration.payment_reference.ilike(like)))
    all_rows = (await db.execute(stmt.order_by(StreRegistration.paid_at.desc()))).all()
    regs = all_rows if export == "csv" else all_rows[:2000]
    by_method: dict = {}
    total = 0
    for reg, _title in all_rows:
        key = reg.payment_method or "other"
        entry = by_method.setdefault(key, {"count": 0, "amount": 0})
        entry["count"] += 1
        entry["amount"] += reg.amount or 0
        total += reg.amount or 0
    ids = [str(reg.id) for reg, _ in regs]
    recorded: dict = {}
    if ids:
        logs = (await db.execute(select(AuditLog.object_id, User.first_name, User.last_name, User.email)
                                 .outerjoin(User, User.id == AuditLog.user_id)
                                 .where(AuditLog.action == "stre_payment_verified", AuditLog.model == "StreRegistration", AuditLog.object_id.in_(ids))
                                 .order_by(AuditLog.created_at))).all()
        for object_id, first, last, email in logs:
            recorded[object_id] = f"{first or ''} {last or ''}".strip() or email or "Admin"
    results = [{
        "id": str(reg.id), "registration_no": reg.registration_no, "roll_no": reg.roll_no, "name": f"{reg.first_name} {reg.last_name}".strip(),
        "mobile": reg.mobile, "exam_title": title, "exam_mode": reg.exam_mode, "amount": reg.amount,
        "method": reg.payment_method, "method_label": METHOD_LABELS.get(reg.payment_method or "", (reg.payment_method or "-").title()),
        "reference": reg.payment_reference or reg.razorpay_payment_id or "", "paid_at": reg.paid_at, "status": reg.status,
        "recorded_by": "Online gateway" if reg.payment_method in ONLINE_PAYMENT_METHODS else recorded.get(str(reg.id), "-"),
    } for reg, title in regs]
    if export == "csv":
        return csv_download("stre-fee-payments.csv",
                            ["Paid on", "Registration no", "Roll no", "Name", "Mobile", "Exam mode", "Amount", "Method", "Receipt / reference", "Recorded by"],
                            [[r["paid_at"].astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d-%m-%Y %H:%M"), r["registration_no"], r["roll_no"], r["name"], r["mobile"],
                              r["exam_mode"], r["amount"], r["method_label"], r["reference"], r["recorded_by"]] for r in results])
    return {"count": len(all_rows), "total_amount": total, "by_method": by_method, "truncated": len(all_rows) > len(regs), "results": results}


@router.get("/registrations/attendance/")
async def registration_attendance(
    exam: uuid.UUID | None = None, mode: str = "",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    """Attendance sheet includes every application, including unpaid/pending forms."""
    _require_admin(current)
    stmt = (select(StreRegistration, StreExam, StreExamSlot, StreExamSession, StreExamAttendance)
            .join(StreExam, StreExam.id == StreRegistration.exam_id)
            .outerjoin(StreExamSlot, StreExamSlot.id == StreRegistration.slot_id)
            .outerjoin(StreExamSession, StreExamSession.registration_id == StreRegistration.id)
            .outerjoin(StreExamAttendance, StreExamAttendance.registration_id == StreRegistration.id))
    if exam:
        stmt = stmt.where(StreRegistration.exam_id == exam)
    if mode in {"online", "offline"}:
        stmt = stmt.where(StreRegistration.exam_mode == mode)
    rows = (await db.execute(stmt.order_by(StreExam.exam_date, StreRegistration.registration_no))).all()
    counts = {"total": 0, "eligible": 0, "online": 0, "offline": 0, "present": 0, "absent": 0, "pending": 0, "cancelled": 0, "paid": 0}
    results = []
    for reg, exam_obj, slot, session, mark in rows:
        online_started = bool(session and session.started_at)
        attendance = "present" if online_started else (mark.status if mark else "pending")
        source = "online" if online_started else (mark.source if mark else "")
        marked_at = session.started_at if online_started else (mark.marked_at if mark else None)
        counts["total"] += 1
        counts[reg.exam_mode] += 1
        counts[attendance] += 1
        counts["cancelled"] += int(reg.status == StreRegistration.Status.CANCELLED)
        counts["paid"] += int(reg.is_paid)
        counts["eligible"] += int(reg.is_paid and reg.status != StreRegistration.Status.CANCELLED)
        results.append({"id": str(reg.id), "exam_id": str(reg.exam_id), "exam": exam_obj.title,
                        "registration_no": reg.registration_no, "roll_no": reg.roll_no, "name": reg.full_name,
                        "school_name": reg.school_name, "class_level": reg.class_level, "subject": reg.subject,
                        "exam_mode": reg.exam_mode, "slot": slot.label if slot else "", "registration_status": reg.status,
                        "attendance": attendance, "attendance_source": source, "marked_at": marked_at,
                        "session_status": session.status if session else "not_started"})
    return {"counts": counts, "results": results}


@router.get("/registrations/attendance/pdf/")
async def registration_attendance_pdf(
    exam: uuid.UUID, mode: str = "all",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    if mode not in {"all", "online", "offline"}:
        raise ApiError(400, "Choose all, online, or offline.")
    exam_obj = await _get_exam_or_404(db, exam)
    data = await registration_attendance(exam=exam, mode="" if mode == "all" else mode, current=current, db=db)
    from app.stre.pdf import create_attendance_sheet_pdf

    content = create_attendance_sheet_pdf(exam_obj, data["results"], data["counts"], mode)
    return Response(content=content, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="{exam_obj.code.lower()}-{mode}-attendance.pdf"',
        "Cache-Control": "private, no-store",
    })


@router.post("/registrations/{reg_id}/attendance/")
async def mark_registration_attendance(
    reg_id: uuid.UUID, body: dict, request: Request,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    state = str(body.get("status", "")).lower()
    if state not in {"present", "absent"}:
        raise ApiError(400, "Choose present or absent.")
    mark = (await db.execute(select(StreExamAttendance).where(StreExamAttendance.registration_id == reg.id).with_for_update())).scalar_one_or_none()
    if mark is None:
        mark = StreExamAttendance(id=uuid.uuid4(), registration_id=reg.id, status=state, source="admin", marked_at=datetime.now(timezone.utc), note=str(body.get("note", ""))[:200])
        db.add(mark)
    else:
        mark.status, mark.source, mark.marked_at, mark.note = state, "admin", datetime.now(timezone.utc), str(body.get("note", ""))[:200]
    await db.flush()
    await log_action(db, request, "stre_exam_attendance_marked", user_id=current.user.id,
                     model_name="StreRegistration", object_id=reg.id,
                     changes={"status": state, "exam_mode": reg.exam_mode})
    return {"id": str(reg.id), "attendance": mark.status, "attendance_source": mark.source, "marked_at": mark.marked_at}


@router.delete("/registrations/{reg_id}/attendance/", status_code=status.HTTP_204_NO_CONTENT)
async def clear_registration_attendance(reg_id: uuid.UUID, request: Request, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    marks = (await db.execute(delete(StreExamAttendance).where(StreExamAttendance.registration_id == reg.id))).rowcount or 0
    sessions, files = 0, []
    if reg.exam_mode == "online":
        session_ids = select(StreExamSession.id).where(StreExamSession.registration_id == reg.id)
        files = [img for img in (await db.execute(select(StreProctorSnapshot.image).where(StreProctorSnapshot.session_id.in_(session_ids)))).scalars() if img]
        await db.execute(delete(StreExamAnswer).where(StreExamAnswer.session_id.in_(session_ids)))
        await db.execute(delete(StreProctorSnapshot).where(StreProctorSnapshot.session_id.in_(session_ids)))
        sessions = (await db.execute(delete(StreExamSession).where(StreExamSession.registration_id == reg.id))).rowcount or 0
    if not (marks or sessions):
        raise ApiError(400, {"detail": "There is no attendance or online exam session to clear."})
    await db.flush()
    await log_action(db, request, "stre_exam_attendance_cleared", user_id=current.user.id, model_name="StreRegistration", object_id=reg.id, changes={"registration_no": reg.registration_no, "online_session_reset": bool(sessions)})
    for f in files:
        delete_registration_file(f)


@router.get("/registrations/{reg_id}/", response_model=StreAdminRegistrationOut)
async def retrieve_registration(reg_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    return await _reg_out(db, reg)


@router.patch("/registrations/{reg_id}/")
async def update_registration(
    request: Request, reg_id: uuid.UUID,
    first_name: str | None = Form(None), last_name: str | None = Form(None), email: str | None = Form(None),
    mobile: str | None = Form(None), date_of_birth: str | None = Form(None), login_enabled: bool | None = Form(None),
    father_name: str | None = Form(None), gender: str | None = Form(None),
    caste_category: str | None = Form(None), state_code: str | None = Form(None), school_name: str | None = Form(None),
    class_level: str | None = Form(None), address: str | None = Form(None), subject: str | None = Form(None),
    subject_interest: str | None = Form(None), interests: list[str] | None = Form(None),
    aim_of_life: str | None = Form(None), id_proof_type: str | None = Form(None),
    id_proof_number: str | None = Form(None), aadhaar_number: str | None = Form(None), admin_note: str | None = Form(None),
    resend_admit_card: str = Form(""), photo: UploadFile | None = File(None), signature: UploadFile | None = File(None),
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    """Admin candidate ki details theek kare (galti sudhaar)."""
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)

    from pydantic import ValidationError as PydanticValidationError

    from app.stre.public_router import _pydantic_errors_to_dict

    raw = {
        "first_name": first_name, "last_name": last_name, "email": email, "mobile": mobile,
        "date_of_birth": date_of_birth, "login_enabled": login_enabled, "father_name": father_name,
        "gender": gender, "caste_category": caste_category, "state_code": state_code, "school_name": school_name,
        "class_level": class_level, "address": address, "subject": subject, "subject_interest": subject_interest,
        "interests": interests, "aim_of_life": aim_of_life, "id_proof_type": id_proof_type,
        "id_proof_number": id_proof_number, "aadhaar_number": aadhaar_number, "admin_note": admin_note,
    }
    provided = {k: v for k, v in raw.items() if v is not None}
    try:
        data = StreAdminRegistrationUpdate(**provided)
    except PydanticValidationError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, _pydantic_errors_to_dict(exc)) from None
    changed_data = data.model_dump(exclude_unset=True)

    current_type = reg.id_proof_type or ("aadhaar" if reg.aadhaar_last4 else "")
    proof_type = changed_data.get("id_proof_type", current_type)
    if proof_type != current_type and "id_proof_number" not in changed_data:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"id_proof_number": ["Enter the new identity document number when changing its type."]})
    if "id_proof_number" in changed_data and not proof_type:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"id_proof_type": ["Select an identity document type."]})
    if proof_type == "aadhaar" and "id_proof_number" in changed_data:
        number = changed_data["id_proof_number"] or ""
        if len(number) != 12 or not number.isdigit():
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"id_proof_number": ["Aadhaar number must have exactly 12 digits."]})

    if changed_data.get("login_enabled") and changed_data.get("date_of_birth", reg.date_of_birth) is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"login_enabled": ["Set the candidate's date of birth before enabling portal login (it is used as the password)."]})

    others = select(StreRegistration.id).where(StreRegistration.exam_id == reg.exam_id, StreRegistration.id != reg.id)
    if "email" in changed_data and await db.scalar(others.where(StreRegistration.email == changed_data["email"])):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["Another candidate is already registered with this email for this exam."]})
    if "mobile" in changed_data and await db.scalar(others.where(StreRegistration.mobile == changed_data["mobile"])):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"mobile": ["Another candidate is already registered with this mobile number for this exam."]})

    changed: list[str] = []
    proof_type = changed_data.pop("id_proof_type", None)
    proof_number = changed_data.pop("id_proof_number", None)
    if proof_number is not None:
        proof_type = proof_type or reg.id_proof_type or ("aadhaar" if reg.aadhaar_last4 else "")
        proof_number = proof_number.strip()
        reg.id_proof_type = proof_type
        reg.id_proof_number_encrypted = encrypt_sensitive_id(proof_number)
        reg.id_proof_number_last4 = proof_number[-4:]
        reg.aadhaar_encrypted = encrypt_aadhaar(proof_number) if proof_type == "aadhaar" else ""
        reg.aadhaar_last4 = proof_number[-4:] if proof_type == "aadhaar" else ""
        changed.extend(["id_proof_type", "id_proof_number"])
    if "aadhaar_number" in changed_data:
        aadhaar = changed_data.pop("aadhaar_number")
        reg.id_proof_type = "aadhaar"
        reg.id_proof_number_encrypted = encrypt_sensitive_id(aadhaar)
        reg.id_proof_number_last4 = aadhaar[-4:]
        reg.aadhaar_encrypted = encrypt_aadhaar(aadhaar)
        reg.aadhaar_last4 = aadhaar[-4:]
        changed.extend(["id_proof_type", "id_proof_number"])
    old_files: list[str] = []
    if photo is not None:
        photo_bytes = await validate_registration_photo(photo)
        if reg.photo:
            old_files.append(reg.photo)
        reg.photo = save_registration_file(reg.exam_id, "photo", photo_bytes)
        changed.append("photo")
    if signature is not None:
        signature_bytes = await validate_registration_signature(signature)
        if reg.signature:
            old_files.append(reg.signature)
        reg.signature = save_registration_file(reg.exam_id, "signature", signature_bytes)
        changed.append("signature")
    for field, value in changed_data.items():
        if getattr(reg, field) != value:
            setattr(reg, field, value)
            changed.append(field)

    await db.flush()
    await log_action(db, request, "stre_registration_edited", user_id=current.user.id, model_name="StreRegistration", object_id=reg.id, changes={"fields": changed})

    resent = False
    if changed and resend_admit_card.lower() in ("1", "true", "yes") and reg.status == StreRegistration.Status.ADMIT_CARD_ISSUED:
        exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
        resent = await send_admit_card(db, reg, exam)

    for old in old_files:
        delete_registration_file(old)

    await db.refresh(reg)
    out = (await _reg_out(db, reg)).model_dump()
    out["changed_fields"] = changed
    out["admit_card_resent"] = resent
    return out


@router.delete("/registrations/{reg_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_registration(request: Request, reg_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    """Galat / duplicate registration hatao (audit log me record)."""
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    info = {"registration_no": reg.registration_no, "email": reg.email, "status": reg.status, "roll_no": reg.roll_no}
    files = [f for f in (reg.photo, reg.signature) if f]
    snapshots = (await db.execute(_snapshots_for(reg_id))).scalars().all()
    for snapshot in snapshots:
        files.append(snapshot.image)
        await db.delete(snapshot)
    if snapshots:
        await db.flush()
    await log_action(db, request, "stre_registration_deleted", user_id=current.user.id, model_name="StreRegistration", object_id=reg.id, changes=info)
    await db.delete(reg)
    await db.flush()
    for f in files:
        delete_registration_file(f)


MANUAL_PAYMENT_METHODS = ("cash", "upi", "bank", "cheque", "offline", "other")


@router.post("/registrations/{reg_id}/change-mode/")
async def change_mode(request: Request, reg_id: uuid.UUID, body: dict | None = None, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    """Port of Django change_mode: only the exam cell moves a candidate between offline and online."""
    from app.stre.public_router import _mode_change_block

    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    target = str((body or {}).get("exam_mode", "")).strip().lower()
    if target not in ("online", "offline"):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"exam_mode": ["Choose online or offline."]})
    if target != reg.exam_mode:
        exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
        blocked = await _mode_change_block(db, reg, exam, target)
        if blocked:
            raise ApiError(status.HTTP_400_BAD_REQUEST, blocked)
        old = reg.exam_mode
        reg.exam_mode = target
        await db.flush()
        await log_action(db, request, "stre_exam_mode_changed", user_id=current.user.id, model_name="StreRegistration", object_id=reg.id, changes={"from": old, "to": target})
        await db.commit()
    return (await _reg_out(db, reg)).model_dump()


@router.post("/registrations/{reg_id}/mark-paid/")
async def mark_paid(request: Request, reg_id: uuid.UUID, body: dict | None = None, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    if reg.is_paid:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Already marked as paid.")
    body = body or {}
    method = str(body.get("method", "")).strip().lower()
    if method and method not in MANUAL_PAYMENT_METHODS:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"method": [f"Choose one of: {', '.join(MANUAL_PAYMENT_METHODS)}."]})
    reg.payment_method = method or reg.payment_method or "offline"
    reg.payment_reference = str(body.get("reference", "")).strip()[:100]
    reg.status = StreRegistration.Status.ADMIT_CARD_ISSUED if reg.admit_card_issued_at else StreRegistration.Status.PAID
    reg.paid_at = datetime.now(timezone.utc)
    await db.flush()
    await log_action(db, request, "stre_payment_verified", user_id=current.user.id, model_name="StreRegistration", object_id=reg.id, changes={"method": reg.payment_method})
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    await _after_payment(db, reg, exam)
    await db.refresh(reg)
    sent = None
    if str(body.get("issue_admit_card", "")).lower() in ("1", "true", "yes") and reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
        from app.stre.public_router import _issue_and_send_admit

        sent = await _issue_and_send_admit(db, reg, exam)
        await log_action(db, request, "stre_admit_card_issued", user_id=current.user.id, model_name="StreRegistration", object_id=reg.id)
        await db.refresh(reg)
    data = (await _reg_out(db, reg)).model_dump()
    data["email_sent"] = sent
    return data


@router.post("/registrations/{reg_id}/check-payment/", response_model=StreAdminRegistrationOut)
async def check_payment(request: Request, reg_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    """Gateway (PhonePe / Cashfree) se is registration ka payment abhi check karo."""
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    if reg.is_paid:
        out = (await _reg_out(db, reg)).model_dump()
        out["message"] = "Payment is already confirmed."
        return out
    if reg.payment_method not in payments.GATEWAY_METHODS or not reg.gateway_order_id:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This candidate has not started an online payment yet.")
    label = payments.gateway_label(reg.payment_method)
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    try:
        reg = await _confirm_cashfree(db, reg, exam, reg.gateway_order_id)
    except ApiError as exc:
        detail = exc.errors.get("detail") if isinstance(exc.errors, dict) else exc.errors
        raise ApiError(status.HTTP_400_BAD_REQUEST, detail or f"Payment is not completed on {label} yet.") from None
    if not reg.is_paid:
        raise ApiError(status.HTTP_400_BAD_REQUEST, f"Payment is not completed on {label} yet.")
    await log_action(db, request, "stre_payment_synced", user_id=current.user.id, model_name="StreRegistration", object_id=reg.id, changes={"order": reg.gateway_order_id})
    out = (await _reg_out(db, reg)).model_dump()
    out["message"] = f"Payment found on {label} and confirmed. Confirmation email sent."
    return out


@router.post("/registrations/sync-payments/")
async def sync_payments(request: Request, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    """Saare pending gateway (PhonePe / Cashfree) orders ek saath check karo."""
    _require_admin(current)
    if not payments.gateway_enabled():
        raise ApiError(status.HTTP_400_BAD_REQUEST, "No online payment gateway is configured.")
    pending = (await db.execute(
        select(StreRegistration).where(
            StreRegistration.status == StreRegistration.Status.PAYMENT_PENDING,
            StreRegistration.payment_method.in_(payments.GATEWAY_METHODS),
            StreRegistration.gateway_order_id != "",
        ).order_by(StreRegistration.updated_at.desc()).limit(100)
    )).scalars().all()
    confirmed = []
    for reg in pending:
        exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
        try:
            reg = await _confirm_cashfree(db, reg, exam, reg.gateway_order_id)
        except ApiError:
            continue
        if reg.is_paid:
            confirmed.append(reg.registration_no)
    if confirmed:
        await log_action(db, request, "stre_payments_synced", user_id=current.user.id, model_name="StreRegistration", object_id=current.user.id, changes={"confirmed": confirmed})
    n = len(confirmed)
    return {"checked": len(pending), "confirmed": confirmed, "detail": f"Checked {len(pending)} pending online payment(s). {n} confirmed{': ' + ', '.join(confirmed) if n else ''}."}


@router.post("/registrations/{reg_id}/cancel/", response_model=StreAdminRegistrationOut)
async def cancel_registration(request: Request, reg_id: uuid.UUID, body: dict | None = None, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    reg.status = StreRegistration.Status.CANCELLED
    reg.admin_note = str((body or {}).get("note", ""))[:300]
    await db.flush()
    await log_action(db, request, "stre_registration_cancelled", user_id=current.user.id, model_name="StreRegistration", object_id=reg.id)
    await db.refresh(reg)
    return await _reg_out(db, reg)


async def _issue_admit_card(db: AsyncSession, reg: StreRegistration, exam: StreExam) -> None:
    if not reg.is_paid:
        raise ApiError(status.HTTP_400_BAD_REQUEST, f"{reg.registration_no}: fee is not paid yet.")
    await _assign_roll_no(db, reg, exam)
    reg.status = StreRegistration.Status.ADMIT_CARD_ISSUED
    reg.admit_card_issued_at = reg.admit_card_issued_at or datetime.now(timezone.utc)
    await db.commit()


@router.post("/registrations/{reg_id}/issue-admit-card/")
async def issue_admit_card(request: Request, reg_id: uuid.UUID, body: dict | None = None, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    await _issue_admit_card(db, reg, exam)
    send = str((body or {}).get("send", "true")).lower() in ("1", "true", "yes")
    sent = await send_admit_card(db, reg, exam) if send else False
    await log_action(db, request, "stre_admit_card_issued", user_id=current.user.id, model_name="StreRegistration", object_id=reg.id)
    data = (await _reg_out(db, reg)).model_dump()
    data["email_sent"] = sent
    return data


@router.post("/registrations/{reg_id}/send-admit-card/")
async def send_admit_card_route(reg_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    reg = await _get_reg_or_404(db, reg_id)
    if reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Issue the admit card first.")
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    if not await send_admit_card(db, reg, exam):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The email could not be sent. Check the email settings and try again.")
    return {"detail": f"Admit card emailed to {reg.email}."}


@router.post("/registrations/generate-admit-cards/")
async def generate_admit_cards(request: Request, body: dict, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    exam = await _get_exam_or_404(db, body.get("exam"))
    send = str(body.get("send", "true")).lower() in ("1", "true", "yes")
    pending = (await db.execute(
        select(StreRegistration).where(StreRegistration.exam_id == exam.id, StreRegistration.status == StreRegistration.Status.PAID).order_by(StreRegistration.created_at)
    )).scalars().all()
    issued = sent = 0
    for reg in pending:
        await _issue_admit_card(db, reg, exam)
        issued += 1
        if send and await send_admit_card(db, reg, exam):
            sent += 1
    await log_action(db, request, "stre_admit_cards_generated", user_id=current.user.id, model_name="StreExam", object_id=exam.id, changes={"created": issued})
    return {"issued": issued, "emailed": sent, "detail": f"{issued} admit cards generated, {sent} emailed."}


@router.post("/registrations/send-pending-admit-cards/")
async def send_pending_admit_cards(body: dict, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    exam = await _get_exam_or_404(db, body.get("exam"))
    regs = (await db.execute(
        select(StreRegistration).where(
            StreRegistration.exam_id == exam.id, StreRegistration.status == StreRegistration.Status.ADMIT_CARD_ISSUED,
            StreRegistration.admit_card_sent_at.is_(None),
        )
    )).scalars().all()
    sent = 0
    for reg in regs:
        if await send_admit_card(db, reg, exam):
            sent += 1
    return {"emailed": sent, "detail": f"{sent} admit cards emailed."}


@router.post("/registrations/bulk-set-login/")
async def bulk_set_login(request: Request, body: dict, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    exam = await _get_exam_or_404(db, body.get("exam"))
    enabled = str(body.get("enabled", "true")).lower() in ("1", "true", "yes")
    result = await db.execute(
        update(StreRegistration)
        .where(
            StreRegistration.exam_id == exam.id,
            StreRegistration.status.in_([StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED]),
            StreRegistration.login_enabled != enabled,
        )
        .values(login_enabled=enabled)
    )
    updated = result.rowcount or 0
    await log_action(db, request, "stre_bulk_login_enabled" if enabled else "stre_bulk_login_disabled", user_id=current.user.id, model_name="StreExam", object_id=exam.id, changes={"updated": updated})
    verb = "enabled" if enabled else "disabled"
    return {"updated": updated, "detail": f"Candidate portal login {verb} for {updated} candidate{'s' if updated != 1 else ''}."}


def _snapshots_for(reg_id: uuid.UUID):
    return select(StreProctorSnapshot).join(StreExamSession).where(StreExamSession.registration_id == reg_id)


@router.get("/registrations/{reg_id}/snapshots/", response_model=list[StreSnapshotOut])
async def registration_snapshots(reg_id: uuid.UUID, response: Response, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    await _get_reg_or_404(db, reg_id)
    response.headers["Cache-Control"] = "private, no-store"
    rows = (await db.execute(_snapshots_for(reg_id).order_by(StreProctorSnapshot.captured_at))).scalars().all()
    return [StreSnapshotOut(id=row.id, captured_at=row.captured_at,
            url=f"/api/v1/stre/admin/registrations/{reg_id}/snapshots/{row.id}/") for row in rows]


@router.get("/registrations/{reg_id}/snapshots/{snapshot_id}/")
async def registration_snapshot_file(reg_id: uuid.UUID, snapshot_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    row = (await db.execute(_snapshots_for(reg_id).where(StreProctorSnapshot.id == snapshot_id))).scalar_one_or_none()
    if row is None:
        raise ApiError(404, "Not found.")
    response = _file_response(row.image)
    from pathlib import Path
    if not Path(response.path).is_file():
        raise ApiError(404, "Not found.")
    response.headers["Cache-Control"] = "private, no-store"
    return response


@router.get("/registrations/{reg_id}/file/{kind}/")
async def registration_file(reg_id: uuid.UUID, kind: str, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    if kind not in ("photo", "signature"):
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    reg = await _get_reg_or_404(db, reg_id)
    relative_path = reg.photo if kind == "photo" else reg.signature
    if not relative_path:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return _file_response(relative_path)


# ---------------------------------------------------------------- dashboard


@router.get("/dashboard/")
async def dashboard(current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    await auto_sync_payments(db)
    today = date.today()
    unpaid_count = await db.scalar(select(func.count()).select_from(StreRegistration).where(StreRegistration.status == StreRegistration.Status.PAYMENT_PENDING)) or 0

    open_exam = (await db.execute(
        select(StreExam).where(StreExam.registration_open.is_(True), StreExam.last_date >= today).order_by(StreExam.exam_date, StreExam.created_at)
    )).scalars().first()
    recent_exams = (await db.execute(
        select(StreExam).where(StreExam.exam_date >= today - timedelta(days=30)).order_by(StreExam.exam_date.desc()).limit(5)
    )).scalars().all()
    closed_exams = [
        {
            "id": str(e.id), "title": e.title, "code": e.code, "last_date": e.last_date,
            "reason": "Registration is switched off" if not e.registration_open else f"Last date ({e.last_date:%d %b %Y}) has passed",
        }
        for e in recent_exams if not _is_accepting(e)
    ]

    def _count(*extra_where):
        # Har registration gina jaata hai; bina fees wale "Fee pending" card me bhi dikhte hain.
        stmt = select(func.count()).select_from(StreRegistration).where(*extra_where)
        return db.scalar(stmt)

    exams_count = await db.scalar(select(func.count()).select_from(StreExam)) or 0
    registrations = await _count() or 0
    support_open = await db.scalar(select(func.count()).select_from(StreSupportTicket).where(StreSupportTicket.status != StreSupportTicket.Status.RESOLVED)) or 0
    today_count = await _count(func.date(StreRegistration.created_at) == today) or 0
    to_verify = await _count(StreRegistration.status == StreRegistration.Status.PAYMENT_SUBMITTED) or 0
    paid = await _count(StreRegistration.status == StreRegistration.Status.PAID) or 0
    admit_cards = await _count(StreRegistration.status == StreRegistration.Status.ADMIT_CARD_ISSUED) or 0
    collected = await db.scalar(
        select(func.coalesce(func.sum(StreRegistration.amount), 0)).where(
            StreRegistration.status.in_([StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED])
        )
    ) or 0

    open_exam_out = None
    if open_exam is not None:
        count = await db.scalar(select(func.count()).select_from(StreRegistration).where(StreRegistration.exam_id == open_exam.id))
        open_exam_out = _exam_out(open_exam, count or 0).model_dump()

    return {
        "exams": exams_count, "open_exam": open_exam_out, "closed_exams": closed_exams, "registrations": registrations,
        "support_open": support_open, "today": today_count, "payment_pending": unpaid_count, "to_verify": to_verify,
        "paid": paid, "admit_cards": admit_cards, "collected": collected,
    }


# ---------------------------------------------------------------- email status + test send


@router.get("/email/")
async def email_status(current: AuthenticatedUser = Depends(get_current_user)):
    _require_admin(current)
    return _email_status_payload()


def _email_status_payload() -> dict:
    from app.config import get_settings

    settings = get_settings()
    real = bool(settings.email_host_user)
    return {
        "mode": "smtp" if real else "console",
        "sends_real_email": real and bool(settings.email_host_user and settings.email_host_password),
        "host": settings.email_host if real else "",
        "user": settings.email_host_user if real else "",
        "from_email": settings.stre_from_email or settings.default_from_email,
        "site_url": settings.site_url,
    }


@router.post("/email/")
async def send_test_email_route(body: dict, current: AuthenticatedUser = Depends(get_current_user)):
    _require_admin(current)
    to = str(body.get("to") or current.user.email).strip()
    import re as _re

    if not _re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", to):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"to": ["Enter a valid email address."]})
    try:
        await send_test_email(to)
    except Exception as exc:  # noqa: BLE001 — SMTP ki asli wajah admin ko dikhao
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": [f"Email could not be sent: {exc}"]}) from None
    payload = _email_status_payload()
    note = "" if payload["sends_real_email"] else " (development mode: printed in the backend terminal, not delivered)"
    return {"detail": f"Test email sent to {to}{note}.", **payload}


# ---------------------------------------------------------------- bulk email


@router.post("/bulk-email/")
async def bulk_email(request: Request, body: dict, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    """Ek click: sabko admit card / announcement mail. Fail wale 'Failed' section me."""
    _require_admin(current)
    exam = await _get_exam_or_404(db, body.get("exam"))
    kind = str(body.get("kind", ""))
    batch = uuid.uuid4()
    base = select(StreRegistration).where(StreRegistration.exam_id == exam.id, StreRegistration.status != StreRegistration.Status.CANCELLED)

    issued = 0
    subject = message = ""
    if kind == "admit_card":
        if str(body.get("issue", "true")).lower() in ("1", "true", "yes"):
            pending = (await db.execute(base.where(StreRegistration.status == StreRegistration.Status.PAID).order_by(StreRegistration.created_at))).scalars().all()
            for reg in pending:
                await _issue_admit_card(db, reg, exam)
                issued += 1
        targets_stmt = base.where(StreRegistration.status == StreRegistration.Status.ADMIT_CARD_ISSUED)
        if str(body.get("only_unsent", "false")).lower() in ("1", "true", "yes"):
            targets_stmt = targets_stmt.where(StreRegistration.admit_card_sent_at.is_(None))
    elif kind == "announcement":
        subject = str(body.get("subject", "")).strip()[:200]
        message = str(body.get("message", "")).strip()[:5000]
        if len(subject) < 3:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"subject": ["Enter a subject and a message."]})
        if len(message) < 5:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"message": ["Write the message to send."]})
        audience = str(body.get("audience", "all"))
        valid_statuses = {StreRegistration.Status.PAYMENT_SUBMITTED, StreRegistration.Status.PAID, StreRegistration.Status.ADMIT_CARD_ISSUED, StreRegistration.Status.CANCELLED}
        targets_stmt = base.where(StreRegistration.status != StreRegistration.Status.PAYMENT_PENDING)
        if audience in valid_statuses:
            targets_stmt = base.where(StreRegistration.status == audience)
    else:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"kind": ["Choose admit_card or announcement."]})

    targets = (await db.execute(targets_stmt)).scalars().all()
    logs = [
        StreEmailLog(id=uuid.uuid4(), registration_id=r.id, kind=kind, subject=subject, message=message, to_email=r.email, batch=batch, created_at=datetime.now(timezone.utc))
        for r in targets
    ]
    db.add_all(logs)
    await db.flush()
    await log_action(db, request, "stre_bulk_email", user_id=current.user.id, model_name="StreExam", object_id=exam.id, changes={"count": len(logs), "kind": kind})

    for entry, reg in zip(logs, targets):
        if kind == "admit_card":
            if reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
                entry.status = StreEmailLog.Status.FAILED
                entry.error = "Admit card is not issued for this candidate."
                continue
            await deliver(db, reg, exam, StreEmailLog.Kind.ADMIT_CARD, log_entry=entry, batch=batch)
        else:
            await deliver(db, reg, exam, kind, subject=subject, message=message, log_entry=entry, batch=batch)
    await db.commit()

    return {
        "batch": str(batch), "queued": len(logs), "issued": issued,
        "detail": f"{len(logs)} emails are being sent" + (f" ({issued} new admit cards issued)" if issued else "") + ".",
    }


# ---------------------------------------------------------------- email log


def _email_log_out(entry: StreEmailLog, reg: StreRegistration | None) -> StreEmailLogOut:
    kind_labels = {"registration": "Registration", "payment": "Payment", "admit_card": "Admit card", "result": "Result", "announcement": "Announcement"}
    return StreEmailLogOut(
        id=entry.id, registration_id=entry.registration_id, registration_no=reg.registration_no if reg else "",
        candidate=reg.full_name if reg else "", batch=entry.batch, kind=entry.kind, kind_label=kind_labels.get(entry.kind, entry.kind),
        subject=entry.subject, to_email=entry.to_email, status=entry.status, error=entry.error, attempts=entry.attempts,
        created_at=entry.created_at, sent_at=entry.sent_at,
    )


@router.get("/email-logs/", response_model=Page[StreEmailLogOut])
async def list_email_logs(
    request: Request, params: PageParams = Depends(), status_filter: str | None = None, kind: str | None = None,
    batch: uuid.UUID | None = None, exam: uuid.UUID | None = None, search: str = "",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = select(StreEmailLog).order_by(StreEmailLog.created_at.desc())
    if status_filter:
        stmt = stmt.where(StreEmailLog.status == status_filter)
    if kind:
        stmt = stmt.where(StreEmailLog.kind == kind)
    if batch:
        stmt = stmt.where(StreEmailLog.batch == batch)
    if exam:
        stmt = stmt.where(StreEmailLog.registration_id.in_(select(StreRegistration.id).where(StreRegistration.exam_id == exam)))
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(
            StreEmailLog.to_email.ilike(like),
            StreEmailLog.registration_id.in_(select(StreRegistration.id).where(or_(
                StreRegistration.registration_no.ilike(like), StreRegistration.first_name.ilike(like), StreRegistration.last_name.ilike(like),
            ))),
        ))
    page = await paginate(db, stmt, params, request)
    regs = {}
    reg_ids = [entry.registration_id for entry in page["results"]]
    if reg_ids:
        regs = {r.id: r for r in (await db.execute(select(StreRegistration).where(StreRegistration.id.in_(reg_ids)))).scalars().all()}
    page["results"] = [_email_log_out(entry, regs.get(entry.registration_id)) for entry in page["results"]]
    return page


@router.get("/email-logs/summary/")
async def email_log_summary(
    status_filter: str | None = None, kind: str | None = None, batch: uuid.UUID | None = None, exam: uuid.UUID | None = None, search: str = "",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = select(StreEmailLog)
    if status_filter:
        stmt = stmt.where(StreEmailLog.status == status_filter)
    if kind:
        stmt = stmt.where(StreEmailLog.kind == kind)
    if batch:
        stmt = stmt.where(StreEmailLog.batch == batch)
    if exam:
        stmt = stmt.where(StreEmailLog.registration_id.in_(select(StreRegistration.id).where(StreRegistration.exam_id == exam)))
    rows = (await db.execute(stmt.with_only_columns(
        StreEmailLog.status, func.count()
    ).group_by(StreEmailLog.status))).all()
    counts = dict(rows)
    total = await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    return {"queued": counts.get(StreEmailLog.Status.QUEUED, 0), "sent": counts.get(StreEmailLog.Status.SENT, 0), "failed": counts.get(StreEmailLog.Status.FAILED, 0), "total": total}


@router.get("/email-logs/{log_id}/", response_model=StreEmailLogOut)
async def retrieve_email_log(log_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    """Django's StreEmailLogViewSet is a ReadOnlyModelViewSet — list + retrieve."""
    _require_admin(current)
    entry = (await db.execute(select(StreEmailLog).where(StreEmailLog.id == log_id))).scalar_one_or_none()
    if entry is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.id == entry.registration_id))).scalar_one_or_none()
    return _email_log_out(entry, reg)


@router.post("/email-logs/{log_id}/resend/")
async def resend_email_log(log_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    entry = (await db.execute(select(StreEmailLog).where(StreEmailLog.id == log_id))).scalar_one_or_none()
    if entry is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    reg = (await db.execute(select(StreRegistration).where(StreRegistration.id == entry.registration_id))).scalar_one_or_none()
    if reg is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The candidate for this email no longer exists.")
    exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
    if entry.kind == StreEmailLog.Kind.ADMIT_CARD and reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
        entry.status = StreEmailLog.Status.FAILED
        entry.error = "Admit card is not issued for this candidate."
        await db.commit()
    else:
        await deliver(db, reg, exam, entry.kind, subject=entry.subject, message=entry.message, log_entry=entry)
    await db.refresh(entry)
    if entry.status != StreEmailLog.Status.SENT:
        raise ApiError(status.HTTP_400_BAD_REQUEST, f"Could not send to {entry.to_email}: {entry.error or 'unknown error'}")
    out = _email_log_out(entry, reg).model_dump()
    return {"detail": f"Email sent to {entry.to_email}.", **out}


@router.post("/email-logs/resend-failed/")
async def resend_failed_email_logs(body: dict | None = None, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    body = body or {}
    stmt = select(StreEmailLog).where(StreEmailLog.status == StreEmailLog.Status.FAILED)
    if body.get("exam"):
        stmt = stmt.where(StreEmailLog.registration_id.in_(select(StreRegistration.id).where(StreRegistration.exam_id == body["exam"])))
    entries = (await db.execute(stmt)).scalars().all()
    for entry in entries:
        entry.status = StreEmailLog.Status.QUEUED
    await db.flush()
    for entry in entries:
        reg = (await db.execute(select(StreRegistration).where(StreRegistration.id == entry.registration_id))).scalar_one_or_none()
        if reg is None:
            entry.status = StreEmailLog.Status.FAILED
            entry.error = "The candidate for this email no longer exists."
            continue
        exam = (await db.execute(select(StreExam).where(StreExam.id == reg.exam_id))).scalar_one()
        if entry.kind == StreEmailLog.Kind.ADMIT_CARD and reg.status != StreRegistration.Status.ADMIT_CARD_ISSUED:
            entry.status = StreEmailLog.Status.FAILED
            entry.error = "Admit card is not issued for this candidate."
            continue
        await deliver(db, reg, exam, entry.kind, subject=entry.subject, message=entry.message, log_entry=entry)
    await db.commit()
    return {"queued": len(entries), "detail": f"Resending {len(entries)} failed emails."}


# ---------------------------------------------------------------- support admin


@router.get("/support/", response_model=Page[StreSupportTicketOut])
async def list_support_tickets(
    request: Request, params: PageParams = Depends(), status_filter: str | None = None, category: str | None = None, search: str = "",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = select(StreSupportTicket).order_by(StreSupportTicket.created_at.desc())
    if status_filter:
        stmt = stmt.where(StreSupportTicket.status == status_filter)
    if category:
        stmt = stmt.where(StreSupportTicket.category == category)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(
            StreSupportTicket.ticket_no.ilike(like), StreSupportTicket.name.ilike(like), StreSupportTicket.email.ilike(like),
            StreSupportTicket.mobile.ilike(like), StreSupportTicket.registration_no.ilike(like), StreSupportTicket.subject.ilike(like),
        ))
    page = await paginate(db, stmt, params, request)
    page["results"] = [_support_ticket_out(t) for t in page["results"]]
    return page


def _support_ticket_out(ticket: StreSupportTicket) -> StreSupportTicketOut:
    return StreSupportTicketOut(
        id=ticket.id, ticket_no=ticket.ticket_no, linked_registration_id=ticket.registration_id, linked_candidate="",
        registration_no=ticket.registration_no, name=ticket.name, email=ticket.email, mobile=ticket.mobile,
        category=ticket.category, category_label=ticket.category_label(), subject=ticket.subject, message=ticket.message,
        status=ticket.status, status_label=ticket.status_label(), admin_reply=ticket.admin_reply, replied_at=ticket.replied_at,
        created_at=ticket.created_at, updated_at=ticket.updated_at,
    )


@router.get("/support/counts/")
async def support_counts(current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    rows = (await db.execute(select(StreSupportTicket.status, func.count()).group_by(StreSupportTicket.status))).all()
    data = dict(rows)
    return {"open": data.get(StreSupportTicket.Status.OPEN, 0), "in_progress": data.get(StreSupportTicket.Status.IN_PROGRESS, 0), "resolved": data.get(StreSupportTicket.Status.RESOLVED, 0)}


@router.get("/support/{ticket_id}/", response_model=StreSupportTicketOut)
async def retrieve_support_ticket(ticket_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    ticket = (await db.execute(select(StreSupportTicket).where(StreSupportTicket.id == ticket_id))).scalar_one_or_none()
    if ticket is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return _support_ticket_out(ticket)


@router.patch("/support/{ticket_id}/", response_model=StreSupportTicketOut)
async def update_support_ticket(request: Request, ticket_id: uuid.UUID, body: StreSupportTicketUpdate, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    ticket = (await db.execute(select(StreSupportTicket).where(StreSupportTicket.id == ticket_id))).scalar_one_or_none()
    if ticket is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    before = ticket.admin_reply
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(ticket, field, value)
    if ticket.admin_reply and ticket.admin_reply != before:
        ticket.replied_at = datetime.now(timezone.utc)
    await db.flush()
    if ticket.admin_reply and ticket.admin_reply != before:
        from app.core.emails import send_support_reply

        await send_support_reply(ticket)
    await log_action(db, request, "stre_support_updated", user_id=current.user.id, model_name="StreSupportTicket", object_id=ticket.id, changes={"status": ticket.status})
    await db.refresh(ticket)
    return _support_ticket_out(ticket)


@router.delete("/support/{ticket_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_support_ticket(ticket_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    ticket = (await db.execute(select(StreSupportTicket).where(StreSupportTicket.id == ticket_id))).scalar_one_or_none()
    if ticket is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    await db.delete(ticket)
    await db.flush()


# ---------------------------------------------------------------- notice admin


def _notice_out(notice: StreNotice) -> StreNoticeOut:
    return StreNoticeOut(
        id=notice.id, title=notice.title, body=notice.body, is_pinned=notice.is_pinned, is_active=notice.is_active,
        publish_on=notice.publish_on, expires_on=notice.expires_on, created_at=notice.created_at,
        attachment_url=f"/api/v1/stre/notice-files/{notice.id}/" if notice.attachment else None,
        attachment_name=notice.attachment.rsplit("/", 1)[-1] if notice.attachment else None,
    )


@router.get("/notices/", response_model=Page[StreNoticeOut])
async def list_notices_admin(
    request: Request, params: PageParams = Depends(), search: str = "",
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    stmt = select(StreNotice).order_by(StreNotice.is_pinned.desc(), StreNotice.publish_on.desc())
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(StreNotice.title.ilike(like), StreNotice.body.ilike(like)))
    page = await paginate(db, stmt, params, request)
    page["results"] = [_notice_out(n) for n in page["results"]]
    return page


@router.get("/notices/{notice_id}/", response_model=StreNoticeOut)
async def retrieve_notice_admin(notice_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    """Django's StreNoticeAdminViewSet is a full ModelViewSet — list/retrieve/create/update/destroy."""
    _require_admin(current)
    notice = (await db.execute(select(StreNotice).where(StreNotice.id == notice_id))).scalar_one_or_none()
    if notice is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return _notice_out(notice)


@router.post("/notices/", response_model=StreNoticeOut, status_code=status.HTTP_201_CREATED)
async def create_notice(
    request: Request, title: str = Form(...), body_text: str = Form("", alias="body"), is_pinned: bool = Form(False),
    is_active: bool = Form(True), publish_on: date | None = Form(None), expires_on: date | None = Form(None),
    attachment: UploadFile | None = File(None), current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    try:
        data = StreNoticeCreate(title=title, body=body_text, is_pinned=is_pinned, is_active=is_active, publish_on=publish_on, expires_on=expires_on)
    except Exception as exc:  # noqa: BLE001 — pydantic.ValidationError
        from pydantic import ValidationError as PydanticValidationError

        if isinstance(exc, PydanticValidationError):
            from app.stre.public_router import _pydantic_errors_to_dict

            raise ApiError(status.HTTP_400_BAD_REQUEST, _pydantic_errors_to_dict(exc)) from None
        raise
    notice = StreNotice(id=uuid.uuid4(), publish_on=data.publish_on or date.today(), **data.model_dump(exclude={"publish_on"}))
    if attachment is not None:
        content = await validate_notice_attachment(attachment)
        notice.attachment = save_notice_attachment(notice.id, content)
    db.add(notice)
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="StreNotice", object_id=notice.id)
    await db.refresh(notice)
    return _notice_out(notice)


@router.patch("/notices/{notice_id}/", response_model=StreNoticeOut)
async def update_notice(
    request: Request, notice_id: uuid.UUID, title: str | None = Form(None), body_text: str | None = Form(None, alias="body"),
    is_pinned: bool | None = Form(None), is_active: bool | None = Form(None), publish_on: date | None = Form(None),
    expires_on: date | None = Form(None), remove_attachment: bool = Form(False), attachment: UploadFile | None = File(None),
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    notice = (await db.execute(select(StreNotice).where(StreNotice.id == notice_id))).scalar_one_or_none()
    if notice is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    raw = {"title": title, "body": body_text, "is_pinned": is_pinned, "is_active": is_active, "publish_on": publish_on, "expires_on": expires_on, "remove_attachment": remove_attachment}
    provided = {k: v for k, v in raw.items() if v is not None}
    try:
        data = StreNoticeUpdate(**provided)
    except Exception as exc:  # noqa: BLE001 — pydantic.ValidationError
        from pydantic import ValidationError as PydanticValidationError

        if isinstance(exc, PydanticValidationError):
            from app.stre.public_router import _pydantic_errors_to_dict

            raise ApiError(status.HTTP_400_BAD_REQUEST, _pydantic_errors_to_dict(exc)) from None
        raise

    start = data.publish_on if data.publish_on is not None else notice.publish_on
    end = data.expires_on if data.expires_on is not None else notice.expires_on
    if start and end and end < start:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"expires_on": ["The hide date must be on or after the publish date."]})

    changed = data.model_dump(exclude_unset=True, exclude={"remove_attachment"})
    for field, value in changed.items():
        setattr(notice, field, value)

    old_attachment = None
    if attachment is not None:
        content = await validate_notice_attachment(attachment)
        if notice.attachment:
            old_attachment = notice.attachment
        notice.attachment = save_notice_attachment(notice.id, content)
    elif data.remove_attachment and notice.attachment:
        old_attachment = notice.attachment
        notice.attachment = ""

    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="StreNotice", object_id=notice.id)
    if old_attachment:
        delete_notice_attachment(old_attachment)
    await db.refresh(notice)
    return _notice_out(notice)


@router.delete("/notices/{notice_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notice(request: Request, notice_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    notice = (await db.execute(select(StreNotice).where(StreNotice.id == notice_id))).scalar_one_or_none()
    if notice is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    attachment = notice.attachment
    await db.delete(notice)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="StreNotice", object_id=notice_id)
    if attachment:
        delete_notice_attachment(attachment)

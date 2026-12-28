"""Port of apps/campus/views.py's simple-CRUD viewsets (Notice, LibraryBook/Loan,
Transport*, Inventory*, Payroll*, Timetable, Homework, LeaveRequest,
ParentTeacherAppointment). Fees viewsets are a later phase's job.

Most of these map cleanly onto tenant_router(); a few (LibraryLoan's
return_book, PayrollRun's process, LeaveRequest's approve/reject, custom
role-scoped querysets) need their own extra routes appended afterward, the
same way academics/router.py's seed-classes action does."""
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from app.academics.models import ClassRoom, Subject, TeachingAssignment
from app.accounts.models import User
from app.campus.models import (
    Homework,
    InventoryItem,
    InventoryTransaction,
    LeaveRequest,
    LibraryBook,
    LibraryLoan,
    Notice,
    ParentTeacherAppointment,
    PayrollRun,
    Payslip,
    SalaryStructure,
    StudentTransportAssignment,
    TimetableEntry,
    TransportRoute,
    TransportStop,
    TransportVehicle,
)
from app.campus.schemas import (
    HomeworkCreate, HomeworkOut, HomeworkUpdate,
    InventoryItemCreate, InventoryItemOut, InventoryItemUpdate,
    InventoryTransactionCreate, InventoryTransactionOut, InventoryTransactionUpdate,
    LeaveRequestCreate, LeaveRequestOut, LeaveReviewIn,
    LibraryBookCreate, LibraryBookOut, LibraryBookUpdate,
    LibraryLoanCreate, LibraryLoanOut, LibraryLoanUpdate,
    NoticeCreate, NoticeOut, NoticeUpdate,
    ParentTeacherAppointmentCreate, ParentTeacherAppointmentOut, ParentTeacherAppointmentUpdate,
    PayrollRunCreate, PayrollRunOut, PayrollRunUpdate,
    PayslipOut, PayslipUpdate,
    SalaryStructureCreate, SalaryStructureOut, SalaryStructureUpdate,
    StudentTransportAssignmentCreate, StudentTransportAssignmentOut, StudentTransportAssignmentUpdate,
    TimetableEntryCreate, TimetableEntryOut, TimetableEntryUpdate,
    TransportRouteCreate, TransportRouteOut, TransportRouteUpdate,
    TransportStopCreate, TransportStopOut, TransportStopUpdate,
    TransportVehicleCreate, TransportVehicleOut, TransportVehicleUpdate,
)
from app.config import get_settings
from app.core.audit import log_action
from app.core.crud_base import check_roles, resolve_school_id, tenant_router, validate_related_objects
from app.core.deps import AuthenticatedUser, get_current_user, get_current_user_optional, get_db_session
from app.core.errors import ApiError
from app.core.models import StudentParentNotification
from app.core.pagination import Page, PageParams, paginate
from app.core.roles import ADMIN_ONLY, ALL_SCHOOL_ROLES, Role
from app.core.security.rate_limit import shared_ip_rate_limit
from app.core.student_parent_alerts import notify_student_parent_group
from app.schools.models import School
from app.students.models import Student
from app.teachers.models import Teacher

ADMINS = {Role.SUPER_ADMIN.value, Role.SCHOOL_ADMIN.value}
TEACHING_ROLES = [Role.SCHOOL_ADMIN, Role.TEACHER]


async def _name(db: AsyncSession, user_id: uuid.UUID | None) -> str:
    if not user_id:
        return ""
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        return ""
    return f"{user.first_name} {user.last_name}".strip() or user.email


async def _student_of(db: AsyncSession, user_id: uuid.UUID) -> Student | None:
    return (await db.execute(select(Student).where(Student.user_id == user_id))).scalar_one_or_none()


async def _teacher_classroom_ids(db: AsyncSession, teacher_id: uuid.UUID):
    return (await db.execute(
        select(ClassRoom.id).where(or_(
            ClassRoom.class_teacher_id == teacher_id,
            ClassRoom.id.in_(select(TeachingAssignment.classroom_id).where(TeachingAssignment.teacher_id == teacher_id)),
        ))
    )).scalars().all()


# ================================================================== Notice

async def _scope_notice(stmt: Select, current: AuthenticatedUser, db: AsyncSession) -> Select:
    if current.user.role in ADMINS or current.user.role == Role.SUPER_ADMIN.value:
        return stmt
    today = date.today()
    stmt = stmt.where(Notice.publish_on <= today, or_(Notice.expires_on.is_(None), Notice.expires_on >= today))
    if current.user.role == Role.STUDENT.value:
        student = await _student_of(db, current.user.id)
        level = student.class_level if student else ""
        return stmt.where(Notice.audience.in_(["all", "students"]), or_(Notice.class_level == "", Notice.class_level == level))
    if current.user.role == Role.TEACHER.value:
        return stmt.where(Notice.audience.in_(["all", "teachers", "staff"]))
    return stmt.where(Notice.audience.in_(["all", "staff"]))


async def _notify_notice(db: AsyncSession, notice: Notice) -> None:
    today = date.today()
    if notice.audience not in ("all", "students") or notice.publish_on > today:
        return
    if notice.expires_on and notice.expires_on < today:
        return
    student_ids = (await db.execute(
        select(Student.id).where(Student.school_id == notice.school_id, Student.is_active.is_(True))
        .where(Student.class_level == notice.class_level if notice.class_level else True)
    )).scalars().all()
    body = notice.body.strip() or f"A new {notice.category} has been published."
    await notify_student_parent_group(
        db, school_id=notice.school_id, student_ids=student_ids, event_key=f"notice:{notice.id}",
        kind="notice", title=notice.title, body=body,
    )


NOTICE_WRITE_ROLES = [Role.SCHOOL_ADMIN, Role.EXAM_CONTROLLER]

notice_router = tenant_router(
    prefix="/notices", tag="notices", model=Notice,
    read_schema=NoticeOut, create_schema=NoticeCreate, update_schema=NoticeUpdate,
    read_roles=ALL_SCHOOL_ROLES, write_roles=NOTICE_WRITE_ROLES,
    order_by=(Notice.is_pinned.desc(), Notice.publish_on.desc(), Notice.created_at.desc()),
    queryset_scope=_scope_notice,
    enable_create=False, enable_update=False, enable_destroy=False,
)


async def _get_notice_for_write(db: AsyncSession, current: AuthenticatedUser, notice_id: uuid.UUID) -> Notice:
    stmt = select(Notice).where(Notice.id == notice_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(Notice.school_id == current.user.school_id)
    notice = (await db.execute(stmt)).scalar_one_or_none()
    if notice is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if current.user.role == Role.EXAM_CONTROLLER.value and notice.published_by_id != current.user.id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You can only change notices you published.")
    return notice


@notice_router.post("/", response_model=NoticeOut, status_code=status.HTTP_201_CREATED)
async def create_notice(
    request: Request,
    body: NoticeCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, NOTICE_WRITE_ROLES)
    school_id = await resolve_school_id(current, db, body.school)
    notice = Notice(id=uuid.uuid4(), school_id=school_id, published_by_id=current.user.id, **body.model_dump(exclude={"school"}))
    db.add(notice)
    await db.flush()
    await _notify_notice(db, notice)
    await log_action(db, request, "create", user_id=current.user.id, model_name="Notice", object_id=notice.id, school_id=school_id)
    await db.refresh(notice)
    return notice


@notice_router.patch("/{notice_id}/", response_model=NoticeOut)
async def update_notice(
    request: Request,
    notice_id: uuid.UUID,
    body: NoticeUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, NOTICE_WRITE_ROLES)
    notice = await _get_notice_for_write(db, current, notice_id)
    data = body.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(notice, field, value)
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="Notice", object_id=notice.id, school_id=notice.school_id, changes={"fields": sorted(data.keys())})
    await db.refresh(notice)
    return notice


@notice_router.delete("/{notice_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_notice(
    request: Request,
    notice_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, NOTICE_WRITE_ROLES)
    notice = await _get_notice_for_write(db, current, notice_id)
    object_id, school_id = notice.id, notice.school_id
    await db.delete(notice)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="Notice", object_id=object_id, school_id=school_id)


public_notice_router = APIRouter(tags=["public-notices"])


@public_notice_router.get("/public-notices/", dependencies=[Depends(shared_ip_rate_limit(scope="public_notices", limit=600, window_seconds=60))])
async def public_notices(db: AsyncSession = Depends(get_db_session)):
    """Port of PublicNoticesView — website homepage feed: admin-flagged-public
    school notices merged with STRE exam/notice teasers. AllowAny, no auth."""
    today = date.today()
    notices = (await db.execute(
        select(Notice, School).join(School, School.id == Notice.school_id).where(
            Notice.is_public.is_(True), School.is_active.is_(True), Notice.publish_on <= today,
            or_(Notice.expires_on.is_(None), Notice.expires_on >= today),
        ).order_by(Notice.is_pinned.desc(), Notice.publish_on.desc(), Notice.created_at.desc()).limit(12)
    )).all()
    data = [
        {
            "id": str(notice.id), "title": notice.title, "body": notice.body[:400], "category": notice.category,
            "event_date": notice.event_date, "end_date": notice.end_date, "publish_on": notice.publish_on,
            "is_pinned": notice.is_pinned, "school": school.name,
            "attachment_url": f"/api/v1/notice-files/{notice.id}/" if notice.attachment else None,
        }
        for notice, school in notices
    ]

    stre = None
    stre_result = None
    stre_notices: list[dict] = []
    try:
        from app.stre.models import StreExam
        from app.stre.placeholders import exam_values, fill
        from app.stre.public_router import _active_stre_notices, _current_exam, _notice_exam

        exam = await _current_exam(db)
        if exam:
            stre = {"title": exam.title, "code": exam.code, "exam_date": exam.exam_date, "exam_date_note": exam.exam_date_note, "last_date": exam.last_date, "fee": exam.fee}
        declared = (await db.execute(
            select(StreExam).where(StreExam.results_published.is_(True)).order_by(StreExam.results_published_at.desc())
        )).scalars().first()
        stre_result = declared.title if declared else None
        values = exam_values(await _notice_exam(db))
        stre_notices = [
            {
                "id": str(n.id), "title": fill(n.title, values), "body": fill(n.body, values)[:400], "is_pinned": n.is_pinned, "publish_on": n.publish_on,
                "attachment_url": f"/api/v1/stre/notice-files/{n.id}/" if n.attachment else None,
            }
            for n in (await _active_stre_notices(db))[:8]
        ]
    except Exception:  # noqa: BLE001 — STRE module optional, matches Django's try/except
        stre = stre_result = None
        stre_notices = []

    return {"notices": data, "stre": stre, "stre_result": stre_result, "stre_notices": stre_notices}


@public_notice_router.get("/notice-files/{notice_id}/", dependencies=[Depends(shared_ip_rate_limit(scope="anon", limit=60, window_seconds=60))])
async def notice_file(
    notice_id: uuid.UUID,
    download: str = "",
    current: AuthenticatedUser | None = Depends(get_current_user_optional),
    db: AsyncSession = Depends(get_db_session),
):
    """Port of NoticeFileView — public if the notice is public, else the same
    school's logged-in users (or super_admin). AllowAny auth, 404 either way."""
    notice = (await db.execute(select(Notice).where(Notice.id == notice_id))).scalar_one_or_none()
    if notice is None or not notice.attachment:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    allowed = notice.is_public or (
        current is not None and (current.user.role == Role.SUPER_ADMIN.value or current.user.school_id == notice.school_id)
    )
    if not allowed:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    file_path = Path(get_settings().media_root) / notice.attachment
    if not file_path.is_file():
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    name = notice.attachment.rsplit("/", 1)[-1]
    return FileResponse(
        file_path, media_type="application/pdf", filename=name if download == "1" else None,
        headers={"Cache-Control": "private, max-age=300"},
    )


# ================================================================== ParentTeacherAppointment

async def _scope_appointment(stmt: Select, current: AuthenticatedUser, db: AsyncSession) -> Select:
    if current.user.role == Role.PARENT.value:
        return stmt.where(ParentTeacherAppointment.parent_id == current.user.id)
    if current.user.role == Role.TEACHER.value:
        return stmt.where(ParentTeacherAppointment.teacher_id == current.user.id)
    return stmt


appointment_router = tenant_router(
    prefix="/parent-teacher-appointments", tag="appointments", model=ParentTeacherAppointment,
    read_schema=ParentTeacherAppointmentOut, create_schema=ParentTeacherAppointmentCreate, update_schema=ParentTeacherAppointmentUpdate,
    read_roles=[Role.PARENT, Role.TEACHER, Role.SCHOOL_ADMIN], write_roles=[Role.SCHOOL_ADMIN, Role.TEACHER],
    order_by=ParentTeacherAppointment.starts_at,
    queryset_scope=_scope_appointment,
    enable_create=False, enable_update=False,  # custom create/update below (role-aware validation + notifications)
    enable_list=False, enable_retrieve=False,  # custom list/retrieve below (joins in parent/teacher names)
)


async def _serialize_appointments(db: AsyncSession, rows: list[ParentTeacherAppointment]) -> list[ParentTeacherAppointmentOut]:
    user_ids = {row.parent_id for row in rows} | {row.teacher_id for row in rows}
    names: dict[uuid.UUID, str] = {}
    if user_ids:
        users = (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars().all()
        names = {user.id: f"{user.first_name} {user.last_name}".strip() or user.email for user in users}
    out = []
    for row in rows:
        obj = ParentTeacherAppointmentOut.model_validate(row)
        obj.parent_name = names.get(row.parent_id, "")
        obj.teacher_name = names.get(row.teacher_id, "")
        out.append(obj)
    return out


@appointment_router.get("/", response_model=Page[ParentTeacherAppointmentOut])
async def list_appointments(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [Role.PARENT, Role.TEACHER, Role.SCHOOL_ADMIN])
    stmt = select(ParentTeacherAppointment)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(ParentTeacherAppointment.school_id == current.user.school_id)
    stmt = await _scope_appointment(stmt, current, db)
    stmt = stmt.order_by(ParentTeacherAppointment.starts_at)
    page = await paginate(db, stmt, params, request)
    page["results"] = await _serialize_appointments(db, page["results"])
    return page


@appointment_router.get("/{appointment_id}/", response_model=ParentTeacherAppointmentOut)
async def retrieve_appointment(
    appointment_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [Role.PARENT, Role.TEACHER, Role.SCHOOL_ADMIN])
    stmt = select(ParentTeacherAppointment).where(ParentTeacherAppointment.id == appointment_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(ParentTeacherAppointment.school_id == current.user.school_id)
    stmt = await _scope_appointment(stmt, current, db)
    appointment = (await db.execute(stmt)).scalar_one_or_none()
    if appointment is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return (await _serialize_appointments(db, [appointment]))[0]


@appointment_router.post("/", response_model=ParentTeacherAppointmentOut, status_code=status.HTTP_201_CREATED)
async def create_appointment(
    request: Request,
    body: ParentTeacherAppointmentCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [Role.PARENT, Role.SCHOOL_ADMIN])
    school_id = await resolve_school_id(current, db, body.school)
    teacher_user = (await db.execute(select(User).where(User.id == body.teacher))).scalar_one_or_none()
    if not teacher_user or teacher_user.role != Role.TEACHER.value or teacher_user.school_id != school_id:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"teacher": ["Select a teacher from your school."]})
    active_statuses = ("requested", "approved")
    clash = await db.scalar(select(ParentTeacherAppointment.id).where(
        ParentTeacherAppointment.school_id == school_id, ParentTeacherAppointment.teacher_id == body.teacher,
        ParentTeacherAppointment.status.in_(active_statuses),
        ParentTeacherAppointment.starts_at < body.ends_at, ParentTeacherAppointment.ends_at > body.starts_at,
    ))
    if clash:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"starts_at": ["This teacher already has an appointment in that time range."]})

    parent_id = current.user.id if current.user.role == Role.PARENT.value else None
    if parent_id is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"parent": ["A parent must be specified."]})
    appointment = ParentTeacherAppointment(
        id=uuid.uuid4(), school_id=school_id, parent_id=parent_id, teacher_id=body.teacher,
        starts_at=body.starts_at, ends_at=body.ends_at, mode=body.mode, note=body.note, status="requested",
    )
    db.add(appointment)
    await db.flush()
    # This notification targets the teacher directly, not a student/parent group,
    # so it writes StudentParentNotification itself rather than going through
    # notify_student_parent_group().
    db.add(StudentParentNotification(
        user_id=teacher_user.id, school_id=school_id, event_key=f"appointment:requested:{appointment.id}",
        kind="appointment", title="New parent–teacher appointment request",
        body=f"A parent requested a meeting for {body.starts_at:%d %b %Y %H:%M}.", href="/appointments",
    ))
    await log_action(db, request, "create", user_id=current.user.id, model_name="ParentTeacherAppointment", object_id=appointment.id, school_id=school_id)
    await db.refresh(appointment)
    return (await _serialize_appointments(db, [appointment]))[0]


@appointment_router.patch("/{appointment_id}/", response_model=ParentTeacherAppointmentOut)
async def update_appointment(
    request: Request,
    appointment_id: uuid.UUID,
    body: ParentTeacherAppointmentUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [Role.PARENT, Role.TEACHER, Role.SCHOOL_ADMIN])
    stmt = select(ParentTeacherAppointment).where(ParentTeacherAppointment.id == appointment_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(ParentTeacherAppointment.school_id == current.user.school_id)
    appointment = (await db.execute(stmt)).scalar_one_or_none()
    if appointment is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    if current.user.role == Role.TEACHER.value and appointment.teacher_id != current.user.id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You can only update your own appointments.")
    if current.user.role == Role.PARENT.value and appointment.parent_id != current.user.id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You can only update your own appointments.")

    data = body.model_dump(exclude_unset=True)
    if current.user.role == Role.PARENT.value:
        if set(data) - {"status"} or data.get("status") not in (None, "cancelled"):
            raise ApiError(status.HTTP_403_FORBIDDEN, "Parents can only cancel their appointment requests.")
    if current.user.role == Role.TEACHER.value:
        if set(data) - {"status", "response_note"}:
            raise ApiError(status.HTTP_403_FORBIDDEN, "Teachers can only review status and response notes.")
        if data.get("status") not in (None, "approved", "rejected"):
            raise ApiError(status.HTTP_403_FORBIDDEN, "Teachers can approve or reject requested appointments.")

    for field, value in data.items():
        setattr(appointment, field, value)
    await db.flush()
    if "status" in data:
        db.add(StudentParentNotification(
            user_id=appointment.parent_id, school_id=appointment.school_id,
            event_key=f"appointment:{appointment.status}:{appointment.id}", kind="appointment",
            title=f"Appointment {appointment.status}", body=f"Your parent–teacher appointment is {appointment.status}.",
            href="/appointments",
        ))
    await log_action(db, request, "update", user_id=current.user.id, model_name="ParentTeacherAppointment", object_id=appointment.id, school_id=appointment.school_id, changes={"fields": sorted(data.keys())})
    await db.refresh(appointment)
    return (await _serialize_appointments(db, [appointment]))[0]


# ================================================================== Library

library_book_router = tenant_router(
    prefix="/library-books", tag="library", model=LibraryBook,
    read_schema=LibraryBookOut, create_schema=LibraryBookCreate, update_schema=LibraryBookUpdate,
    read_roles=[Role.SCHOOL_ADMIN, Role.TEACHER, Role.STUDENT], write_roles=[Role.SCHOOL_ADMIN],
    order_by=LibraryBook.title,
)


async def _scope_loan(stmt: Select, current: AuthenticatedUser, db: AsyncSession) -> Select:
    if current.user.role == Role.STUDENT.value:
        student = await _student_of(db, current.user.id)
        return stmt.where(LibraryLoan.student_id == (student.id if student else None))
    return stmt


library_loan_router = tenant_router(
    prefix="/library-loans", tag="library", model=LibraryLoan,
    read_schema=LibraryLoanOut, create_schema=LibraryLoanCreate, update_schema=LibraryLoanUpdate,
    read_roles=[Role.SCHOOL_ADMIN, Role.TEACHER, Role.STUDENT], write_roles=[Role.SCHOOL_ADMIN, Role.TEACHER],
    related_object_models={"book": LibraryBook, "student": Student},
    order_by=LibraryLoan.issued_on.desc(),
    queryset_scope=_scope_loan,
    enable_create=False,  # custom create below (stock check + decrement)
)


@library_loan_router.post("/", response_model=LibraryLoanOut, status_code=status.HTTP_201_CREATED)
async def create_loan(
    request: Request,
    body: LibraryLoanCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [Role.SCHOOL_ADMIN, Role.TEACHER])
    school_id = await resolve_school_id(current, db, body.school)
    book = (await db.execute(select(LibraryBook).where(LibraryBook.id == body.book, LibraryBook.school_id == school_id).with_for_update())).scalar_one_or_none()
    if book is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"book": ["A valid choice for this school is required."]})
    if book.available_copies < 1:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"book": ["No available copies of this book."]})
    student_exists = await db.scalar(select(Student.id).where(Student.id == body.student, Student.school_id == school_id))
    if student_exists is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"student": ["A valid choice for this school is required."]})
    existing = await db.scalar(select(LibraryLoan.id).where(LibraryLoan.book_id == body.book, LibraryLoan.student_id == body.student, LibraryLoan.returned_on.is_(None)))
    if existing:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"student": ["This student already has this book."]})

    book.available_copies -= 1
    loan = LibraryLoan(
        id=uuid.uuid4(), school_id=school_id, book_id=body.book, student_id=body.student, issued_by_id=current.user.id,
        issued_on=body.issued_on, due_on=body.due_on, returned_on=None, fine_amount=0,
    )
    db.add(loan)
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="LibraryLoan", object_id=loan.id, school_id=school_id)
    await db.refresh(loan)
    return loan


@library_loan_router.post("/{loan_id}/return_book/", response_model=LibraryLoanOut)
async def return_book(
    request: Request,
    loan_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [Role.SCHOOL_ADMIN, Role.TEACHER])
    stmt = select(LibraryLoan).where(LibraryLoan.id == loan_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(LibraryLoan.school_id == current.user.school_id)
    loan = (await db.execute(stmt)).scalar_one_or_none()
    if loan is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if loan.returned_on:
        return loan
    today = date.today()
    late_days = max((today - loan.due_on).days, 0)
    loan.returned_on = today
    loan.fine_amount = late_days
    book = (await db.execute(select(LibraryBook).where(LibraryBook.id == loan.book_id).with_for_update())).scalar_one()
    book.available_copies += 1
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="LibraryLoan", object_id=loan.id, school_id=loan.school_id, changes={"returned_on": str(today)})
    await db.refresh(loan)
    return loan


# ================================================================== Transport

transport_vehicle_router = tenant_router(
    prefix="/transport-vehicles", tag="transport", model=TransportVehicle,
    read_schema=TransportVehicleOut, create_schema=TransportVehicleCreate, update_schema=TransportVehicleUpdate,
    read_roles=[Role.SCHOOL_ADMIN, Role.TEACHER, Role.PARENT, Role.STUDENT], write_roles=[Role.SCHOOL_ADMIN],
)

transport_route_router = tenant_router(
    prefix="/transport-routes", tag="transport", model=TransportRoute,
    read_schema=TransportRouteOut, create_schema=TransportRouteCreate, update_schema=TransportRouteUpdate,
    read_roles=[Role.SCHOOL_ADMIN, Role.TEACHER, Role.PARENT, Role.STUDENT], write_roles=[Role.SCHOOL_ADMIN],
    related_object_models={"vehicle": TransportVehicle},
)

transport_stop_router = tenant_router(
    prefix="/transport-stops", tag="transport", model=TransportStop,
    read_schema=TransportStopOut, create_schema=TransportStopCreate, update_schema=TransportStopUpdate,
    read_roles=[Role.SCHOOL_ADMIN], write_roles=[Role.SCHOOL_ADMIN],
    order_by=TransportStop.sequence,
    related_object_models={"route": TransportRoute},
)


async def _scope_transport_assignment(stmt: Select, current: AuthenticatedUser, db: AsyncSession) -> Select:
    if current.user.role == Role.STUDENT.value:
        student = await _student_of(db, current.user.id)
        return stmt.where(StudentTransportAssignment.student_id == (student.id if student else None))
    if current.user.role == Role.PARENT.value:
        from app.students.models import ParentStudentLink

        linked = select(ParentStudentLink.student_id).where(ParentStudentLink.parent_id == current.user.id, ParentStudentLink.is_active.is_(True))
        return stmt.where(StudentTransportAssignment.student_id.in_(linked))
    return stmt


async def _validate_transport_assignment(stmt_data: dict, school_id: uuid.UUID, db: AsyncSession) -> None:
    route_id = stmt_data.get("route")
    stop_id = stmt_data.get("stop")
    if route_id and stop_id:
        stop = (await db.execute(select(TransportStop).where(TransportStop.id == stop_id))).scalar_one_or_none()
        if stop and stop.route_id != route_id:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"stop": ["Stop must belong to the selected route."]})


transport_assignment_router = tenant_router(
    prefix="/transport-assignments", tag="transport", model=StudentTransportAssignment,
    read_schema=StudentTransportAssignmentOut, create_schema=StudentTransportAssignmentCreate, update_schema=StudentTransportAssignmentUpdate,
    read_roles=[Role.SCHOOL_ADMIN, Role.TEACHER, Role.PARENT, Role.STUDENT], write_roles=[Role.SCHOOL_ADMIN],
    queryset_scope=_scope_transport_assignment,
    related_object_models={"student": Student, "route": TransportRoute, "stop": TransportStop},
)


# ================================================================== Inventory

inventory_item_router = tenant_router(
    prefix="/inventory-items", tag="inventory", model=InventoryItem,
    read_schema=InventoryItemOut, create_schema=InventoryItemCreate, update_schema=InventoryItemUpdate,
    read_roles=[Role.SCHOOL_ADMIN, Role.TEACHER], write_roles=[Role.SCHOOL_ADMIN],
)

inventory_transaction_router = tenant_router(
    prefix="/inventory-transactions", tag="inventory", model=InventoryTransaction,
    read_schema=InventoryTransactionOut, create_schema=InventoryTransactionCreate, update_schema=InventoryTransactionUpdate,
    read_roles=[Role.SCHOOL_ADMIN, Role.TEACHER], write_roles=[Role.SCHOOL_ADMIN],
    related_object_models={"item": InventoryItem},
    enable_create=False,
)


@inventory_transaction_router.post("/", response_model=InventoryTransactionOut, status_code=status.HTTP_201_CREATED)
async def create_inventory_transaction(
    request: Request,
    body: InventoryTransactionCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [Role.SCHOOL_ADMIN])
    school_id = await resolve_school_id(current, db, body.school)
    item = (await db.execute(select(InventoryItem).where(InventoryItem.id == body.item, InventoryItem.school_id == school_id).with_for_update())).scalar_one_or_none()
    if item is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"item": ["A valid choice for this school is required."]})
    if body.kind == "in":
        item.quantity += body.quantity
    elif body.kind == "out":
        if body.quantity > item.quantity:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"quantity": ["Stock out cannot exceed available quantity."]})
        item.quantity -= body.quantity
    else:
        item.quantity = body.quantity

    transaction = InventoryTransaction(
        id=uuid.uuid4(), school_id=school_id, item_id=body.item, kind=body.kind, quantity=body.quantity,
        note=body.note, recorded_by_id=current.user.id, recorded_at=datetime.now(timezone.utc),
    )
    db.add(transaction)
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="InventoryTransaction", object_id=transaction.id, school_id=school_id)
    await db.refresh(transaction)
    return transaction


# ================================================================== Payroll

salary_structure_router = tenant_router(
    prefix="/salary-structures", tag="payroll", model=SalaryStructure,
    read_schema=SalaryStructureOut, create_schema=SalaryStructureCreate, update_schema=SalaryStructureUpdate,
    read_roles=[Role.SCHOOL_ADMIN], write_roles=[Role.SCHOOL_ADMIN],
    related_object_models={"employee": User},
)

payroll_run_router = tenant_router(
    prefix="/payroll-runs", tag="payroll", model=PayrollRun,
    read_schema=PayrollRunOut, create_schema=PayrollRunCreate, update_schema=PayrollRunUpdate,
    read_roles=[Role.SCHOOL_ADMIN], write_roles=[Role.SCHOOL_ADMIN],
    order_by=PayrollRun.month.desc(),
)


@payroll_run_router.post("/{run_id}/process/", response_model=PayrollRunOut)
async def process_payroll_run(
    request: Request,
    run_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [Role.SCHOOL_ADMIN])
    stmt = select(PayrollRun).where(PayrollRun.id == run_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(PayrollRun.school_id == current.user.school_id)
    run = (await db.execute(stmt)).scalar_one_or_none()
    if run is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if run.status != "draft":
        return run

    structures = (await db.execute(select(SalaryStructure).where(SalaryStructure.school_id == run.school_id, SalaryStructure.is_active.is_(True)))).scalars().all()
    for structure in structures:
        existing = (await db.execute(select(Payslip).where(Payslip.run_id == run.id, Payslip.employee_id == structure.employee_id))).scalar_one_or_none()
        net_pay = structure.monthly_basic + structure.allowances - structure.deductions
        if existing:
            existing.basic, existing.allowances, existing.deductions, existing.net_pay = structure.monthly_basic, structure.allowances, structure.deductions, net_pay
        else:
            db.add(Payslip(
                id=uuid.uuid4(), school_id=run.school_id, run_id=run.id, employee_id=structure.employee_id,
                basic=structure.monthly_basic, allowances=structure.allowances, deductions=structure.deductions, net_pay=net_pay,
            ))
    run.status = "processed"
    run.processed_at = datetime.now(timezone.utc)
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="PayrollRun", object_id=run.id, school_id=run.school_id, changes={"status": "processed"})
    await db.refresh(run)
    return run


payslip_router = tenant_router(
    prefix="/payslips", tag="payroll", model=Payslip,
    read_schema=PayslipOut, create_schema=None, update_schema=PayslipUpdate,
    read_roles=[Role.SCHOOL_ADMIN, Role.TEACHER], write_roles=[],
    related_object_models={"run": PayrollRun, "employee": User},
    enable_create=False,  # Django's PayslipSerializer marks net_pay read_only even on
    # create, but the column is non-nullable with no perform_create default — a direct
    # POST would fail there too (payslips are only ever created via process()).
)


# ================================================================== Timetable

async def _scope_timetable(stmt: Select, current: AuthenticatedUser, db: AsyncSession, mine: bool = False, classroom: uuid.UUID | None = None) -> Select:
    if current.user.role == Role.STUDENT.value:
        student = await _student_of(db, current.user.id)
        return stmt.where(TimetableEntry.classroom_id == student.classroom_id) if student and student.classroom_id else stmt.where(False)
    if current.user.role == Role.TEACHER.value:
        teacher = (await db.execute(select(Teacher).where(Teacher.user_id == current.user.id))).scalar_one_or_none()
        if teacher is None:
            return stmt.where(False)
        if mine:
            return stmt.where(TimetableEntry.teacher_id == teacher.id)
        if classroom:
            classroom_ids = await _teacher_classroom_ids(db, teacher.id)
            return stmt.where(TimetableEntry.classroom_id.in_(classroom_ids))
        classroom_ids = await _teacher_classroom_ids(db, teacher.id)
        return stmt.where(or_(TimetableEntry.teacher_id == teacher.id, TimetableEntry.classroom_id.in_(classroom_ids))).distinct()
    return stmt


async def _validate_timetable(data: dict, instance_id: uuid.UUID | None, school_id: uuid.UUID, db: AsyncSession) -> None:
    classroom_id, subject_id, teacher_id = data.get("classroom"), data.get("subject"), data.get("teacher")
    if classroom_id and subject_id:
        classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == classroom_id))).scalar_one_or_none()
        subject = (await db.execute(select(Subject).where(Subject.id == subject_id))).scalar_one_or_none()
        if classroom and subject and subject.course_id != classroom.course_id:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"subject": ["This subject does not belong to the classroom's course."]})
    start_time, end_time, day = data.get("start_time"), data.get("end_time"), data.get("day")
    if teacher_id and day and start_time and end_time:
        clash_stmt = select(TimetableEntry.id).where(
            TimetableEntry.teacher_id == teacher_id, TimetableEntry.day == day,
            TimetableEntry.start_time < end_time, TimetableEntry.end_time > start_time,
        )
        if instance_id:
            clash_stmt = clash_stmt.where(TimetableEntry.id != instance_id)
        if await db.scalar(clash_stmt):
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"teacher": ["This teacher already has a class at this time."]})


timetable_router = tenant_router(
    prefix="/timetable", tag="timetable", model=TimetableEntry,
    read_schema=TimetableEntryOut, create_schema=TimetableEntryCreate, update_schema=TimetableEntryUpdate,
    read_roles=ALL_SCHOOL_ROLES, write_roles=ADMIN_ONLY,
    order_by=(TimetableEntry.day, TimetableEntry.period),
    related_object_models={"classroom": ClassRoom, "subject": Subject},
    enable_create=False, enable_update=False,
)

TIMETABLE_RELATED_MODELS = {"classroom": ClassRoom, "subject": Subject, "teacher": Teacher}


@timetable_router.get("/", response_model=Page[TimetableEntryOut])
async def list_timetable(
    request: Request,
    mine: bool = False,
    classroom: uuid.UUID | None = None,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ALL_SCHOOL_ROLES)
    stmt = select(TimetableEntry)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(TimetableEntry.school_id == current.user.school_id)
    stmt = await _scope_timetable(stmt, current, db, mine=mine, classroom=classroom)
    return await paginate(db, stmt.order_by(TimetableEntry.day, TimetableEntry.period), params, request)


@timetable_router.post("/", response_model=TimetableEntryOut, status_code=status.HTTP_201_CREATED)
async def create_timetable_entry(
    request: Request,
    body: TimetableEntryCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    school_id = await resolve_school_id(current, db, body.school)
    data = body.model_dump(exclude={"school"})
    await validate_related_objects(db, school_id, data, TIMETABLE_RELATED_MODELS)
    await _validate_timetable(data, None, school_id, db)
    orm_data = dict(data)
    orm_data["classroom_id"] = orm_data.pop("classroom")
    orm_data["subject_id"] = orm_data.pop("subject")
    orm_data["teacher_id"] = orm_data.pop("teacher")
    entry = TimetableEntry(id=uuid.uuid4(), school_id=school_id, **orm_data)
    db.add(entry)
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="TimetableEntry", object_id=entry.id, school_id=school_id)
    await db.refresh(entry)
    return entry


@timetable_router.patch("/{entry_id}/", response_model=TimetableEntryOut)
async def update_timetable_entry(
    request: Request,
    entry_id: uuid.UUID,
    body: TimetableEntryUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    stmt = select(TimetableEntry).where(TimetableEntry.id == entry_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(TimetableEntry.school_id == current.user.school_id)
    entry = (await db.execute(stmt)).scalar_one_or_none()
    if entry is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    data = body.model_dump(exclude_unset=True)
    merged = {
        "classroom": data.get("classroom", entry.classroom_id), "subject": data.get("subject", entry.subject_id),
        "teacher": data.get("teacher", entry.teacher_id), "day": data.get("day", entry.day),
        "start_time": data.get("start_time", entry.start_time), "end_time": data.get("end_time", entry.end_time),
    }
    if merged["end_time"] <= merged["start_time"]:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"end_time": ["The end time must be after the start time."]})
    await validate_related_objects(db, entry.school_id, merged, TIMETABLE_RELATED_MODELS)
    await _validate_timetable(merged, entry.id, entry.school_id, db)
    orm_data = dict(data)
    if "classroom" in orm_data:
        orm_data["classroom_id"] = orm_data.pop("classroom")
    if "subject" in orm_data:
        orm_data["subject_id"] = orm_data.pop("subject")
    if "teacher" in orm_data:
        orm_data["teacher_id"] = orm_data.pop("teacher")
    for field, value in orm_data.items():
        setattr(entry, field, value)
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="TimetableEntry", object_id=entry.id, school_id=entry.school_id, changes={"fields": sorted(data.keys())})
    await db.refresh(entry)
    return entry


@timetable_router.delete("/{entry_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_timetable_entry(
    request: Request,
    entry_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    stmt = select(TimetableEntry).where(TimetableEntry.id == entry_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(TimetableEntry.school_id == current.user.school_id)
    entry = (await db.execute(stmt)).scalar_one_or_none()
    if entry is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    object_id, school_id = entry.id, entry.school_id
    await db.delete(entry)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="TimetableEntry", object_id=object_id, school_id=school_id)


# ================================================================== Homework

async def _scope_homework(stmt: Select, current: AuthenticatedUser, db: AsyncSession) -> Select:
    if current.user.role == Role.STUDENT.value:
        student = await _student_of(db, current.user.id)
        return stmt.where(Homework.classroom_id == student.classroom_id) if student and student.classroom_id else stmt.where(False)
    if current.user.role == Role.TEACHER.value:
        teacher = (await db.execute(select(Teacher).where(Teacher.user_id == current.user.id))).scalar_one_or_none()
        if teacher is None:
            return stmt.where(False)
        classroom_ids = await _teacher_classroom_ids(db, teacher.id)
        return stmt.where(Homework.classroom_id.in_(classroom_ids))
    return stmt


homework_router = tenant_router(
    prefix="/homework", tag="homework", model=Homework,
    read_schema=HomeworkOut, create_schema=HomeworkCreate, update_schema=HomeworkUpdate,
    read_roles=[Role.SCHOOL_ADMIN, Role.TEACHER, Role.STUDENT], write_roles=TEACHING_ROLES,
    order_by=(Homework.assigned_on.desc(), Homework.created_at.desc()),
    related_object_models={"classroom": ClassRoom, "subject": Subject},
    queryset_scope=_scope_homework,
    enable_create=False, enable_update=False, enable_destroy=False,
)


async def _check_teacher_owns_classroom(db: AsyncSession, current: AuthenticatedUser, classroom_id: uuid.UUID) -> None:
    if current.user.role != Role.TEACHER.value:
        return
    classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == classroom_id))).scalar_one_or_none()
    teacher = (await db.execute(select(Teacher).where(Teacher.user_id == current.user.id))).scalar_one_or_none()
    if not classroom or not teacher:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"classroom": ["You can only give homework to classes you teach."]})
    is_class_teacher = classroom.class_teacher_id == teacher.id
    has_assignment = bool(await db.scalar(select(TeachingAssignment.id).where(TeachingAssignment.classroom_id == classroom_id, TeachingAssignment.teacher_id == teacher.id)))
    if not (is_class_teacher or has_assignment):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"classroom": ["You can only give homework to classes you teach."]})


@homework_router.post("/", response_model=HomeworkOut, status_code=status.HTTP_201_CREATED)
async def create_homework(
    request: Request,
    body: HomeworkCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, TEACHING_ROLES)
    school_id = await resolve_school_id(current, db, body.school)
    await _check_teacher_owns_classroom(db, current, body.classroom)
    data = body.model_dump(exclude={"school"})
    await validate_related_objects(db, school_id, data, {"classroom": ClassRoom, "subject": Subject})
    classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == data["classroom"]))).scalar_one_or_none()
    subject = (await db.execute(select(Subject).where(Subject.id == data["subject"]))).scalar_one_or_none()
    if classroom and subject and subject.course_id != classroom.course_id:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"subject": ["This subject does not belong to the classroom's course."]})
    data["classroom_id"] = data.pop("classroom")
    data["subject_id"] = data.pop("subject")
    homework = Homework(id=uuid.uuid4(), school_id=school_id, assigned_by_id=current.user.id, **data)
    db.add(homework)
    await db.flush()
    if homework.assigned_on <= date.today():
        student_ids = (await db.execute(select(Student.id).where(Student.school_id == school_id, Student.classroom_id == homework.classroom_id, Student.is_active.is_(True)))).scalars().all()
        subject = (await db.execute(select(Subject).where(Subject.id == homework.subject_id))).scalar_one()
        await notify_student_parent_group(
            db, school_id=school_id, student_ids=student_ids, event_key=f"homework:{homework.id}", kind="homework",
            title="New homework assigned", body=f"{homework.title} · {subject.name} · due {homework.due_date:%d %b %Y}.",
        )
    await log_action(db, request, "create", user_id=current.user.id, model_name="Homework", object_id=homework.id, school_id=school_id)
    await db.refresh(homework)
    return homework


async def _get_homework_for_write(db: AsyncSession, current: AuthenticatedUser, homework_id: uuid.UUID) -> Homework:
    stmt = select(Homework).where(Homework.id == homework_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(Homework.school_id == current.user.school_id)
    homework = (await db.execute(stmt)).scalar_one_or_none()
    if homework is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if current.user.role == Role.TEACHER.value and homework.assigned_by_id != current.user.id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You can only change homework you assigned.")
    return homework


@homework_router.patch("/{homework_id}/", response_model=HomeworkOut)
async def update_homework(
    request: Request,
    homework_id: uuid.UUID,
    body: HomeworkUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, TEACHING_ROLES)
    homework = await _get_homework_for_write(db, current, homework_id)
    data = body.model_dump(exclude_unset=True)
    if "classroom" in data:
        await _check_teacher_owns_classroom(db, current, data["classroom"])
    if "classroom" in data or "subject" in data:
        await validate_related_objects(db, homework.school_id, data, {"classroom": ClassRoom, "subject": Subject})
        classroom_id = data.get("classroom", homework.classroom_id)
        subject_id = data.get("subject", homework.subject_id)
        classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == classroom_id))).scalar_one_or_none()
        subject = (await db.execute(select(Subject).where(Subject.id == subject_id))).scalar_one_or_none()
        if classroom and subject and subject.course_id != classroom.course_id:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"subject": ["This subject does not belong to the classroom's course."]})
    if "classroom" in data:
        data["classroom_id"] = data.pop("classroom")
    if "subject" in data:
        data["subject_id"] = data.pop("subject")
    for field, value in data.items():
        setattr(homework, field, value)
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="Homework", object_id=homework.id, school_id=homework.school_id, changes={"fields": sorted(data.keys())})
    await db.refresh(homework)
    return homework


@homework_router.delete("/{homework_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_homework(
    request: Request,
    homework_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, TEACHING_ROLES)
    homework = await _get_homework_for_write(db, current, homework_id)
    object_id, school_id = homework.id, homework.school_id
    await db.delete(homework)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="Homework", object_id=object_id, school_id=school_id)


# ================================================================== LeaveRequest

LEAVE_WRITE_ROLES = [Role.TEACHER, Role.STUDENT, Role.EXAM_CONTROLLER, Role.SCHOOL_ADMIN]


async def _scope_leave(stmt: Select, current: AuthenticatedUser, db: AsyncSession) -> Select:
    if current.user.role in ADMINS:
        return stmt
    if current.user.role == Role.TEACHER.value:
        return stmt.where(or_(
            LeaveRequest.applicant_id == current.user.id,
            LeaveRequest.student_id.in_(
                select(Student.id).join(ClassRoom, ClassRoom.id == Student.classroom_id).where(ClassRoom.class_teacher_id.in_(
                    select(Teacher.id).where(Teacher.user_id == current.user.id)
                ))
            ),
        )).distinct()
    return stmt.where(LeaveRequest.applicant_id == current.user.id)


leave_router = tenant_router(
    prefix="/leave-requests", tag="leave", model=LeaveRequest,
    read_schema=LeaveRequestOut, create_schema=LeaveRequestCreate, update_schema=LeaveRequestCreate,
    read_roles=ALL_SCHOOL_ROLES, write_roles=LEAVE_WRITE_ROLES,
    order_by=LeaveRequest.created_at.desc(),
    queryset_scope=_scope_leave,
    enable_create=False, enable_update=False,
)


@leave_router.post("/", response_model=LeaveRequestOut, status_code=status.HTTP_201_CREATED)
async def create_leave_request(
    request: Request,
    body: LeaveRequestCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, LEAVE_WRITE_ROLES)
    if current.user.role == Role.SUPER_ADMIN.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Platform administrators do not apply for leave.")
    school_id = await resolve_school_id(current, db, body.school)
    student = await _student_of(db, current.user.id) if current.user.role == Role.STUDENT.value else None
    leave = LeaveRequest(
        id=uuid.uuid4(), school_id=school_id, applicant_id=current.user.id, applicant_role=current.user.role,
        student_id=student.id if student else None, from_date=body.from_date, to_date=body.to_date,
        reason=body.reason, status="pending",
    )
    db.add(leave)
    await db.flush()
    await log_action(db, request, "create", user_id=current.user.id, model_name="LeaveRequest", object_id=leave.id, school_id=school_id)
    await db.refresh(leave)
    return leave


async def _get_leave_for_write(db: AsyncSession, current: AuthenticatedUser, leave_id: uuid.UUID) -> LeaveRequest:
    stmt = select(LeaveRequest).where(LeaveRequest.id == leave_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(LeaveRequest.school_id == current.user.school_id)
    leave = (await db.execute(stmt)).scalar_one_or_none()
    if leave is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return leave


@leave_router.patch("/{leave_id}/", response_model=LeaveRequestOut)
async def update_leave_request(
    request: Request,
    leave_id: uuid.UUID,
    body: LeaveRequestCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, LEAVE_WRITE_ROLES)
    leave = await _get_leave_for_write(db, current, leave_id)
    if leave.applicant_id != current.user.id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You can only change your own leave request.")
    if leave.status != "pending":
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A reviewed leave request cannot be changed.")
    leave.from_date, leave.to_date, leave.reason = body.from_date, body.to_date, body.reason
    await db.flush()
    await log_action(db, request, "update", user_id=current.user.id, model_name="LeaveRequest", object_id=leave.id, school_id=leave.school_id)
    await db.refresh(leave)
    return leave


@leave_router.delete("/{leave_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_leave_request(
    request: Request,
    leave_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, LEAVE_WRITE_ROLES)
    leave = await _get_leave_for_write(db, current, leave_id)
    if leave.applicant_id != current.user.id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You can only change your own leave request.")
    if leave.status != "pending":
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A reviewed leave request cannot be changed.")
    object_id, school_id = leave.id, leave.school_id
    await db.delete(leave)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="LeaveRequest", object_id=object_id, school_id=school_id)


async def _review_leave(db: AsyncSession, request: Request, current: AuthenticatedUser, leave_id: uuid.UUID, new_status: str, review_note: str) -> LeaveRequest:
    check_roles(current, TEACHING_ROLES)
    leave = await _get_leave_for_write(db, current, leave_id)
    if leave.applicant_id == current.user.id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You cannot review your own leave request.")
    if current.user.role == Role.TEACHER.value:
        allowed = False
        if leave.student_id:
            student = (await db.execute(select(Student).where(Student.id == leave.student_id))).scalar_one_or_none()
            if student and student.classroom_id:
                classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == student.classroom_id))).scalar_one_or_none()
                teacher = (await db.execute(select(Teacher).where(Teacher.user_id == current.user.id))).scalar_one_or_none()
                allowed = bool(classroom and teacher and classroom.class_teacher_id == teacher.id)
        if not allowed:
            raise ApiError(status.HTTP_403_FORBIDDEN, "Only the class teacher or an administrator can review this request.")
    if leave.status != "pending":
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This leave request has already been reviewed.")
    leave.status = new_status
    leave.reviewed_by_id = current.user.id
    leave.reviewed_at = datetime.now(timezone.utc)
    leave.review_note = review_note[:300]
    await db.flush()
    await log_action(db, request, f"leave_{new_status}", user_id=current.user.id, model_name="LeaveRequest", object_id=leave.id, school_id=leave.school_id)
    await db.refresh(leave)
    return leave


@leave_router.post("/{leave_id}/approve/", response_model=LeaveRequestOut)
async def approve_leave(
    request: Request, leave_id: uuid.UUID, body: LeaveReviewIn,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    return await _review_leave(db, request, current, leave_id, "approved", body.review_note)


@leave_router.post("/{leave_id}/reject/", response_model=LeaveRequestOut)
async def reject_leave(
    request: Request, leave_id: uuid.UUID, body: LeaveReviewIn,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    return await _review_leave(db, request, current, leave_id, "rejected", body.review_note)

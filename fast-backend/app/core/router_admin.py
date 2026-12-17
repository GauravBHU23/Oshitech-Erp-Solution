"""Port of backend/apps/core/views.py's AdminOverviewView, SecurityEventsView,
SecurityAlertsView, SecurityAlertAcknowledgeView, AuditLogViewSet."""
import hashlib
import uuid
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academics.models import AcademicYear, ClassRoom, Course
from app.accounts.models import RegistrationRequest, User
from app.attendance.models import Attendance
from app.campus.models import FeeInvoice, FeePayment
from app.core.csv_export import csv_download
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.models import AuditLog, SecurityAlertAcknowledgement, SecurityEvent
from app.core.pagination import PageParams, paginate
from app.core.roles import ADMIN_ONLY, Role
from app.core.schemas_admin import (
    AcademicsOut,
    AdminOverviewOut,
    AnalyticsOut,
    AttendanceAnalyticsOut,
    AuditLogListOut,
    AuditLogOut,
    FeesAnalyticsOut,
    RegistrationCountsOut,
    ResultsAnalyticsOut,
    SecurityAlertAcknowledgeIn,
    SecurityAlertAcknowledgeOut,
    SecurityAlertListOut,
    SecurityAlertOut,
    SecurityEventListOut,
    SecurityEventOut,
    StudentCountsOut,
    TeacherCountsOut,
)
from app.exams.models import AdmitCard, Exam, Result
from app.schools.models import School
from app.students.models import Student
from app.teachers.models import Teacher

router = APIRouter(tags=["admin"])

_SECURITY_EVENT_KINDS = {"login_failure", "account_locked", "mfa_failure"}


def _require_admin(current: AuthenticatedUser) -> None:
    if current.user.role == Role.SUPER_ADMIN.value:
        return
    if not current.user.school_id or current.user.role not in {r.value for r in ADMIN_ONLY}:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")


def _require_super_admin(current: AuthenticatedUser, message: str) -> None:
    if current.user.role != Role.SUPER_ADMIN.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, message)


@router.get("/admin-overview/", response_model=AdminOverviewOut)
async def admin_overview(
    request: Request, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    school_id: uuid.UUID | None = current.user.school_id
    if current.user.role == Role.SUPER_ADMIN.value:
        raw = request.query_params.get("school_id")
        school_id = uuid.UUID(raw) if raw else None

    def scope(stmt):
        return stmt.where(Student.school_id == school_id) if school_id else stmt

    if school_id:
        school_count = 1
    else:
        school_count = (await db.execute(select(func.count()).select_from(School).where(School.is_active.is_(True)))).scalar_one()

    def school_filter(column):
        return (column == school_id) if school_id else True

    student_counts_row = (
        await db.execute(
            select(
                func.count(),
                func.count().filter(Student.is_active.is_(True)),
                func.count().filter(Student.is_active.is_(False)),
                func.count().filter(Student.gender == "M"),
                func.count().filter(Student.gender == "F"),
                func.count().filter(Student.gender == "O"),
                func.count().filter(Student.gender == ""),
            ).where(school_filter(Student.school_id))
        )
    ).first()
    teacher_counts_row = (
        await db.execute(
            select(
                func.count(), func.count().filter(Teacher.is_active.is_(True)), func.count().filter(Teacher.is_active.is_(False)),
            ).where(school_filter(Teacher.school_id))
        )
    ).first()
    registration_counts_row = (
        await db.execute(
            select(
                func.count().filter(RegistrationRequest.role == "student"), func.count().filter(RegistrationRequest.role == "teacher"), func.count(),
            ).where(school_filter(RegistrationRequest.school_id), RegistrationRequest.status == "pending")
        )
    ).first()

    since = date.today() - timedelta(days=30)
    attendance_row = (
        await db.execute(
            select(
                func.count(), func.count().filter(Attendance.status.in_(["present", "late"])), func.count().filter(Attendance.status == "absent"),
            ).where(school_filter(Attendance.school_id), Attendance.date >= since)
        )
    ).first()

    fee_row = (
        await db.execute(
            select(func.coalesce(func.sum(FeeInvoice.amount), 0), func.count())
            .where(school_filter(FeeInvoice.school_id))
        )
    ).first()
    collected = (
        await db.execute(
            select(func.coalesce(func.sum(FeePayment.amount), 0))
            .select_from(FeePayment).join(FeeInvoice, FeeInvoice.id == FeePayment.invoice_id)
            .where(school_filter(FeeInvoice.school_id))
        )
    ).scalar_one()

    result_average = (
        await db.execute(
            select(func.avg(Result.marks_obtained)).where(
                school_filter(Result.school_id), Result.is_absent.is_(False), Result.marks_obtained.is_not(None),
            )
        )
    ).scalar_one()

    academic_years = (await db.execute(select(func.count()).select_from(AcademicYear).where(school_filter(AcademicYear.school_id)))).scalar_one()
    courses = (await db.execute(select(func.count()).select_from(Course).where(school_filter(Course.school_id)))).scalar_one()
    classrooms = (await db.execute(select(func.count()).select_from(ClassRoom).where(school_filter(ClassRoom.school_id)))).scalar_one()
    exams = (await db.execute(select(func.count()).select_from(Exam).where(school_filter(Exam.school_id)))).scalar_one()
    admit_cards = (
        await db.execute(select(func.count()).select_from(AdmitCard).where(school_filter(AdmitCard.school_id), AdmitCard.is_revoked.is_(False)))
    ).scalar_one()
    published_results = (
        await db.execute(
            select(func.count()).select_from(Result).join(Exam, Exam.id == Result.exam_id)
            .where(school_filter(Result.school_id), Exam.results_published.is_(True))
        )
    ).scalar_one()

    attendance_total = attendance_row[0] or 0
    attendance_present = attendance_row[1] or 0
    return AdminOverviewOut(
        school_count=school_count,
        students=StudentCountsOut(
            total=student_counts_row[0], active=student_counts_row[1], inactive=student_counts_row[2],
            boys=student_counts_row[3], girls=student_counts_row[4], other=student_counts_row[5], unspecified=student_counts_row[6],
        ),
        teachers=TeacherCountsOut(total=teacher_counts_row[0], active=teacher_counts_row[1], inactive=teacher_counts_row[2]),
        pending_registrations=RegistrationCountsOut(
            students=registration_counts_row[0], teachers=registration_counts_row[1], total=registration_counts_row[2],
        ),
        academics=AcademicsOut(
            academic_years=academic_years, courses=courses, classrooms=classrooms, exams=exams,
            admit_cards=admit_cards, published_results=published_results,
        ),
        analytics=AnalyticsOut(
            attendance_last_30_days=AttendanceAnalyticsOut(
                records=attendance_total, present=attendance_present, absent=attendance_row[2] or 0,
                rate=round(attendance_present * 100 / attendance_total, 1) if attendance_total else 0,
            ),
            fees=FeesAnalyticsOut(invoiced=str(fee_row[0]), collected=str(collected), invoice_count=fee_row[1]),
            results=ResultsAnalyticsOut(average_marks=round(float(result_average), 2) if result_average is not None else None),
        ),
    )


@router.get("/security-events/", response_model=SecurityEventListOut)
async def list_security_events(
    kind: str = "", email: str = "", current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_super_admin(current, "Only Super Admin can view security events.")
    stmt = select(SecurityEvent).order_by(SecurityEvent.created_at.desc())
    kind = kind.strip()
    email = email.strip().lower()
    if kind in _SECURITY_EVENT_KINDS:
        stmt = stmt.where(SecurityEvent.kind == kind)
    if email:
        stmt = stmt.where(SecurityEvent.email.ilike(f"%{email[:254]}%"))
    rows = (await db.execute(stmt.limit(200))).scalars().all()
    results = [
        SecurityEventOut(
            id=str(e.id), created_at=e.created_at.isoformat(), kind=e.kind, email=e.email,
            user_id=str(e.user_id) if e.user_id else None, school_id=str(e.school_id) if e.school_id else None,
            ip_address=str(e.ip_address) if e.ip_address else None, details=e.details,
        )
        for e in rows
    ]
    return SecurityEventListOut(count=len(results), next=None, previous=None, results=results)


@router.get("/security-events/alerts/", response_model=SecurityAlertListOut)
async def list_security_alerts(current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_super_admin(current, "Only Super Admin can view security alerts.")
    since = datetime.now(timezone.utc) - timedelta(minutes=15)
    grouped = (
        await db.execute(
            select(SecurityEvent.email, SecurityEvent.ip_address, func.count().label("attempts"))
            .where(SecurityEvent.created_at >= since, SecurityEvent.kind.in_(["login_failure", "mfa_failure"]))
            .group_by(SecurityEvent.email, SecurityEvent.ip_address)
            .having(func.count() >= 5)
            .order_by(func.count().desc())
            .limit(100)
        )
    ).all()
    results = []
    for email, ip_address, attempts in grouped:
        ip_str = str(ip_address) if ip_address else None
        fingerprint = hashlib.sha256(f"{email}|{ip_str}".encode()).hexdigest()
        ack = (
            await db.execute(select(SecurityAlertAcknowledgement).where(SecurityAlertAcknowledgement.fingerprint == fingerprint))
        ).scalar_one_or_none()
        results.append(SecurityAlertOut(
            fingerprint=fingerprint, email=email, ip_address=ip_str, attempts=int(attempts),
            severity="critical" if attempts >= 10 else "high", window_minutes=15,
            acknowledged=ack is not None, acknowledged_at=ack.acknowledged_at.isoformat() if ack else None,
            acknowledgement_note=ack.note if ack else "",
        ))
    return SecurityAlertListOut(count=len(results), next=None, previous=None, results=results)


@router.post("/security-events/alerts/{fingerprint}/acknowledge/", response_model=SecurityAlertAcknowledgeOut)
async def acknowledge_security_alert(
    fingerprint: str, body: SecurityAlertAcknowledgeIn,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_super_admin(current, "Only Super Admin can acknowledge security alerts.")
    note = body.note.strip()[:500]
    fingerprint = fingerprint.lower()
    if len(fingerprint) != 64 or any(ch not in "0123456789abcdef" for ch in fingerprint):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"fingerprint": ["Invalid alert fingerprint."]})

    ack = (await db.execute(select(SecurityAlertAcknowledgement).where(SecurityAlertAcknowledgement.fingerprint == fingerprint))).scalar_one_or_none()
    if ack is None:
        ack = SecurityAlertAcknowledgement(fingerprint=fingerprint, acknowledged_by_id=current.user.id, note=note)
        db.add(ack)
    else:
        ack.acknowledged_by_id = current.user.id
        ack.note = note
    await db.commit()
    return SecurityAlertAcknowledgeOut(fingerprint=ack.fingerprint, acknowledged=True, note=ack.note)


# ---------------------------------------------------------------- audit log


def _audit_scope(current: AuthenticatedUser):
    stmt = select(AuditLog)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(AuditLog.school_id == current.user.school_id)
    return stmt


def _apply_audit_filters(stmt, action: str, model: str, object_id: str, school: str | None, search: str, from_date: date | None, to_date: date | None):
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if model:
        stmt = stmt.where(AuditLog.model == model)
    if object_id:
        stmt = stmt.where(AuditLog.object_id == object_id)
    if school:
        stmt = stmt.where(AuditLog.school_id == school)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.join(User, User.id == AuditLog.user_id, isouter=True).where(
            (User.email.ilike(pattern)) | (User.first_name.ilike(pattern)) | (User.last_name.ilike(pattern))
            | (AuditLog.model.ilike(pattern)) | (AuditLog.action.ilike(pattern)) | (AuditLog.ip_address.cast(str).ilike(pattern))
        )
    if from_date:
        stmt = stmt.where(cast(AuditLog.created_at, Date) >= from_date)
    if to_date:
        stmt = stmt.where(cast(AuditLog.created_at, Date) <= to_date)
    return stmt


async def _audit_row_out(db: AsyncSession, row: AuditLog) -> AuditLogOut:
    user_email, user_name, user_role, school_name = None, "", "", ""
    if row.user_id:
        user = (await db.execute(select(User).where(User.id == row.user_id))).scalar_one_or_none()
        if user:
            user_email = user.email
            user_name = f"{user.first_name} {user.last_name}".strip()
            user_role = user.role
    if row.school_id:
        school = (await db.execute(select(School.name).where(School.id == row.school_id))).scalar_one_or_none()
        school_name = school or ""
    return AuditLogOut(
        id=row.id, created_at=row.created_at, user_email=user_email, user_name=user_name, user_role=user_role,
        school_name=school_name, action=row.action, model=row.model, object_id=row.object_id, changes=row.changes,
        ip_address=str(row.ip_address) if row.ip_address else None,
    )


@router.get("/audit-logs/", response_model=AuditLogListOut)
async def list_audit_logs(
    request: Request, params: PageParams = Depends(),
    action: str = "", model: str = "", object_id: str = "", school: str | None = None, search: str = "",
    from_: str | None = None, to: str | None = None,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    from_date = date.fromisoformat(from_) if from_ else None
    to_date = date.fromisoformat(to) if to else None
    stmt = _apply_audit_filters(_audit_scope(current), action, model, object_id, school, search, from_date, to_date).order_by(AuditLog.created_at.desc())
    page = await paginate(db, stmt, params, request)
    results = [await _audit_row_out(db, row) for row in page["results"]]
    return AuditLogListOut(count=page["count"], next=page["next"], previous=page["previous"], results=results)


@router.get("/audit-logs/export/")
async def export_audit_logs(
    action: str = "", model: str = "", object_id: str = "", school: str | None = None, search: str = "",
    from_: str | None = None, to: str | None = None,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin(current)
    from_date = date.fromisoformat(from_) if from_ else None
    to_date = date.fromisoformat(to) if to else None
    stmt = _apply_audit_filters(_audit_scope(current), action, model, object_id, school, search, from_date, to_date).order_by(AuditLog.created_at.desc()).limit(5000)
    rows = (await db.execute(stmt)).scalars().all()

    user_ids = {row.user_id for row in rows if row.user_id}
    emails: dict[uuid.UUID, str] = {}
    if user_ids:
        user_rows = (await db.execute(select(User.id, User.email).where(User.id.in_(user_ids)))).all()
        emails = {uid: email for uid, email in user_rows}

    def iter_rows():
        for row in rows:
            yield [row.created_at.isoformat(), emails.get(row.user_id, ""), row.action, row.model, str(row.object_id), str(row.ip_address) if row.ip_address is not None else ""]

    return csv_download("oshitech-audit-log.csv", ["when", "user", "action", "model", "object_id", "ip"], iter_rows())


@router.get("/audit-logs/{log_id}/", response_model=AuditLogOut)
async def retrieve_audit_log(log_id: int, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin(current)
    row = (await db.execute(_audit_scope(current).where(AuditLog.id == log_id))).scalar_one_or_none()
    if row is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return await _audit_row_out(db, row)

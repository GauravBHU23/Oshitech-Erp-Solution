"""Business logic shared across student/teacher/ID-card routes — direct port of
apps/students/models.py's module-level helpers (issue_id_card/valid_until_for/
default_valid_until) and apps/students/views.py's teacher_student_filter."""
import secrets
import uuid
from datetime import date, timedelta

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academics.models import AcademicYear, ClassRoom, TeachingAssignment
from app.students.models import IDCard


def _new_card_code() -> str:
    return secrets.token_hex(6).upper()


def default_valid_until() -> date:
    return date.today() + timedelta(days=365)


async def valid_until_for(db: AsyncSession, school_id: uuid.UUID) -> date:
    """Current academic year ke end tak valid; warna aaj se 1 saal."""
    today = date.today()
    year = (await db.execute(
        select(AcademicYear)
        .where(AcademicYear.school_id == school_id, AcademicYear.is_current.is_(True), AcademicYear.end_date >= today)
        .order_by(AcademicYear.end_date.desc())
    )).scalars().first()
    return year.end_date if year else default_valid_until()


async def issue_id_card(db: AsyncSession, *, school_id: uuid.UUID, student_id: uuid.UUID | None = None, teacher_id: uuid.UUID | None = None) -> IDCard:
    """Idempotent: profile ke liye card na ho to naya issue karta hai. Caller must
    commit (or let a later log_action()/commit in the same request do it) —
    this only flushes, matching the create-routes' existing transaction pattern."""
    holder_type = "student" if student_id else "teacher"
    filter_column = IDCard.student_id if student_id else IDCard.teacher_id
    holder_id = student_id or teacher_id
    existing = (await db.execute(select(IDCard).where(filter_column == holder_id))).scalar_one_or_none()
    if existing is not None:
        return existing
    card = IDCard(
        id=uuid.uuid4(), school_id=school_id, holder_type=holder_type,
        student_id=student_id, teacher_id=teacher_id, code=_new_card_code(),
        issued_on=date.today(), valid_until=await valid_until_for(db, school_id), is_revoked=False,
    )
    db.add(card)
    await db.flush()
    return card


def teacher_student_filter(teacher_id: uuid.UUID):
    """Matches Q(classroom__class_teacher__user=user) | Q(classroom__assignments__teacher__user=user)
    — students in a classroom this teacher either leads or teaches a subject in.
    Returns a subquery of Student.id to use with `.where(Student.id.in_(...))`."""
    from app.students.models import Student

    return (
        select(Student.id)
        .join(ClassRoom, ClassRoom.id == Student.classroom_id)
        .where(or_(
            ClassRoom.class_teacher_id == teacher_id,
            ClassRoom.id.in_(select(TeachingAssignment.classroom_id).where(TeachingAssignment.teacher_id == teacher_id)),
        ))
    )

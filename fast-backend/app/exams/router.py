"""Port of apps/exams/views.py. Custom routes throughout (not tenant_router())
because every viewset here has non-trivial role-dependent queryset scoping
(student/teacher/parent each see a different slice) that the generic factory
doesn't model, plus several cross-field validations and two bespoke actions
(generate-admit-cards, publish/unlock-results) with side effects beyond a
plain field update.

publish_results also calls notify_student_parent_group() to alert students/
parents, matching Django's publish_results."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.academics.models import ClassRoom, Course, Subject, TeachingAssignment
from app.accounts.models import User
from app.core.audit import log_action
from app.core.crud_base import check_roles, resolve_school_id
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.pagination import Page, PageParams, paginate
from app.core.roles import ADMIN_ONLY, ALL_SCHOOL_ROLES, EXAM_STAFF, STAFF_ROLES, Role
from app.core.security.rate_limit import shared_ip_rate_limit
from app.core.student_parent_alerts import notify_student_parent_group
from app.exams.models import AdmitCard, Exam, ExamSchedule, Result
from app.exams.schemas import (
    AdmitCardOut,
    AdmitCardVerifyOut,
    BulkResultIn,
    ExamCreate,
    ExamOut,
    ExamScheduleCreate,
    ExamScheduleOut,
    ExamScheduleUpdate,
    ExamUpdate,
    ResultCreate,
    ResultOut,
    ResultUpdate,
)
from app.schools.models import School
from app.students.models import ParentStudentLink, Student

router = APIRouter(tags=["exams"])

READ_ROLES_WITH_PARENT = {*[r.value for r in ALL_SCHOOL_ROLES], Role.PARENT.value}
WRITE_ROLES = {r.value for r in EXAM_STAFF}
STAFF_WRITE_ROLES = {r.value for r in STAFF_ROLES}


# ---------- Shared parent/teacher scoping helpers ----------

async def _linked_parent_student_ids(db: AsyncSession, user: User) -> list[uuid.UUID]:
    stmt = (
        select(ParentStudentLink.student_id)
        .join(Student, Student.id == ParentStudentLink.student_id)
        .join(User, User.id == Student.user_id)
        .where(
            ParentStudentLink.parent_id == user.id,
            ParentStudentLink.school_id == user.school_id,
            ParentStudentLink.is_active.is_(True),
            Student.is_active.is_(True),
            User.is_active.is_(True),
        )
    )
    return list((await db.execute(stmt)).scalars().all())


async def _parent_course_year_pairs(db: AsyncSession, user: User) -> list[tuple[uuid.UUID, uuid.UUID]]:
    student_ids = await _linked_parent_student_ids(db, user)
    if not student_ids:
        return []
    stmt = (
        select(ClassRoom.course_id, ClassRoom.academic_year_id)
        .join(Student, Student.classroom_id == ClassRoom.id)
        .where(Student.id.in_(student_ids), Student.classroom_id.isnot(None))
        .distinct()
    )
    return [(row.course_id, row.academic_year_id) for row in (await db.execute(stmt)).all()]


async def _own_student(db: AsyncSession, user: User) -> Student | None:
    stmt = select(Student).where(Student.user_id == user.id, Student.is_active.is_(True))
    return (await db.execute(stmt)).scalar_one_or_none()


# ---------- Exam ----------

def _exam_base_stmt(current: AuthenticatedUser):
    stmt = select(Exam)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(Exam.school_id == current.user.school_id)
    return stmt


async def _scope_exam_queryset(stmt, current: AuthenticatedUser, db: AsyncSession):
    role = current.user.role
    if role == Role.STUDENT.value:
        student = await _own_student(db, current.user)
        if not student or not student.classroom_id:
            return stmt.where(False)
        classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == student.classroom_id))).scalar_one_or_none()
        if classroom is None:
            return stmt.where(False)
        return stmt.where(
            Exam.status != "draft",
            Exam.course_id == classroom.course_id,
            Exam.academic_year_id == classroom.academic_year_id,
        )
    if role == Role.TEACHER.value:
        from app.teachers.models import Teacher

        taught_course_ids = (
            select(ClassRoom.course_id)
            .join(TeachingAssignment, TeachingAssignment.classroom_id == ClassRoom.id)
            .join(Teacher, Teacher.id == TeachingAssignment.teacher_id)
            .where(Teacher.user_id == current.user.id)
        )
        return stmt.where(Exam.course_id.in_(taught_course_ids)).distinct()
    if role == Role.PARENT.value:
        pairs = await _parent_course_year_pairs(db, current.user)
        if not pairs:
            return stmt.where(False)
        condition = or_(*[and_(Exam.course_id == c, Exam.academic_year_id == y) for c, y in pairs])
        return stmt.where(Exam.status != "draft", condition)
    return stmt


@router.get("/exams/", response_model=Page[ExamOut])
async def list_exams(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_exam_queryset(_exam_base_stmt(current), current, db)
    return await paginate(db, stmt.order_by(Exam.start_date.desc()), params, request)


@router.get("/exams/{exam_id}/", response_model=ExamOut)
async def retrieve_exam(
    exam_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_exam_queryset(_exam_base_stmt(current), current, db)
    exam = (await db.execute(stmt.where(Exam.id == exam_id))).scalar_one_or_none()
    if exam is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return exam


@router.post("/exams/", response_model=ExamOut, status_code=status.HTTP_201_CREATED)
async def create_exam(
    request: Request,
    body: ExamCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, EXAM_STAFF)
    school_id = await resolve_school_id(current, db, body.school)
    data = body.model_dump(exclude={"school"})
    data["course_id"] = data.pop("course")
    data["academic_year_id"] = data.pop("academic_year")
    exam = Exam(**data, school_id=school_id)
    db.add(exam)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.")
    await log_action(db, request, "create", user_id=current.user.id, model_name="Exam", object_id=exam.id, school_id=school_id)
    await db.refresh(exam)
    return exam


async def _get_exam_for_write(db: AsyncSession, current: AuthenticatedUser, exam_id: uuid.UUID) -> Exam:
    stmt = select(Exam).where(Exam.id == exam_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(Exam.school_id == current.user.school_id)
    exam = (await db.execute(stmt)).scalar_one_or_none()
    if exam is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return exam


@router.patch("/exams/{exam_id}/", response_model=ExamOut)
async def update_exam(
    request: Request,
    exam_id: uuid.UUID,
    body: ExamUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, EXAM_STAFF)
    exam = await _get_exam_for_write(db, current, exam_id)
    data = body.model_dump(exclude_unset=True)
    if "course" in data:
        data["course_id"] = data.pop("course")
    if "academic_year" in data:
        data["academic_year_id"] = data.pop("academic_year")
    start = data.get("start_date", exam.start_date)
    end = data.get("end_date", exam.end_date)
    if end < start:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": "The end date must be on or after the start date."})
    old = {f: str(getattr(exam, f, None)) for f in data}
    for field, value in data.items():
        setattr(exam, field, value)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.")
    new = {f: str(getattr(exam, f, None)) for f in data}
    await log_action(db, request, "update", user_id=current.user.id, model_name="Exam", object_id=exam.id, school_id=exam.school_id, changes={"old": old, "new": new})
    await db.refresh(exam)
    return exam


@router.delete("/exams/{exam_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_exam(
    request: Request,
    exam_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    exam = await _get_exam_for_write(db, current, exam_id)
    object_id, school_id = exam.id, exam.school_id
    await db.delete(exam)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="Exam", object_id=object_id, school_id=school_id)


@router.post("/exams/{exam_id}/generate-admit-cards/")
async def generate_admit_cards(
    request: Request,
    exam_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, EXAM_STAFF)
    exam = (await db.execute(select(Exam).where(Exam.id == exam_id).with_for_update())).scalar_one_or_none()
    if exam is None or (current.user.role != Role.SUPER_ADMIN.value and exam.school_id != current.user.school_id):
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    student_ids = list((await db.execute(
        select(Student.id).join(ClassRoom, ClassRoom.id == Student.classroom_id).where(
            Student.school_id == exam.school_id,
            Student.is_active.is_(True),
            ClassRoom.course_id == exam.course_id,
            ClassRoom.academic_year_id == exam.academic_year_id,
        )
    )).scalars().all())

    if student_ids:
        stmt = pg_insert(AdmitCard).values([
            {"id": uuid.uuid4(), "created_at": datetime.now(timezone.utc), "updated_at": datetime.now(timezone.utc),
             "school_id": exam.school_id, "exam_id": exam.id, "student_id": student_id, "code": _random_code(), "is_revoked": False}
            for student_id in student_ids
        ]).on_conflict_do_nothing(index_elements=["exam_id", "student_id"])
        result = await db.execute(stmt)
        created = result.rowcount or 0
    else:
        created = 0

    await log_action(db, request, "generate_admit_cards", user_id=current.user.id, model_name="Exam", object_id=exam.id, school_id=exam.school_id, changes={"created": created})
    return {"created": created, "total_students": len(student_ids)}


def _random_code() -> str:
    from app.exams.models import _new_code
    return _new_code()


@router.post("/exams/{exam_id}/publish-results/")
async def publish_results(
    request: Request,
    exam_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, EXAM_STAFF)
    exam = await _get_exam_for_write(db, current, exam_id)
    if exam.results_published:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Results have already been published.")
    exam.results_published = True
    exam.results_locked = True  # publish = lock
    await db.flush()
    student_ids = (await db.execute(select(Result.student_id).where(Result.exam_id == exam.id).distinct())).scalars().all()
    await notify_student_parent_group(
        db, school_id=exam.school_id, student_ids=student_ids, event_key=f"result:{exam.id}", kind="result",
        title="Exam result published", body=f"Results for {exam.name} have been published. Sign in to view them.",
    )
    await log_action(db, request, "publish_results", user_id=current.user.id, model_name="Exam", object_id=exam.id, school_id=exam.school_id)
    return {"detail": "Results published and locked."}


@router.post("/exams/{exam_id}/unlock-results/")
async def unlock_results(
    request: Request,
    exam_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    exam = await _get_exam_for_write(db, current, exam_id)
    exam.results_published = False
    exam.results_locked = False
    await db.flush()
    await log_action(db, request, "unlock_results", user_id=current.user.id, model_name="Exam", object_id=exam.id, school_id=exam.school_id)
    return {"detail": "Results unpublished and unlocked."}


# ---------- ExamSchedule ----------

def _schedule_base_stmt(current: AuthenticatedUser):
    stmt = select(ExamSchedule)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(ExamSchedule.school_id == current.user.school_id)
    return stmt


async def _scope_schedule_queryset(stmt, current: AuthenticatedUser, db: AsyncSession):
    role = current.user.role
    if role == Role.STUDENT.value:
        student = await _own_student(db, current.user)
        if not student or not student.classroom_id:
            return stmt.where(False)
        classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == student.classroom_id))).scalar_one_or_none()
        if classroom is None:
            return stmt.where(False)
        exam_ids = select(Exam.id).where(
            Exam.course_id == classroom.course_id, Exam.academic_year_id == classroom.academic_year_id, Exam.status != "draft",
        )
        return stmt.where(ExamSchedule.exam_id.in_(exam_ids))
    if role == Role.TEACHER.value:
        from app.teachers.models import Teacher

        taught_exam_ids = (
            select(Exam.id)
            .join(ClassRoom, ClassRoom.course_id == Exam.course_id)
            .join(TeachingAssignment, TeachingAssignment.classroom_id == ClassRoom.id)
            .join(Teacher, Teacher.id == TeachingAssignment.teacher_id)
            .where(Teacher.user_id == current.user.id)
        )
        return stmt.where(ExamSchedule.exam_id.in_(taught_exam_ids)).distinct()
    if role == Role.PARENT.value:
        pairs = await _parent_course_year_pairs(db, current.user)
        if not pairs:
            return stmt.where(False)
        exam_ids = select(Exam.id).where(
            Exam.status != "draft", or_(*[and_(Exam.course_id == c, Exam.academic_year_id == y) for c, y in pairs]),
        )
        return stmt.where(ExamSchedule.exam_id.in_(exam_ids))
    return stmt


@router.get("/schedules/", response_model=Page[ExamScheduleOut])
async def list_schedules(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_schedule_queryset(_schedule_base_stmt(current), current, db)
    return await paginate(db, stmt.order_by(ExamSchedule.date, ExamSchedule.start_time), params, request)


@router.get("/schedules/{schedule_id}/", response_model=ExamScheduleOut)
async def retrieve_schedule(
    schedule_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_schedule_queryset(_schedule_base_stmt(current), current, db)
    schedule = (await db.execute(stmt.where(ExamSchedule.id == schedule_id))).scalar_one_or_none()
    if schedule is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return schedule


async def _validate_schedule_body(db: AsyncSession, exam_id: uuid.UUID, subject_id: uuid.UUID | None, day, start_time, end_time, max_marks, pass_marks, school_id: uuid.UUID):
    if pass_marks is not None and max_marks is not None and pass_marks > max_marks:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Pass marks cannot exceed maximum marks.")
    if start_time is not None and end_time is not None and end_time <= start_time:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"end_time": ["The end time must be after the start time."]})
    exam = (await db.execute(select(Exam).where(Exam.id == exam_id, Exam.school_id == school_id))).scalar_one_or_none()
    if exam is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"exam": ["A valid choice for this school is required."]})
    if subject_id is not None:
        subject = (await db.execute(select(Subject).where(Subject.id == subject_id, Subject.school_id == school_id))).scalar_one_or_none()
        if subject is None:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"subject": ["A valid choice for this school is required."]})
        if subject.course_id != exam.course_id:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"subject": ["This subject does not belong to the exam's course."]})
    if day is not None and not (exam.start_date <= day <= exam.end_date):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"date": ["The paper date must fall within the exam's start and end dates."]})
    if exam.results_locked:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "The exam schedule cannot be changed while results are locked.")
    return exam


@router.post("/schedules/", response_model=ExamScheduleOut, status_code=status.HTTP_201_CREATED)
async def create_schedule(
    request: Request,
    body: ExamScheduleCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, EXAM_STAFF)
    school_id = await resolve_school_id(current, db, body.school)
    await _validate_schedule_body(db, body.exam, body.subject, body.date, body.start_time, body.end_time, body.max_marks, body.pass_marks, school_id)
    data = body.model_dump(exclude={"school"})
    data["exam_id"] = data.pop("exam")
    data["subject_id"] = data.pop("subject")
    schedule = ExamSchedule(**data, school_id=school_id)
    db.add(schedule)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.")
    await log_action(db, request, "create", user_id=current.user.id, model_name="ExamSchedule", object_id=schedule.id, school_id=school_id)
    await db.refresh(schedule)
    return schedule


async def _get_schedule_for_write(db: AsyncSession, current: AuthenticatedUser, schedule_id: uuid.UUID) -> ExamSchedule:
    stmt = select(ExamSchedule).where(ExamSchedule.id == schedule_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(ExamSchedule.school_id == current.user.school_id)
    schedule = (await db.execute(stmt)).scalar_one_or_none()
    if schedule is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return schedule


@router.patch("/schedules/{schedule_id}/", response_model=ExamScheduleOut)
async def update_schedule(
    request: Request,
    schedule_id: uuid.UUID,
    body: ExamScheduleUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, EXAM_STAFF)
    schedule = await _get_schedule_for_write(db, current, schedule_id)
    data = body.model_dump(exclude_unset=True)
    await _validate_schedule_body(
        db,
        data.get("exam", schedule.exam_id),
        data.get("subject", schedule.subject_id),
        data.get("date", schedule.date),
        data.get("start_time", schedule.start_time),
        data.get("end_time", schedule.end_time),
        data.get("max_marks", schedule.max_marks),
        data.get("pass_marks", schedule.pass_marks),
        schedule.school_id,
    )
    if "exam" in data:
        data["exam_id"] = data.pop("exam")
    if "subject" in data:
        data["subject_id"] = data.pop("subject")
    old = {f: str(getattr(schedule, f, None)) for f in data}
    for field, value in data.items():
        setattr(schedule, field, value)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.")
    new = {f: str(getattr(schedule, f, None)) for f in data}
    await log_action(db, request, "update", user_id=current.user.id, model_name="ExamSchedule", object_id=schedule.id, school_id=schedule.school_id, changes={"old": old, "new": new})
    await db.refresh(schedule)
    return schedule


@router.delete("/schedules/{schedule_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_schedule(
    request: Request,
    schedule_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    schedule = await _get_schedule_for_write(db, current, schedule_id)
    object_id, school_id = schedule.id, schedule.school_id
    await db.delete(schedule)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="ExamSchedule", object_id=object_id, school_id=school_id)


# ---------- AdmitCard (read + revoke only; created via generate-admit-cards) ----------

def _admit_card_out(card: AdmitCard, exam: Exam, student: Student, student_user: User, course: Course, school: School) -> dict:
    return {
        "id": card.id, "exam_id": card.exam_id, "exam_name": exam.name,
        "exam_start_date": exam.start_date, "exam_end_date": exam.end_date,
        "course_name": course.name, "academic_year_name": "", "school_name": school.name,
        "school_code": school.code, "school_address": school.address, "school_city": school.city,
        "school_state": school.state, "school_phone": school.phone,
        "student_id": card.student_id,
        "student_name": f"{student_user.first_name} {student_user.last_name}".strip(),
        "student_photo": f"/api/v1/auth/profile-photos/{student.user_id}/" if student_user.profile_photo else None,
        "admission_no": student.admission_no, "roll_no": student.roll_no, "class_level": student.class_level,
        "father_name": student.father_name, "mother_name": student.mother_name, "date_of_birth": student.date_of_birth,
        "code": card.code, "is_revoked": card.is_revoked,
    }


async def _admit_card_rows(db: AsyncSession, stmt):
    """Joins every field AdmitCardSerializer's source=... expressions need, and
    shapes each row into the flat AdmitCardOut dict — avoids N+1 lookups."""
    from app.academics.models import AcademicYear

    full_stmt = (
        select(AdmitCard, Exam, Student, User, Course, AcademicYear, School)
        .join(Exam, Exam.id == AdmitCard.exam_id)
        .join(Student, Student.id == AdmitCard.student_id)
        .join(User, User.id == Student.user_id)
        .join(Course, Course.id == Exam.course_id)
        .join(AcademicYear, AcademicYear.id == Exam.academic_year_id)
        .join(School, School.id == AdmitCard.school_id)
        .where(AdmitCard.id.in_(select(stmt.subquery().c.id)))
    )
    rows = (await db.execute(full_stmt)).all()
    out = []
    for card, exam, student, user, course, year, school in rows:
        data = _admit_card_out(card, exam, student, user, course, school)
        data["academic_year_name"] = year.name
        out.append(data)
    return out


def _admit_card_base_stmt(current: AuthenticatedUser):
    stmt = select(AdmitCard)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(AdmitCard.school_id == current.user.school_id)
    return stmt


async def _scope_admit_card_queryset(stmt, current: AuthenticatedUser, db: AsyncSession):
    role = current.user.role
    if role == Role.STUDENT.value:
        student = await _own_student(db, current.user)
        student_id = student.id if student else None
        return stmt.where(AdmitCard.student_id == student_id, AdmitCard.is_revoked.is_(False))
    if role == Role.PARENT.value:
        student_ids = await _linked_parent_student_ids(db, current.user)
        if not student_ids:
            return stmt.where(False)
        return stmt.where(AdmitCard.student_id.in_(student_ids), AdmitCard.is_revoked.is_(False))
    if role == Role.TEACHER.value:
        from app.teachers.models import Teacher

        taught_student_ids = (
            select(Student.id)
            .join(ClassRoom, ClassRoom.id == Student.classroom_id)
            .join(TeachingAssignment, TeachingAssignment.classroom_id == ClassRoom.id)
            .join(Teacher, Teacher.id == TeachingAssignment.teacher_id)
            .where(Teacher.user_id == current.user.id)
        )
        return stmt.where(AdmitCard.student_id.in_(taught_student_ids)).distinct()
    return stmt


@router.get("/admit-cards/", response_model=Page[AdmitCardOut])
async def list_admit_cards(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_admit_card_queryset(_admit_card_base_stmt(current), current, db)
    page = await paginate(db, stmt.order_by(AdmitCard.created_at.desc()), params, request)
    page["results"] = await _admit_card_rows(db, select(AdmitCard.id).where(AdmitCard.id.in_([row.id for row in page["results"]])))
    return page


@router.get("/admit-cards/{card_id}/", response_model=AdmitCardOut)
async def retrieve_admit_card(
    card_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_admit_card_queryset(_admit_card_base_stmt(current), current, db)
    card = (await db.execute(stmt.where(AdmitCard.id == card_id))).scalar_one_or_none()
    if card is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    rows = await _admit_card_rows(db, select(AdmitCard.id).where(AdmitCard.id == card_id))
    return rows[0]


@router.post("/admit-cards/")
async def create_admit_card_disabled():
    raise ApiError(status.HTTP_400_BAD_REQUEST, "Generate admit cards using the exam's generate-admit-cards action.")


@router.post("/admit-cards/{card_id}/revoke/")
async def revoke_admit_card(
    request: Request,
    card_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, EXAM_STAFF)
    stmt = select(AdmitCard).where(AdmitCard.id == card_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(AdmitCard.school_id == current.user.school_id)
    card = (await db.execute(stmt)).scalar_one_or_none()
    if card is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    card.is_revoked = True
    await db.flush()
    await log_action(db, request, "revoke_admit_card", user_id=current.user.id, model_name="AdmitCard", object_id=card.id, school_id=card.school_id)
    return {"detail": "Revoked."}


@router.get("/verify/{code}/", response_model=AdmitCardVerifyOut)
async def verify_admit_card(
    code: str,
    db: AsyncSession = Depends(get_db_session),
    _rate_limited: None = Depends(shared_ip_rate_limit(scope="verify", limit=30, window_seconds=60)),
):
    """Public QR verification: sirf minimum info, koi sensitive data nahi."""
    stmt = (
        select(AdmitCard, Exam, School)
        .join(Exam, Exam.id == AdmitCard.exam_id)
        .join(School, School.id == AdmitCard.school_id)
        .where(AdmitCard.code == code.upper(), AdmitCard.is_revoked.is_(False))
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        return AdmitCardVerifyOut(valid=False)
    _card, exam, school = row
    return AdmitCardVerifyOut(valid=True, exam=exam.name, school=school.name)


# ---------- Result ----------

def _result_base_stmt(current: AuthenticatedUser):
    stmt = select(Result)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(Result.school_id == current.user.school_id)
    return stmt


async def _scope_result_queryset(stmt, current: AuthenticatedUser, db: AsyncSession):
    role = current.user.role
    if role == Role.STUDENT.value:
        student = await _own_student(db, current.user)
        student_id = student.id if student else None
        return stmt.where(
            Result.student_id == student_id,
            Result.exam_id.in_(select(Exam.id).where(Exam.results_published.is_(True))),
        )
    if role == Role.PARENT.value:
        student_ids = await _linked_parent_student_ids(db, current.user)
        if not student_ids:
            return stmt.where(False)
        return stmt.where(
            Result.student_id.in_(student_ids),
            Result.exam_id.in_(select(Exam.id).where(Exam.results_published.is_(True))),
        )
    if role == Role.TEACHER.value:
        from app.teachers.models import Teacher

        taught_exam_ids = (
            select(Exam.id)
            .join(ClassRoom, ClassRoom.course_id == Exam.course_id)
            .join(TeachingAssignment, TeachingAssignment.classroom_id == ClassRoom.id)
            .join(Teacher, Teacher.id == TeachingAssignment.teacher_id)
            .where(Teacher.user_id == current.user.id)
        )
        taught_subject_ids = (
            select(TeachingAssignment.subject_id)
            .join(Teacher, Teacher.id == TeachingAssignment.teacher_id)
            .where(Teacher.user_id == current.user.id)
        )
        return stmt.where(Result.exam_id.in_(taught_exam_ids), Result.subject_id.in_(taught_subject_ids)).distinct()
    return stmt


async def _result_rows(db: AsyncSession, results: list[Result]) -> list[dict]:
    if not results:
        return []
    exam_ids = {r.exam_id for r in results}
    student_ids = {r.student_id for r in results}
    subject_ids = {r.subject_id for r in results}
    exams = {e.id: e for e in (await db.execute(select(Exam).where(Exam.id.in_(exam_ids)))).scalars().all()}
    students = {s.id: s for s in (await db.execute(select(Student).where(Student.id.in_(student_ids)))).scalars().all()}
    users_by_student = {}
    if students:
        user_ids = {s.user_id for s in students.values()}
        users = {u.id: u for u in (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars().all()}
        users_by_student = {sid: users.get(s.user_id) for sid, s in students.items()}
    subjects = {s.id: s for s in (await db.execute(select(Subject).where(Subject.id.in_(subject_ids)))).scalars().all()}
    schedules = {
        (sc.exam_id, sc.subject_id): sc
        for sc in (await db.execute(select(ExamSchedule).where(ExamSchedule.exam_id.in_(exam_ids), ExamSchedule.subject_id.in_(subject_ids)))).scalars().all()
    }

    rows = []
    for result in results:
        exam = exams.get(result.exam_id)
        student = students.get(result.student_id)
        user = users_by_student.get(result.student_id)
        subject = subjects.get(result.subject_id)
        schedule = schedules.get((result.exam_id, result.subject_id))
        rows.append({
            "id": result.id, "school_id": result.school_id, "exam_id": result.exam_id,
            "exam_name": exam.name if exam else "",
            "student_id": result.student_id,
            "student_name": f"{user.first_name} {user.last_name}".strip() if user else "",
            "admission_no": student.admission_no if student else "",
            "roll_no": student.roll_no if student else "",
            "subject_id": result.subject_id, "subject_name": subject.name if subject else "",
            "max_marks": schedule.max_marks if schedule else None,
            "pass_marks": schedule.pass_marks if schedule else None,
            "marks_obtained": result.marks_obtained, "is_absent": result.is_absent, "remarks": result.remarks,
        })
    return rows


@router.get("/results/", response_model=Page[ResultOut])
async def list_results(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_result_queryset(_result_base_stmt(current), current, db)
    page = await paginate(db, stmt.order_by(Result.created_at.desc()), params, request)
    page["results"] = await _result_rows(db, page["results"])
    return page


@router.get("/results/{result_id}/", response_model=ResultOut)
async def retrieve_result(
    result_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_result_queryset(_result_base_stmt(current), current, db)
    result = (await db.execute(stmt.where(Result.id == result_id))).scalar_one_or_none()
    if result is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    rows = await _result_rows(db, [result])
    return rows[0]


async def _validate_result_write(
    db: AsyncSession, current: AuthenticatedUser, *, exam_id: uuid.UUID, student_id: uuid.UUID, subject_id: uuid.UUID,
    is_absent: bool, marks_obtained, school_id: uuid.UUID,
) -> tuple[Exam, object]:
    exam = (await db.execute(select(Exam).where(Exam.id == exam_id, Exam.school_id == school_id))).scalar_one_or_none()
    if exam is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"exam": ["A valid choice for this school is required."]})
    if exam.results_locked:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Results are locked. An Exam Controller or administrator must unlock them first.")

    student = (await db.execute(select(Student).where(Student.id == student_id, Student.school_id == school_id))).scalar_one_or_none()
    if student is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"student": ["Invalid reference."]})

    if current.user.role == Role.TEACHER.value:
        from app.teachers.models import Teacher

        assigned_student_ids = set((await db.execute(
            select(Student.id)
            .join(ClassRoom, ClassRoom.id == Student.classroom_id)
            .join(TeachingAssignment, and_(
                TeachingAssignment.classroom_id == ClassRoom.id, TeachingAssignment.subject_id == subject_id,
            ))
            .join(Teacher, Teacher.id == TeachingAssignment.teacher_id)
            .where(
                Teacher.user_id == current.user.id,
                ClassRoom.course_id == exam.course_id,
                ClassRoom.academic_year_id == exam.academic_year_id,
            )
        )).scalars().all())
        if not assigned_student_ids:
            raise ApiError(status.HTTP_400_BAD_REQUEST, "You are not assigned to enter marks for this subject.")
        if student.id not in assigned_student_ids:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"student": ["This student is not in your assigned class."]})

    if student.classroom_id is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"student": ["This student is not enrolled in the exam's course and year."]})
    classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == student.classroom_id))).scalar_one_or_none()
    if classroom is None or classroom.course_id != exam.course_id or classroom.academic_year_id != exam.academic_year_id:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"student": ["This student is not enrolled in the exam's course and year."]})

    schedule = (await db.execute(select(ExamSchedule).where(ExamSchedule.exam_id == exam_id, ExamSchedule.subject_id == subject_id))).scalar_one_or_none()
    if schedule is None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"subject": ["This subject is not scheduled for the selected exam."]})

    if not is_absent:
        if marks_obtained is None:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"marks_obtained": ["Enter the marks or mark the student as absent."]})
        if marks_obtained < 0 or marks_obtained > schedule.max_marks:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"marks_obtained": [f"Marks must be between 0 and {schedule.max_marks}."]})
    return exam, schedule


@router.post("/results/", response_model=ResultOut, status_code=status.HTTP_201_CREATED)
async def create_result(
    request: Request,
    body: ResultCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, STAFF_ROLES)
    school_id = await resolve_school_id(current, db, body.school)
    is_absent = body.is_absent
    marks_obtained = None if is_absent else body.marks_obtained
    await _validate_result_write(
        db, current, exam_id=body.exam, student_id=body.student, subject_id=body.subject,
        is_absent=is_absent, marks_obtained=marks_obtained, school_id=school_id,
    )
    result = Result(
        exam_id=body.exam, student_id=body.student, subject_id=body.subject,
        marks_obtained=marks_obtained, is_absent=is_absent, remarks=body.remarks, school_id=school_id,
    )
    db.add(result)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.")
    await log_action(db, request, "create", user_id=current.user.id, model_name="Result", object_id=result.id, school_id=school_id)
    rows = await _result_rows(db, [result])
    return rows[0]


@router.patch("/results/{result_id}/", response_model=ResultOut)
async def update_result(
    request: Request,
    result_id: uuid.UUID,
    body: ResultUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, STAFF_ROLES)
    stmt = select(Result).where(Result.id == result_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(Result.school_id == current.user.school_id)
    result = (await db.execute(stmt)).scalar_one_or_none()
    if result is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    data = body.model_dump(exclude_unset=True)
    is_absent = data.get("is_absent", result.is_absent)
    marks_obtained = data.get("marks_obtained", result.marks_obtained)
    if is_absent:
        marks_obtained = None
    await _validate_result_write(
        db, current, exam_id=result.exam_id, student_id=result.student_id, subject_id=result.subject_id,
        is_absent=is_absent, marks_obtained=marks_obtained, school_id=result.school_id,
    )
    old = {f: str(getattr(result, f, None)) for f in data}
    result.is_absent = is_absent
    result.marks_obtained = marks_obtained
    if "remarks" in data:
        result.remarks = data["remarks"]
    await db.flush()
    new = {f: str(getattr(result, f, None)) for f in data}
    await log_action(db, request, "update", user_id=current.user.id, model_name="Result", object_id=result.id, school_id=result.school_id, changes={"old": old, "new": new})
    rows = await _result_rows(db, [result])
    return rows[0]


@router.delete("/results/{result_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_result(
    request: Request,
    result_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    stmt = select(Result).where(Result.id == result_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(Result.school_id == current.user.school_id)
    result = (await db.execute(stmt)).scalar_one_or_none()
    if result is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    exam = (await db.execute(select(Exam).where(Exam.id == result.exam_id))).scalar_one_or_none()
    if exam and exam.results_locked:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Results are locked.")
    object_id, school_id = result.id, result.school_id
    await db.delete(result)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name="Result", object_id=object_id, school_id=school_id)


@router.post("/results/bulk/")
async def bulk_results(
    request: Request,
    body: BulkResultIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Ek exam + subject ke liye poori class ke marks ek saath save karta hai."""
    check_roles(current, STAFF_ROLES)
    exam_stmt = select(Exam).where(Exam.id == body.exam)
    if current.user.role != Role.SUPER_ADMIN.value:
        exam_stmt = exam_stmt.where(Exam.school_id == current.user.school_id)
    exam = (await db.execute(exam_stmt)).scalar_one_or_none()
    if exam is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    entries = {entry.student: entry for entry in body.entries}
    existing_by_student = {
        r.student_id: r
        for r in (await db.execute(select(Result).where(
            Result.exam_id == exam.id, Result.subject_id == body.subject, Result.student_id.in_(entries),
        ))).scalars().all()
    }

    errors: dict[str, list[str]] = {}
    saved = 0
    for student_id, entry in entries.items():
        is_absent = entry.is_absent
        marks_obtained = None if is_absent else entry.marks_obtained
        try:
            await _validate_result_write(
                db, current, exam_id=exam.id, student_id=student_id, subject_id=body.subject,
                is_absent=is_absent, marks_obtained=marks_obtained, school_id=exam.school_id,
            )
        except ApiError as exc:
            errors[str(student_id)] = exc.errors.get("detail", exc.errors) if isinstance(exc.errors, dict) else [str(exc.errors)]
            continue

        existing = existing_by_student.get(student_id)
        if existing is not None:
            existing.is_absent = is_absent
            existing.marks_obtained = marks_obtained
            existing.remarks = entry.remarks
            await log_action(db, request, "update", user_id=current.user.id, model_name="Result", object_id=existing.id, school_id=exam.school_id)
        else:
            new_result = Result(
                exam_id=exam.id, student_id=student_id, subject_id=body.subject,
                marks_obtained=marks_obtained, is_absent=is_absent, remarks=entry.remarks, school_id=exam.school_id,
            )
            db.add(new_result)
            try:
                await db.flush()
            except IntegrityError:
                await db.rollback()
                errors[str(student_id)] = ["A record with these details already exists."]
                continue
            await log_action(db, request, "create", user_id=current.user.id, model_name="Result", object_id=new_result.id, school_id=exam.school_id)
        saved += 1

    if errors:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"entries": errors, "detail": "Some marks could not be saved. Nothing was saved."})

    await db.commit()
    return {"saved": saved, "detail": f"Marks saved for {saved} students."}

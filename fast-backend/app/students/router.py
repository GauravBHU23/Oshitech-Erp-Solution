"""Port of apps/students/views.py's StudentViewSet (CRUD + promote/promotions/
undo-promotion/import-*) and IDCardViewSet + the public verify_id_card view.
Student can't use tenant_router() for the same reason Teacher can't:
StudentSerializer is UserBackedSerializer, so create/update also touch the
linked User row."""
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response, UploadFile, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.academics.models import AcademicYear, ClassRoom, Course
from app.accounts.models import User
from app.accounts.service import get_user_by_email
from app.core.audit import log_action
from app.core.crud_base import check_roles, resolve_school_id
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.pagination import Page, PageParams, paginate
from app.core.roles import ADMIN_ONLY, ALL_SCHOOL_ROLES, Role
from app.core.security.password_validation import validate_password_strength
from app.core.security.passwords import hash_password
from app.core.security.rate_limit import shared_ip_rate_limit
from app.schools.models import School
from app.students import bulk_import as bulk
from app.students.models import AdmissionDocument, IDCard, ParentStudentLink, Student, StudentCertificate, StudentImportJob, StudentWithdrawal
from app.students.schemas import (
    IDCardOut,
    IDCardVerifyOut,
    ImportJobOut,
    ImportPreviewOut,
    IssueMissingOut,
    StudentCreate,
    StudentOut,
    StudentUpdate,
)
from app.students.promotion import recent_batches, run_promotion, undo_batch
from app.students.service import _new_card_code, issue_id_card, teacher_student_filter, valid_until_for
from app.teachers.models import Teacher

router = APIRouter(tags=["students"])
MODEL_NAME = "Student"


def _teacher_profile(db: AsyncSession, user_id: uuid.UUID):
    return select(Teacher).where(Teacher.user_id == user_id)


async def _attach_classroom_names(db: AsyncSession, students: list[Student]) -> list[Student]:
    """StudentSerializer.get_classroom_name() renders str(obj.classroom), i.e.
    ClassRoom.__str__'s "{course.name} {section} ({academic_year})" -- StudentOut's
    classroom_name has no ORM column to read via from_attributes, so compute it
    here and stash it as a transient attribute Pydantic can still getattr()."""
    classroom_ids = {s.classroom_id for s in students if s.classroom_id}
    names: dict[uuid.UUID, str] = {}
    if classroom_ids:
        rows = (await db.execute(
            select(ClassRoom, Course, AcademicYear)
            .join(Course, Course.id == ClassRoom.course_id)
            .join(AcademicYear, AcademicYear.id == ClassRoom.academic_year_id)
            .where(ClassRoom.id.in_(classroom_ids))
        )).all()
        names = {classroom.id: f"{course.name} {classroom.section} ({year.name})" for classroom, course, year in rows}
    for student in students:
        student.classroom_name = names.get(student.classroom_id, "") if student.classroom_id else ""
    return students


# ---------- Student ----------

async def _student_stmt(current: AuthenticatedUser, db: AsyncSession):
    stmt = select(Student).options(selectinload(Student.user))
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(Student.school_id == current.user.school_id)
    if current.user.role == Role.STUDENT.value:
        return stmt.where(Student.user_id == current.user.id)
    if current.user.role == Role.TEACHER.value:
        teacher = (await db.execute(_teacher_profile(db, current.user.id))).scalar_one_or_none()
        if teacher is None:
            return stmt.where(False)
        return stmt.where(Student.id.in_(teacher_student_filter(teacher.id)))
    return stmt


@router.get("/students/", response_model=Page[StudentOut])
async def list_students(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ALL_SCHOOL_ROLES)
    stmt = await _student_stmt(current, db)
    page = await paginate(db, stmt.order_by(Student.admission_no), params, request)
    await _attach_classroom_names(db, page["results"])
    return page


# ---------- Promotion actions ----------
# Registered BEFORE /students/{student_id}/ (literal paths before parameterized —
# same reasoning as teachers/router.py's directory/my-ratings routes): a path
# param segment matches any literal segment, and "promotions"/"promote" would
# otherwise fail UUID parsing against {student_id} -> 422, not a clean
# fall-through to these handlers.

@router.post("/students/promote/")
async def promote_students(
    request: Request,
    body: dict,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Session change: ek class ke students ko promote / detain / pass out karna."""
    check_roles(current, ADMIN_ONLY)
    school_id = await resolve_school_id(current, db, body.get("school"))
    result = await run_promotion(db, school_id, current.user.id, body)
    await log_action(db, request, "students_promoted", user_id=current.user.id, model_name="School", object_id=school_id, school_id=school_id, changes=result)
    return result


@router.get("/students/promotions/")
async def list_promotions(
    school: uuid.UUID | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    school_id = school if current.user.role == Role.SUPER_ADMIN.value else current.user.school_id
    return await recent_batches(db, school_id)


@router.post("/students/undo-promotion/")
async def undo_promotion(
    request: Request,
    body: dict,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    school_id = await resolve_school_id(current, db, body.get("school"))
    result = await undo_batch(db, school_id, body.get("batch"))
    await log_action(db, request, "students_promotion_undone", user_id=current.user.id, model_name="School", object_id=school_id, school_id=school_id, changes={"batch": str(body.get("batch")), **result})
    return result


# ---------- Bulk import actions ----------
# Same literal-path-before-{student_id} ordering reasoning as the promotion
# routes above.

@router.get("/students/import-template/")
async def import_template(file_type: str = "xlsx", current: AuthenticatedUser = Depends(get_current_user)):
    check_roles(current, ADMIN_ONLY)
    content, mime, name = bulk.template_file("csv" if file_type == "csv" else "xlsx")
    return Response(content=content, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/students/import/", response_model=ImportPreviewOut)
async def bulk_import_students(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    dry_run: bool = True,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Excel/CSV upload. dry_run=true: sirf check. dry_run=false: sab sahi ho to background me accounts banao."""
    check_roles(current, ADMIN_ONLY)
    school_id = await resolve_school_id(current, db, None if current.user.role != Role.SUPER_ADMIN.value else request.query_params.get("school"))
    school = (await db.execute(select(School).where(School.id == school_id))).scalar_one()

    raw = await file.read()
    rows = bulk.read_rows(file.filename or "", raw)
    valid, errors = await bulk.validate_rows(db, school_id, school.code, rows)
    result = bulk.preview(valid, errors, len(rows))

    if dry_run:
        return ImportPreviewOut(**result)
    if errors:
        return ImportPreviewOut(**result, detail=f"{len(errors)} row(s) have problems. Fix them and upload again — nothing was saved.")

    job = StudentImportJob(
        id=uuid.uuid4(), school_id=school_id, file_name=(file.filename or "")[:200],
        total=len(valid), status="running", done=0, credentials=[], created_by_id=current.user.id,
    )
    db.add(job)
    await db.flush()
    await log_action(db, request, "students_bulk_import", user_id=current.user.id, model_name="StudentImportJob", object_id=job.id, school_id=school_id, changes={"job": str(job.id), "rows": len(valid), "file": file.filename})
    await db.commit()

    background_tasks.add_task(bulk.create_all, job.id, school_id, valid)
    return ImportPreviewOut(**result, job=ImportJobOut(**bulk.job_payload(job)))


async def _get_import_job(db: AsyncSession, current: AuthenticatedUser, job_id) -> StudentImportJob:
    stmt = select(StudentImportJob)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(StudentImportJob.school_id == current.user.school_id)
    try:
        stmt = stmt.where(StudentImportJob.id == uuid.UUID(str(job_id)))
    except (ValueError, TypeError):
        raise ApiError(status.HTTP_404_NOT_FOUND, "Import not found.") from None
    job = (await db.execute(stmt)).scalar_one_or_none()
    if job is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Import not found.")
    return job


@router.get("/students/import-status/", response_model=ImportJobOut)
async def import_status(
    job: str,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    record = await _get_import_job(db, current, job)
    return ImportJobOut(**bulk.job_payload(record))


@router.get("/students/import-credentials/")
async def import_credentials(
    request: Request,
    job: str,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    record = await _get_import_job(db, current, job)
    if not bulk.job_payload(record)["credentials_available"]:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Login details are no longer available (they are kept for 24 hours).")
    await log_action(db, request, "students_import_credentials_downloaded", user_id=current.user.id, model_name="StudentImportJob", object_id=record.id, school_id=record.school_id)
    csv_text = bulk.credentials_csv(record)
    return Response(content=csv_text, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="student-logins.csv"'})


async def _get_student_or_404(db: AsyncSession, current: AuthenticatedUser, student_id: uuid.UUID) -> Student:
    stmt = (await _student_stmt(current, db)).where(Student.id == student_id)
    student = (await db.execute(stmt)).scalar_one_or_none()
    if student is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    await _attach_classroom_names(db, [student])
    return student


@router.get("/students/{student_id}/", response_model=StudentOut)
async def retrieve_student(
    student_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ALL_SCHOOL_ROLES)
    return await _get_student_or_404(db, current, student_id)


async def _classroom_capacity_ok(db: AsyncSession, classroom_id: uuid.UUID, exclude_student_id: uuid.UUID | None) -> None:
    classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == classroom_id))).scalar_one_or_none()
    if classroom is None or not classroom.capacity:
        return
    stmt = select(Student.id).where(Student.classroom_id == classroom_id)
    if exclude_student_id:
        stmt = stmt.where(Student.id != exclude_student_id)
    taken = len((await db.execute(stmt)).scalars().all())
    if taken >= classroom.capacity:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"classroom": [f"This classroom is full ({classroom.capacity} students)."]})


@router.post("/students/", response_model=StudentOut, status_code=status.HTTP_201_CREATED)
async def create_student(
    request: Request,
    body: StudentCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    school_id = await resolve_school_id(current, db, body.school)

    if await get_user_by_email(db, body.email):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["An account with this email already exists."]})
    password_errors = validate_password_strength(body.password)
    if password_errors:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"password": password_errors})
    if body.classroom:
        await _classroom_capacity_ok(db, body.classroom, None)

    user = User(
        id=uuid.uuid4(), email=body.email.lower(), password=hash_password(body.password),
        first_name=body.first_name, last_name=body.last_name, phone=body.phone,
        role=Role.STUDENT.value, school_id=school_id, date_joined=datetime.now(timezone.utc),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["An account with this email already exists."]}) from None

    student = Student(
        id=uuid.uuid4(), school_id=school_id, user_id=user.id, admission_no=body.admission_no, roll_no=body.roll_no,
        class_level=body.class_level, classroom_id=body.classroom, date_of_birth=body.date_of_birth, gender=body.gender,
        caste_category=body.caste_category, state_code=body.state_code, father_name=body.father_name.strip(),
        mother_name=body.mother_name.strip(), guardian_phone=body.guardian_phone, blood_group=body.blood_group,
        address=body.address, is_active=body.is_active,
    )
    db.add(student)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.") from None

    # Matches Django's post_save signal: a new Student automatically gets an ID
    # card (apps/students/signals.py's student_admitted).
    await issue_id_card(db, school_id=school_id, student_id=student.id)

    await log_action(db, request, "create", user_id=current.user.id, model_name=MODEL_NAME, object_id=student.id, school_id=school_id)
    await db.refresh(student, attribute_names=["user"])
    await _attach_classroom_names(db, [student])
    return student


@router.patch("/students/{student_id}/", response_model=StudentOut)
async def update_student(
    request: Request,
    student_id: uuid.UUID,
    body: StudentUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    student = await _get_student_or_404(db, current, student_id)
    data = body.model_dump(exclude_unset=True)

    if data.get("is_active") and not student.is_active:
        if await db.scalar(select(StudentWithdrawal.id).where(StudentWithdrawal.student_id == student.id)):
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"is_active": ["A withdrawn student cannot be activated from this form."]})
    for field in ("father_name", "mother_name"):
        if field in data and not str(data[field]).strip() and getattr(student, field):
            raise ApiError(status.HTTP_400_BAD_REQUEST, {field: ["This field cannot be cleared."]})
    if "classroom" in data and data["classroom"] is not None and data["classroom"] != student.classroom_id:
        await _classroom_capacity_ok(db, data["classroom"], student.id)

    user_fields = {"email", "first_name", "last_name", "password", "phone"}
    user = (await db.execute(select(User).where(User.id == student.user_id))).scalar_one()
    if "email" in data:
        email = data["email"].lower()
        if await db.scalar(select(User.id).where(User.email == email, User.id != user.id)):
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["An account with this email already exists."]})
        user.email = email
    for field in ("first_name", "last_name", "phone"):
        if field in data:
            setattr(user, field, data[field])
    if "password" in data and data["password"]:
        password_errors = validate_password_strength(data["password"])
        if password_errors:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"password": password_errors})
        user.password = hash_password(data["password"])
    await db.flush()

    old = {f: str(getattr(student, f, None)) for f in data if f not in user_fields}
    if "classroom" in data:
        student.classroom_id = data.pop("classroom")
    for field, value in data.items():
        if field not in user_fields:
            setattr(student, field, value)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.") from None
    new = {f: str(getattr(student, f, None)) for f in old}

    await log_action(db, request, "update", user_id=current.user.id, model_name=MODEL_NAME, object_id=student.id, school_id=student.school_id, changes={"old": old, "new": new})
    await db.refresh(student, attribute_names=["user"])
    await _attach_classroom_names(db, [student])
    return student


@router.delete("/students/{student_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_student(
    request: Request,
    student_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    student = await _get_student_or_404(db, current, student_id)
    object_id, school_id = student.id, student.school_id
    from sqlalchemy import func
    kept = []
    for model, one, many in (
        (StudentCertificate, "student certificate", "student certificates"),
        (AdmissionDocument, "admission document", "admission documents"),
        (StudentWithdrawal, "student withdrawal", "student withdrawals"),
    ):
        n = int(await db.scalar(select(func.count()).select_from(model).where(model.student_id == student.id)) or 0)
        if n:
            kept.append(f"{n} {one if n == 1 else many}")
    if kept:
        linked = kept[0] if len(kept) == 1 else ", ".join(kept[:-1]) + " and " + kept[-1]
        raise ApiError(status.HTTP_400_BAD_REQUEST, f"This record can't be deleted because it is linked to {linked}. These are official records and must be kept.")
    await db.delete(student)
    try:
        await db.flush()
    except Exception:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This record can't be deleted because it is linked to other records that must be kept.") from None
    await log_action(db, request, "delete", user_id=current.user.id, model_name=MODEL_NAME, object_id=object_id, school_id=school_id)


# ---------- IDCard ----------

async def _id_card_base_stmt(current: AuthenticatedUser):
    stmt = select(IDCard)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(IDCard.school_id == current.user.school_id)
    return stmt


async def _scope_id_card_queryset(stmt, current: AuthenticatedUser, db: AsyncSession):
    role = current.user.role
    if role == Role.STUDENT.value:
        student = (await db.execute(select(Student).where(Student.user_id == current.user.id))).scalar_one_or_none()
        return stmt.where(IDCard.student_id == (student.id if student else None), IDCard.is_revoked.is_(False))
    if role == Role.PARENT.value:
        student_ids = (await db.execute(
            select(ParentStudentLink.student_id)
            .join(Student, Student.id == ParentStudentLink.student_id)
            .join(User, User.id == Student.user_id)
            .where(
                ParentStudentLink.parent_id == current.user.id, ParentStudentLink.school_id == current.user.school_id,
                ParentStudentLink.is_active.is_(True), Student.is_active.is_(True), User.is_active.is_(True),
            )
        )).scalars().all()
        if not student_ids:
            return stmt.where(False)
        return stmt.where(IDCard.student_id.in_(student_ids), IDCard.is_revoked.is_(False))
    if role == Role.TEACHER.value:
        teacher = (await db.execute(select(Teacher).where(Teacher.user_id == current.user.id))).scalar_one_or_none()
        if teacher is None:
            return stmt.where(False)
        return stmt.where(or_(IDCard.teacher_id == teacher.id, IDCard.student_id.in_(teacher_student_filter(teacher.id)))).distinct()
    if role == Role.EXAM_CONTROLLER.value:
        return stmt.where(IDCard.holder_type == "student")
    return stmt


async def _id_card_out(db: AsyncSession, card: IDCard) -> dict:
    school = (await db.execute(select(School).where(School.id == card.school_id))).scalar_one()
    holder_name, holder_photo, reference_no, details = "", None, "", {}
    if card.holder_type == "student" and card.student_id:
        row = (await db.execute(
            select(Student, User).join(User, User.id == Student.user_id).where(Student.id == card.student_id)
        )).first()
        if row:
            student, user = row
            holder_name = f"{user.first_name} {user.last_name}".strip() or user.email
            holder_photo = f"/api/v1/auth/profile-photos/{user.id}/" if user.profile_photo else None
            reference_no = student.admission_no
            classroom_name, section = "", ""
            if student.classroom_id:
                classroom_row = (await db.execute(
                    select(ClassRoom, Course, AcademicYear)
                    .join(Course, Course.id == ClassRoom.course_id)
                    .join(AcademicYear, AcademicYear.id == ClassRoom.academic_year_id)
                    .where(ClassRoom.id == student.classroom_id)
                )).first()
                if classroom_row:
                    classroom, course, year = classroom_row
                    classroom_name = f"{course.name} {classroom.section} ({year.name})"
                    section = classroom.section
            details = {
                "class_level": student.class_level, "classroom": classroom_name, "section": section,
                "roll_no": student.roll_no, "date_of_birth": student.date_of_birth, "blood_group": student.blood_group,
                "father_name": student.father_name, "mother_name": student.mother_name,
                "guardian_phone": student.guardian_phone, "address": student.address,
            }
    elif card.holder_type == "teacher" and card.teacher_id:
        row = (await db.execute(
            select(Teacher, User).join(User, User.id == Teacher.user_id).where(Teacher.id == card.teacher_id)
        )).first()
        if row:
            teacher, user = row
            holder_name = f"{user.first_name} {user.last_name}".strip() or user.email
            holder_photo = f"/api/v1/auth/profile-photos/{user.id}/" if user.profile_photo else None
            reference_no = teacher.employee_id
            details = {
                "designation": "Teacher", "qualification": teacher.qualification,
                "phone": teacher.phone or user.phone, "joining_date": teacher.joining_date, "email": user.email,
            }
    return {
        "id": card.id, "holder_type": card.holder_type, "student": card.student_id, "teacher": card.teacher_id,
        "code": card.code, "issued_on": card.issued_on, "valid_until": card.valid_until, "is_revoked": card.is_revoked,
        "is_valid": _is_card_valid(card, holder_name != ""), "holder_name": holder_name, "holder_photo": holder_photo,
        "reference_no": reference_no, "details": details, "school": card.school_id, "school_name": school.name,
        "school_code": school.code, "school_address": ", ".join(p for p in [school.address, school.city, school.state, school.pincode] if p),
        "school_phone": school.phone, "school_email": school.email, "created_at": card.created_at,
    }


def _is_card_valid(card: IDCard, holder_exists: bool) -> bool:
    return bool(not card.is_revoked and holder_exists and card.valid_until >= date.today())


@router.get("/id-cards/", response_model=Page[IDCardOut])
async def list_id_cards(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_id_card_queryset(await _id_card_base_stmt(current), current, db)
    page = await paginate(db, stmt.order_by(IDCard.issued_on.desc(), IDCard.created_at.desc()), params, request)
    page["results"] = [await _id_card_out(db, card) for card in page["results"]]
    return page


@router.get("/id-cards/{card_id}/", response_model=IDCardOut)
async def retrieve_id_card(
    card_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, [*ALL_SCHOOL_ROLES, Role.PARENT])
    stmt = await _scope_id_card_queryset(await _id_card_base_stmt(current), current, db)
    card = (await db.execute(stmt.where(IDCard.id == card_id))).scalar_one_or_none()
    if card is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return await _id_card_out(db, card)


@router.post("/id-cards/")
async def create_id_card_disabled():
    raise ApiError(status.HTTP_405_METHOD_NOT_ALLOWED, "ID cards are issued automatically on admission.")


async def _get_id_card_for_write(db: AsyncSession, current: AuthenticatedUser, card_id: uuid.UUID) -> IDCard:
    stmt = select(IDCard).where(IDCard.id == card_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(IDCard.school_id == current.user.school_id)
    card = (await db.execute(stmt)).scalar_one_or_none()
    if card is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return card


@router.post("/id-cards/{card_id}/reissue/", response_model=IDCardOut)
async def reissue_id_card(
    request: Request,
    card_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    card = await _get_id_card_for_write(db, current, card_id)
    card.code = _new_card_code()
    card.issued_on = date.today()
    card.valid_until = await valid_until_for(db, card.school_id)
    card.is_revoked = False
    await db.flush()
    await log_action(db, request, "id_card_reissued", user_id=current.user.id, model_name="IDCard", object_id=card.id, school_id=card.school_id)
    return await _id_card_out(db, card)


@router.post("/id-cards/{card_id}/revoke/")
async def revoke_id_card(
    request: Request,
    card_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    card = await _get_id_card_for_write(db, current, card_id)
    card.is_revoked = True
    await db.flush()
    await log_action(db, request, "id_card_revoked", user_id=current.user.id, model_name="IDCard", object_id=card.id, school_id=card.school_id)
    return {"detail": "ID card revoked."}


@router.post("/id-cards/issue-missing/", response_model=IssueMissingOut)
async def issue_missing_id_cards(
    request: Request,
    school: uuid.UUID | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    check_roles(current, ADMIN_ONLY)
    school_id = current.user.school_id if current.user.role != Role.SUPER_ADMIN.value else school

    students_stmt = select(Student.id, Student.school_id).where(~Student.id.in_(select(IDCard.student_id).where(IDCard.student_id.isnot(None))))
    teachers_stmt = select(Teacher.id, Teacher.school_id).where(~Teacher.id.in_(select(IDCard.teacher_id).where(IDCard.teacher_id.isnot(None))))
    if school_id:
        students_stmt = students_stmt.where(Student.school_id == school_id)
        teachers_stmt = teachers_stmt.where(Teacher.school_id == school_id)

    issued = 0
    for student_id, student_school_id in (await db.execute(students_stmt)).all():
        await issue_id_card(db, school_id=student_school_id, student_id=student_id)
        issued += 1
    for teacher_id, teacher_school_id in (await db.execute(teachers_stmt)).all():
        await issue_id_card(db, school_id=teacher_school_id, teacher_id=teacher_id)
        issued += 1
    await db.commit()
    return IssueMissingOut(issued=issued, detail=f"{issued} ID cards issued.")


@router.get("/id-cards/verify/{code}/", response_model=IDCardVerifyOut)
async def verify_id_card(
    code: str,
    db: AsyncSession = Depends(get_db_session),
    _rate_limited: None = Depends(shared_ip_rate_limit(scope="verify", limit=30, window_seconds=60)),
):
    """Public QR verification: sirf minimum info, koi sensitive data nahi."""
    card = (await db.execute(select(IDCard).where(IDCard.code == code.upper()))).scalar_one_or_none()
    if card is None:
        return IDCardVerifyOut(found=False, valid=False)

    holder_exists = False
    if card.holder_type == "student" and card.student_id:
        row = (await db.execute(
            select(Student, User).join(User, User.id == Student.user_id).where(Student.id == card.student_id)
        )).first()
        holder_exists = bool(row and row[0].is_active and row[1].is_active)
    elif card.holder_type == "teacher" and card.teacher_id:
        row = (await db.execute(
            select(Teacher, User).join(User, User.id == Teacher.user_id).where(Teacher.id == card.teacher_id)
        )).first()
        holder_exists = bool(row and row[0].is_active and row[1].is_active)
    if not holder_exists:
        return IDCardVerifyOut(found=False, valid=False)

    school = (await db.execute(select(School).where(School.id == card.school_id))).scalar_one()
    valid = _is_card_valid(card, holder_exists)
    return IDCardVerifyOut(
        found=True, valid=valid, holder_type=card.holder_type, school=school.name, valid_until=card.valid_until,
        status="revoked" if card.is_revoked else ("active" if valid else "inactive"),
    )

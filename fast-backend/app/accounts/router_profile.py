"""Port of apps/accounts/views.py's profile-management surface: MeView/
PasswordChangeView/registration flow live in router_auth.py; this module covers
ProfileView, AccountDirectoryView, AccountManagementView/ActionView,
ProfilePhotoView, and NotificationPreferencesView.

Scope note: registration (OTP/captcha/RegistrationRequest approve-reject) is a
later phase's job — it needs apps/stre's captcha/Turnstile security module and
the SecurityEvent model, neither ported yet."""
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import Response as RawResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.academics.models import AcademicYear, ClassRoom, Course, Subject, TeachingAssignment
from app.accounts.models import User
from app.accounts.schemas import (
    AccountActionIn,
    AccountDirectoryEntryOut,
    AccountManagementUpdateIn,
    CreateTeacherProfileIn,
    NotificationPreferencesOut,
    ProfileOut,
    SelfProfileUpdateIn,
)
from app.config import get_settings
from app.core.audit import log_action
from app.core.demographics import CASTE_CATEGORY_LABELS, GENDER_LABELS, STATE_LABELS, TEACHER_EXPERIENCE_LABELS
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.files import save_profile_photo, validate_profile_photo_upload
from app.core.pagination import Page, PageParams, paginate
from app.core.roles import Role
from app.core.security.password_validation import user_similarity_attributes, validate_password_strength
from app.core.security.passwords import hash_password
from app.core.security.sessions import revoke_user_sessions
from app.core.validators import normalize_mobile, validate_birth_date, validate_person_name
from app.schools.models import School
from app.students.models import ParentStudentLink, Student, StudentWithdrawal
from app.students.service import issue_id_card
from app.teachers.models import Teacher

router = APIRouter(tags=["accounts"])


def _requires_admin(current: AuthenticatedUser) -> None:
    if current.user.role == Role.SUPER_ADMIN.value:
        return
    raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")


# ---------- ProfileView ----------

async def _profile_extras(db: AsyncSession, user: User) -> dict:
    if user.role != Role.TEACHER.value:
        return {"qualification": "", "experience": "", "is_public": False}
    teacher = (await db.execute(select(Teacher).where(Teacher.user_id == user.id))).scalar_one_or_none()
    if not teacher:
        return {"qualification": "", "experience": "", "is_public": False}
    return {
        "qualification": teacher.qualification,
        "experience": TEACHER_EXPERIENCE_LABELS.get(teacher.experience, "") if teacher.experience else "",
        "is_public": teacher.is_public,
    }


@router.get("/profile/", response_model=ProfileOut)
async def get_profile(
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    extras = await _profile_extras(db, current.user)
    return ProfileOut.model_validate({**{c.name: getattr(current.user, c.name) for c in User.__table__.c}, **extras})


@router.patch("/profile/", response_model=ProfileOut)
async def update_profile(
    request: Request,
    first_name: str | None = Form(None),
    last_name: str | None = Form(None),
    phone: str | None = Form(None),
    qualification: str | None = Form(None),
    is_public: bool | None = Form(None),
    profile_photo: UploadFile | None = File(None),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    body = SelfProfileUpdateIn(
        first_name=first_name, last_name=last_name, phone=phone, qualification=qualification, is_public=is_public,
    )
    values = body.model_dump(exclude_unset=True, exclude_none=True)
    if "phone" in values:
        try:
            values["phone"] = normalize_mobile(values["phone"])
        except ValueError as exc:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"phone": [str(exc)]}) from None

    user = (await db.execute(select(User).where(User.id == current.user.id))).scalar_one()
    for field in ("first_name", "last_name", "phone"):
        if field in values:
            setattr(user, field, values[field])
    if profile_photo is not None:
        content = await validate_profile_photo_upload(profile_photo)
        user.profile_photo = save_profile_photo(user.id, content)
    await db.flush()

    if user.role == Role.TEACHER.value:
        teacher = (await db.execute(select(Teacher).where(Teacher.user_id == user.id))).scalar_one_or_none()
        if teacher:
            if "phone" in values:
                teacher.phone = values["phone"]
            if "qualification" in values:
                teacher.qualification = values["qualification"]
            if "is_public" in values:
                teacher.is_public = values["is_public"]
            await db.flush()

    changed_fields = sorted({*values.keys(), *(["profile_photo"] if profile_photo is not None else [])})
    await log_action(db, request, "profile_updated", user_id=user.id, model_name="User", object_id=user.id, school_id=user.school_id, changes={"fields": changed_fields})
    extras = await _profile_extras(db, user)
    return ProfileOut.model_validate({**{c.name: getattr(user, c.name) for c in User.__table__.c}, **extras})


# ---------- NotificationPreferencesView ----------

ALLOWED_ALERT_CHANNELS = {"off", "sms", "whatsapp"}


@router.get("/notification-preferences/", response_model=NotificationPreferencesOut)
async def get_notification_preferences(current: AuthenticatedUser = Depends(get_current_user)):
    return NotificationPreferencesOut(family_alert_channel=current.user.family_alert_channel)


@router.patch("/notification-preferences/", response_model=NotificationPreferencesOut)
async def update_notification_preferences(
    request: Request,
    body: dict,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    channel = str(body.get("family_alert_channel", "")).lower().strip()
    if channel not in ALLOWED_ALERT_CHANNELS:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"family_alert_channel": ["Choose off, sms or whatsapp."]})
    user = (await db.execute(select(User).where(User.id == current.user.id))).scalar_one()
    user.family_alert_channel = channel
    await db.flush()
    await log_action(db, request, "notification_preferences_updated", user_id=user.id, model_name="User", object_id=user.id, school_id=user.school_id, changes={"family_alert_channel": channel})
    return NotificationPreferencesOut(family_alert_channel=channel)


# ---------- AccountDirectoryView ----------

async def _directory_row(db: AsyncSession, user: User) -> dict:
    row = {c.name: getattr(user, c.name) for c in User.__table__.c}
    row["school"] = row.pop("school_id")
    row["profile_reference"] = ""
    row["profile_active"] = user.is_active
    row["classroom_name"] = ""
    row["teacher_assignments"] = []
    row["profile_id"] = ""
    row["profile_details"] = {}
    row["school_name"] = "Platform"

    if user.school_id:
        school_name = await db.scalar(select(School.name).where(School.id == user.school_id))
        row["school_name"] = school_name or "Platform"

    if user.role == Role.STUDENT.value:
        student = (await db.execute(select(Student).where(Student.user_id == user.id))).scalar_one_or_none()
        if student:
            row["profile_reference"] = student.admission_no
            row["profile_active"] = student.is_active
            row["profile_id"] = str(student.id)
            classroom_name = ""
            if student.classroom_id:
                classroom = (await db.execute(
                    select(ClassRoom, Course, AcademicYear)
                    .join(Course, Course.id == ClassRoom.course_id)
                    .join(AcademicYear, AcademicYear.id == ClassRoom.academic_year_id)
                    .where(ClassRoom.id == student.classroom_id)
                )).first()
                if classroom:
                    cr, course, year = classroom
                    classroom_name = f"{course.name} {cr.section} ({year.name})"
            row["classroom_name"] = classroom_name
            row["profile_details"] = {
                "admission_no": student.admission_no,
                "roll_no": student.roll_no,
                "class_level": student.class_level,
                "classroom": classroom_name,
                "date_of_birth": student.date_of_birth,
                "gender": GENDER_LABELS.get(student.gender, "") if student.gender else "",
                "caste_category": CASTE_CATEGORY_LABELS.get(student.caste_category, "") if student.caste_category else "",
                "state": STATE_LABELS.get(student.state_code, "") if student.state_code else "",
                "father_name": student.father_name,
                "mother_name": student.mother_name,
                "guardian_phone": student.guardian_phone,
                "address": student.address,
                "profile_active": student.is_active,
            }
    elif user.role == Role.TEACHER.value:
        teacher = (await db.execute(select(Teacher).where(Teacher.user_id == user.id))).scalar_one_or_none()
        if teacher:
            row["profile_reference"] = teacher.employee_id
            row["profile_active"] = teacher.is_active
            row["profile_id"] = str(teacher.id)
            assignments = (await db.execute(
                select(ClassRoom, Course, AcademicYear, Subject)
                .select_from(TeachingAssignment)
                .join(ClassRoom, ClassRoom.id == TeachingAssignment.classroom_id)
                .join(Course, Course.id == ClassRoom.course_id)
                .join(AcademicYear, AcademicYear.id == ClassRoom.academic_year_id)
                .join(Subject, Subject.id == TeachingAssignment.subject_id)
                .where(TeachingAssignment.teacher_id == teacher.id)
            )).all()
            row["teacher_assignments"] = [
                f"{course.name} · {course.name} {cr.section} ({year.name}) · {subject.name}"
                for cr, course, year, subject in assignments
            ]
            row["profile_details"] = {
                "employee_id": teacher.employee_id,
                "qualification": teacher.qualification,
                "experience": TEACHER_EXPERIENCE_LABELS.get(teacher.experience, "") if teacher.experience else "",
                "gender": GENDER_LABELS.get(teacher.gender, "") if teacher.gender else "",
                "caste_category": CASTE_CATEGORY_LABELS.get(teacher.caste_category, "") if teacher.caste_category else "",
                "state": STATE_LABELS.get(teacher.state_code, "") if teacher.state_code else "",
                "joining_date": teacher.joining_date,
                "public_profile": teacher.is_public,
                "profile_active": teacher.is_active,
            }
    return row


@router.get("/users/", response_model=Page[AccountDirectoryEntryOut])
async def list_accounts(
    request: Request,
    search: str = "",
    role: str = "",
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _requires_admin(current)
    stmt = select(User)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(User.school_id == current.user.school_id)
    search = search.strip()
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            func.lower(User.email).like(func.lower(like))
            | func.lower(User.first_name).like(func.lower(like))
            | func.lower(User.last_name).like(func.lower(like))
            | User.phone.like(like)
        )
    if role.strip() in {r.value for r in Role}:
        stmt = stmt.where(User.role == role.strip())
    stmt = stmt.order_by(User.role, User.first_name, User.last_name, User.email)

    page = await paginate(db, stmt, params, request)
    rows = [await _directory_row(db, user) for user in page["results"]]
    page["results"] = rows
    return page


# ---------- AccountManagementView / AccountManagementActionView ----------

async def _get_target(db: AsyncSession, current: AuthenticatedUser, user_id: uuid.UUID) -> User:
    stmt = select(User).where(User.id == user_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(User.school_id == current.user.school_id)
    target = (await db.execute(stmt)).scalar_one_or_none()
    if target is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if target.role == Role.SUPER_ADMIN.value and current.user.role != Role.SUPER_ADMIN.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Only a platform Super Admin can manage this account.")
    if target.id == current.user.id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You cannot block or delete your own account.")
    return target


STUDENT_PROFILE_FIELDS = {"admission_no", "roll_no", "class_level", "classroom", "date_of_birth", "gender", "father_name", "mother_name", "guardian_phone", "blood_group", "address", "is_active"}
TEACHER_PROFILE_FIELDS = {"employee_id", "phone", "qualification", "joining_date", "is_public", "is_active"}
COMMON_FIELDS = {"email", "first_name", "last_name", "phone"}


@router.patch("/users/{user_id}/", response_model=AccountDirectoryEntryOut)
async def update_account(
    request: Request,
    user_id: uuid.UUID,
    body: AccountManagementUpdateIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _requires_admin(current)
    target = await _get_target(db, current, user_id)
    data = body.model_dump(exclude_unset=True)

    profile_fields = {Role.STUDENT.value: STUDENT_PROFILE_FIELDS, Role.TEACHER.value: TEACHER_PROFILE_FIELDS}.get(target.role, set())
    allowed_fields = COMMON_FIELDS | profile_fields
    unknown = set(data.keys()) - allowed_fields
    if unknown:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {field: "This field cannot be changed here." for field in sorted(unknown)})

    if "email" in data:
        email = str(data["email"]).strip().lower()
        existing = await db.scalar(select(User.id).where(func.lower(User.email) == email, User.id != target.id))
        if existing:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["An account with this email already exists."]})

    clean_phone = None
    if "phone" in data:
        try:
            clean_phone = normalize_mobile(str(data["phone"]))
        except ValueError as exc:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"phone": [str(exc)]}) from None

    profile = None
    if target.role == Role.STUDENT.value:
        profile = (await db.execute(select(Student).where(Student.user_id == target.id))).scalar_one_or_none()
    elif target.role == Role.TEACHER.value:
        profile = (await db.execute(select(Teacher).where(Teacher.user_id == target.id))).scalar_one_or_none()

    if profile is not None:
        profile_data = {k: v for k, v in data.items() if k in (COMMON_FIELDS | profile_fields)}
        if target.role == Role.STUDENT.value:
            if "father_name" in profile_data:
                try:
                    profile_data["father_name"] = validate_person_name(profile_data["father_name"], required=False)
                except ValueError as exc:
                    raise ApiError(status.HTTP_400_BAD_REQUEST, {"father_name": [str(exc)]}) from None
            if "mother_name" in profile_data:
                try:
                    profile_data["mother_name"] = validate_person_name(profile_data["mother_name"], required=False)
                except ValueError as exc:
                    raise ApiError(status.HTTP_400_BAD_REQUEST, {"mother_name": [str(exc)]}) from None
            if "guardian_phone" in profile_data:
                try:
                    profile_data["guardian_phone"] = normalize_mobile(profile_data["guardian_phone"])
                except ValueError as exc:
                    raise ApiError(status.HTTP_400_BAD_REQUEST, {"guardian_phone": [str(exc)]}) from None
            if "date_of_birth" in profile_data:
                try:
                    profile_data["date_of_birth"] = validate_birth_date(profile_data["date_of_birth"])
                except ValueError as exc:
                    raise ApiError(status.HTTP_400_BAD_REQUEST, {"date_of_birth": [str(exc)]}) from None
            if profile_data.get("is_active") and (await db.scalar(select(StudentWithdrawal.id).where(StudentWithdrawal.student_id == profile.id))):
                raise ApiError(status.HTTP_400_BAD_REQUEST, {"is_active": ["A withdrawn student cannot be activated from this form."]})
            if "classroom" in profile_data:
                profile_data["classroom_id"] = profile_data.pop("classroom")
            for field, value in profile_data.items():
                if field not in ("phone",):  # phone belongs to the User row for students, handled below
                    setattr(profile, field, value)
        else:  # teacher
            for field, value in profile_data.items():
                if field != "phone":
                    setattr(profile, field, value)
        await db.flush()
    else:
        for field in ("email", "first_name", "last_name"):
            if field in data:
                setattr(target, field, str(data[field]).strip())
        await db.flush()

    if "phone" in data:
        target.phone = clean_phone
        await db.flush()
        if target.role == Role.TEACHER.value and profile:
            profile.phone = target.phone
            await db.flush()

    await log_action(db, request, "account_updated", user_id=current.user.id, model_name="User", object_id=target.id, school_id=target.school_id, changes={"fields": sorted(data.keys())})
    row = await _directory_row(db, target)
    return row


@router.delete("/users/{user_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    request: Request,
    user_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _requires_admin(current)
    target = await _get_target(db, current, user_id)
    if target.role == Role.SCHOOL_ADMIN.value and current.user.role != Role.SUPER_ADMIN.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Only a platform Super Admin can delete a school administrator account.")
    await db.delete(target)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(
            status.HTTP_400_BAD_REQUEST,
            "This account can't be deleted because it is linked to official records "
            "(for example issued certificates, admission documents or a withdrawal record). "
            "These must be kept. Block the account instead to remove its portal access.",
        )
    await log_action(db, request, "account_deleted", user_id=current.user.id, model_name="User", object_id=target.id, school_id=target.school_id, changes={"role": target.role, "email": target.email})


@router.post("/users/{user_id}/create-teacher-profile/", status_code=status.HTTP_201_CREATED)
async def create_teacher_profile(
    request: Request,
    user_id: uuid.UUID,
    body: CreateTeacherProfileIn,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Registered BEFORE the generic /{action_name}/ route below: FastAPI/Starlette
    matches path operations in registration order, and a path param segment matches
    any literal segment — if the generic route came first, every request to this
    URL would be swallowed by it instead of reaching this specific handler."""
    _requires_admin(current)
    target = await _get_target(db, current, user_id)
    if target.role != Role.TEACHER.value:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"role": ["Only teacher accounts can have a teacher profile."]})
    if not target.school_id:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"school": ["Link this account to a school before creating its teacher profile."]})
    if await db.scalar(select(Teacher.id).where(Teacher.user_id == target.id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": "This account already has a teacher profile."})

    employee_id = body.employee_id.strip()
    if await db.scalar(select(Teacher.id).where(Teacher.school_id == target.school_id, Teacher.employee_id == employee_id)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"employee_id": ["This employee ID is already in use at this school."]})

    teacher = Teacher(
        school_id=target.school_id, user_id=target.id, employee_id=employee_id,
        phone=target.phone, qualification=body.qualification, joining_date=body.joining_date, is_active=False,
    )
    db.add(teacher)
    await db.flush()
    # Matches Django's Teacher post_save signal: an ID card is issued the moment
    # the profile row is created, even while is_active is still False.
    await issue_id_card(db, school_id=target.school_id, teacher_id=teacher.id)
    await log_action(db, request, "teacher_profile_created", user_id=current.user.id, model_name="Teacher", object_id=teacher.id, school_id=target.school_id)
    row = await _directory_row(db, target)
    return row


@router.post("/users/{user_id}/{action_name}/")
async def account_action(
    request: Request,
    user_id: uuid.UUID,
    action_name: str,
    body: AccountActionIn | None = None,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _requires_admin(current)
    target = await _get_target(db, current, user_id)

    if action_name in {"block", "unblock"}:
        if target.role == Role.SCHOOL_ADMIN.value and current.user.role != Role.SUPER_ADMIN.value:
            raise ApiError(status.HTTP_403_FORBIDDEN, "Only a platform Super Admin can change a school administrator's account status.")
        blocked = action_name == "block"
        if not blocked and target.role == Role.STUDENT.value:
            student = (await db.execute(select(Student).where(Student.user_id == target.id))).scalar_one_or_none()
            if student and await db.scalar(select(StudentWithdrawal.id).where(StudentWithdrawal.student_id == student.id)):
                raise ApiError(status.HTTP_400_BAD_REQUEST, "Portal access cannot be restored from this screen after withdrawal.")
        if target.is_active == (not blocked):
            return {"detail": "The account is already in this status."}
        target.is_active = not blocked
        await db.flush()
        await log_action(db, request, "account_blocked" if blocked else "account_unblocked", user_id=current.user.id, model_name="User", object_id=target.id, school_id=target.school_id, changes={"role": target.role})
        return {"detail": "Portal access blocked." if blocked else "Portal access restored."}

    if action_name == "reset-password":
        if target.role == Role.SCHOOL_ADMIN.value and current.user.role != Role.SUPER_ADMIN.value:
            raise ApiError(status.HTTP_403_FORBIDDEN, "Only a platform Super Admin can reset a school administrator's password.")
        password = (body.password if body else None) or ""
        if not password:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"password": ["A temporary password is required."]})
        password_errors = validate_password_strength(
            password, user_similarity_attributes(first_name=target.first_name, last_name=target.last_name, email=target.email),
        )
        if password_errors:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"password": password_errors})
        target.password = hash_password(password)
        await db.flush()
        await revoke_user_sessions(str(target.id))
        await log_action(db, request, "account_password_reset", user_id=current.user.id, model_name="User", object_id=target.id, school_id=target.school_id, changes={"role": target.role})
        return {"detail": "Password reset. Share the temporary password securely."}

    raise ApiError(status.HTTP_400_BAD_REQUEST, {"action": ["Invalid account action."]})


# ---------- ProfilePhotoView ----------

CONTENT_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}


@router.get("/profile-photos/{user_id}/")
async def get_profile_photo(
    user_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if target is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    is_owner = current.user.id == target.id
    is_super_admin = current.user.role == Role.SUPER_ADMIN.value
    is_school_admin = current.user.role == Role.SCHOOL_ADMIN.value and current.user.school_id == target.school_id
    is_exam_controller = current.user.role == Role.EXAM_CONTROLLER.value and current.user.school_id == target.school_id
    is_linked_parent = False
    if current.user.role == Role.PARENT.value and target.role == Role.STUDENT.value and current.user.school_id == target.school_id:
        student = (await db.execute(select(Student).where(Student.user_id == target.id, Student.is_active.is_(True)))).scalar_one_or_none()
        if student:
            is_linked_parent = bool(await db.scalar(select(ParentStudentLink.id).where(
                ParentStudentLink.parent_id == current.user.id, ParentStudentLink.student_id == student.id,
                ParentStudentLink.school_id == current.user.school_id, ParentStudentLink.is_active.is_(True),
            )))
    is_teacher_of_student = False
    if current.user.role == Role.TEACHER.value and target.role == Role.STUDENT.value and current.user.school_id == target.school_id:
        teacher = (await db.execute(select(Teacher).where(Teacher.user_id == current.user.id))).scalar_one_or_none()
        student = (await db.execute(select(Student).where(Student.user_id == target.id))).scalar_one_or_none()
        if teacher and student and student.classroom_id:
            classroom = (await db.execute(select(ClassRoom).where(ClassRoom.id == student.classroom_id))).scalar_one_or_none()
            if classroom and (
                classroom.class_teacher_id == teacher.id
                or await db.scalar(select(TeachingAssignment.id).where(TeachingAssignment.classroom_id == classroom.id, TeachingAssignment.teacher_id == teacher.id))
            ):
                is_teacher_of_student = True

    if not target.profile_photo or not (is_owner or is_super_admin or is_school_admin or is_exam_controller or is_teacher_of_student or is_linked_parent):
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    extension = target.profile_photo.rsplit(".", 1)[-1].lower()
    content_type = CONTENT_TYPES.get(extension, "application/octet-stream")
    file_path = Path(get_settings().media_root) / target.profile_photo
    if not file_path.is_file():
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return RawResponse(content=file_path.read_bytes(), media_type=content_type)

"""Port of apps/schools/views.py. SchoolViewSet can't use tenant_router() as-is:
School IS the tenant root (tenant_lookup="id", not "school_id"), and its
permission class (BootstrapSchoolAccess) has a one-time escape hatch — an
unassigned School Admin may list/create when no School exists yet, before the
normal role check is even consulted. So this module writes routes directly,
matching TenantModelViewSet's role-gating/audit-logging behavior by hand, the
same way teachers/router.py does for its own UserBackedSerializer case.

Route order matters here for the same reason as teachers/router.py: literal
paths ("/schools/bootstrap-check/", if ever added) would need to be registered
before "/schools/{school_id}/" — there are none yet, but the create-admin/
create-exam-controller/create-accountant actions are all nested under
"/schools/{school_id}/...", which parameterized-route ordering handles fine."""
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.accounts.service import get_user_by_email
from app.core.audit import log_action
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.files import save_profile_photo, validate_profile_photo_upload
from app.core.pagination import Page, PageParams, paginate
from app.core.roles import Role
from app.core.security.password_validation import validate_password_strength
from app.core.security.passwords import hash_password
from app.core.validators import normalize_mobile
from app.schools.models import School
from app.schools.schemas import (
    CreatedStaffOut,
    SchoolCreate,
    SchoolOut,
    SchoolProfileUpdate,
    SchoolUpdate,
)

router = APIRouter(prefix="/schools", tags=["schools"])
MODEL_NAME = "School"

# ALL_SCHOOL_ROLES from apps/core/roles.py — every school-scoped role may read.
READ_ROLES = {Role.SCHOOL_ADMIN.value, Role.TEACHER.value, Role.STUDENT.value, Role.EXAM_CONTROLLER.value}


def _is_bootstrap_eligible(current: AuthenticatedUser) -> bool:
    """Matches BootstrapSchoolAccess: an unassigned School Admin may list/create
    before any School exists — the one-time setup path for a brand-new deployment."""
    return current.user.role == Role.SCHOOL_ADMIN.value and not current.user.school_id


async def _check_read(current: AuthenticatedUser, db: AsyncSession) -> None:
    if current.user.role == Role.SUPER_ADMIN.value:
        return
    if _is_bootstrap_eligible(current) and not await db.scalar(select(School.id).limit(1)):
        return
    if not current.user.school_id or current.user.role not in READ_ROLES:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")


async def _check_create(current: AuthenticatedUser, db: AsyncSession) -> None:
    """write_roles=[] in Django means no ordinary role ever passes the base write
    check — only SUPER_ADMIN (always allowed) or a bootstrap-eligible School Admin
    (checked here) may create a school."""
    if current.user.role == Role.SUPER_ADMIN.value:
        return
    if _is_bootstrap_eligible(current) and not await db.scalar(select(School.id).limit(1)):
        return
    raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")


def _check_admin_only(current: AuthenticatedUser) -> None:
    if current.user.role == Role.SUPER_ADMIN.value:
        return
    raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")


async def _get_school_or_404(db: AsyncSession, current: AuthenticatedUser, school_id: uuid.UUID) -> School:
    stmt = select(School).where(School.id == school_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(School.id == current.user.school_id)
    school = (await db.execute(stmt)).scalar_one_or_none()
    if school is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return school


def _base_stmt(current: AuthenticatedUser):
    stmt = select(School).order_by(School.name)
    if current.user.role != Role.SUPER_ADMIN.value and current.user.school_id:
        stmt = stmt.where(School.id == current.user.school_id)
    return stmt


@router.get("/", response_model=Page[SchoolOut])
async def list_schools(
    request: Request,
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    await _check_read(current, db)
    return await paginate(db, _base_stmt(current), params, request)


@router.get("/{school_id}/", response_model=SchoolOut)
async def retrieve_school(
    school_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    await _check_read(current, db)
    return await _get_school_or_404(db, current, school_id)


@router.post("/", response_model=SchoolOut, status_code=status.HTTP_201_CREATED)
async def create_school(
    request: Request,
    body: SchoolCreate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    await _check_create(current, db)
    is_bootstrapping_admin = current.user.role == Role.SCHOOL_ADMIN.value

    school = School(**body.model_dump())
    db.add(school)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.")

    if is_bootstrapping_admin:
        # Every unassigned School Admin/Teacher/Exam Controller joins the first
        # school created this way — matches SchoolViewSet.perform_create exactly.
        await db.execute(
            User.__table__.update()
            .where(User.school_id.is_(None), User.role.in_([Role.SCHOOL_ADMIN.value, Role.TEACHER.value, Role.EXAM_CONTROLLER.value]))
            .values(school_id=school.id)
        )

    await log_action(db, request, "create", user_id=current.user.id, model_name=MODEL_NAME, object_id=school.id, school_id=school.id)
    await db.refresh(school)
    return school


@router.patch("/{school_id}/", response_model=SchoolOut)
async def update_school(
    request: Request,
    school_id: uuid.UUID,
    body: SchoolUpdate | SchoolProfileUpdate,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Matches SchoolViewSet.get_serializer_class(): a School Admin updating their
    own school only gets the Profile fields (code/plan/is_active stay read-only);
    only Super Admin may use the full field set. Both write_roles[] AND the
    action_roles entry require ADMIN_ONLY here, so a School Admin editing someone
    else's school still 404s via _get_school_or_404's tenant scoping."""
    is_super_admin = current.user.role == Role.SUPER_ADMIN.value
    if not is_super_admin and current.user.role != Role.SCHOOL_ADMIN.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")
    instance = await _get_school_or_404(db, current, school_id)

    data = body.model_dump(exclude_unset=True)
    if not is_super_admin:
        data = {k: v for k, v in data.items() if k not in {"code", "plan", "is_active"}}
    old = {f: str(getattr(instance, f, None)) for f in data}
    for field, value in data.items():
        setattr(instance, field, value)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "A record with these details already exists.")
    new = {f: str(getattr(instance, f, None)) for f in data}

    await log_action(
        db, request, "update", user_id=current.user.id, model_name=MODEL_NAME, object_id=instance.id,
        school_id=instance.id, changes={"old": old, "new": new},
    )
    await db.refresh(instance)
    return instance


@router.delete("/{school_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def destroy_school(
    request: Request,
    school_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _check_admin_only(current)
    instance = await _get_school_or_404(db, current, school_id)
    object_id = instance.id
    if current.user.role != Role.SUPER_ADMIN.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Only a platform Super Admin can delete a school.")
    # Whole school is going: its protected student records (certificates, admission
    # documents, withdrawals) go with it, same as the Django backend.
    from sqlalchemy import delete as sql_delete
    from app.students.models import AdmissionDocument, StudentCertificate, StudentWithdrawal
    removed = {}
    for key, model in (("student_certificates", StudentCertificate), ("admission_documents", AdmissionDocument), ("student_withdrawals", StudentWithdrawal)):
        removed[key] = (await db.execute(sql_delete(model).where(model.school_id == object_id))).rowcount or 0
    await db.delete(instance)
    await db.flush()
    await log_action(db, request, "delete", user_id=current.user.id, model_name=MODEL_NAME, object_id=object_id, school_id=object_id, changes={"kept_records_removed": removed})


async def _create_school_staff(
    request: Request,
    school_id: uuid.UUID,
    role: str,
    action_name: str,
    email: str,
    first_name: str,
    last_name: str,
    phone: str,
    password: str,
    profile_photo: UploadFile | None,
    current: AuthenticatedUser,
    db: AsyncSession,
) -> CreatedStaffOut:
    _check_admin_only(current)
    school = await _get_school_or_404(db, current, school_id)

    email = email.lower()
    if await get_user_by_email(db, email):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["An account with this email already exists."]})
    try:
        phone = normalize_mobile(phone)
    except ValueError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"phone": [str(exc)]}) from None
    password_errors = validate_password_strength(password)
    if password_errors:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"password": password_errors})

    photo_content = await validate_profile_photo_upload(profile_photo) if profile_photo is not None else None

    user = User(
        email=email, password=hash_password(password),
        first_name=first_name, last_name=last_name, phone=phone,
        role=role, school_id=school.id,
        date_joined=datetime.now(timezone.utc),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["An account with this email already exists."]})

    if photo_content is not None:
        user.profile_photo = save_profile_photo(user.id, photo_content)
        await db.flush()

    await log_action(db, request, action_name, user_id=current.user.id, model_name="User", object_id=user.id, school_id=school.id)
    return CreatedStaffOut(id=user.id, email=user.email)


@router.post("/{school_id}/create-admin/", response_model=CreatedStaffOut, status_code=status.HTTP_201_CREATED)
async def create_admin(
    request: Request,
    school_id: uuid.UUID,
    email: str = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(""),
    phone: str = Form(""),
    password: str = Form(...),
    profile_photo: UploadFile | None = File(None),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await _create_school_staff(
        request, school_id, Role.SCHOOL_ADMIN.value, "create_school_admin",
        email, first_name, last_name, phone, password, profile_photo, current, db,
    )


@router.post("/{school_id}/create-exam-controller/", response_model=CreatedStaffOut, status_code=status.HTTP_201_CREATED)
async def create_exam_controller(
    request: Request,
    school_id: uuid.UUID,
    email: str = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(""),
    phone: str = Form(""),
    password: str = Form(...),
    profile_photo: UploadFile | None = File(None),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await _create_school_staff(
        request, school_id, Role.EXAM_CONTROLLER.value, "create_exam_controller",
        email, first_name, last_name, phone, password, profile_photo, current, db,
    )


@router.post("/{school_id}/create-accountant/", response_model=CreatedStaffOut, status_code=status.HTTP_201_CREATED)
async def create_accountant(
    request: Request,
    school_id: uuid.UUID,
    email: str = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(""),
    phone: str = Form(""),
    password: str = Form(...),
    profile_photo: UploadFile | None = File(None),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    return await _create_school_staff(
        request, school_id, Role.ACCOUNTANT.value, "create_accountant",
        email, first_name, last_name, phone, password, profile_photo, current, db,
    )

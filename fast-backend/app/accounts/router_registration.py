"""Port of apps/accounts/views.py's registration surface: RegistrationOptionsView,
RegistrationOtpSendView, RegistrationOtpVerifyView, RegistrationCreateView, and
RegistrationRequestViewSet (list/approve/reject). Needs apps/stre's shared
captcha+OTP+email infrastructure (app/core/security/captcha.py, email_otp.py,
app/core/emails.py) and the SecurityEvent/RegistrationRequest models — all ported
alongside this module."""
import re
import uuid
from datetime import date as date_type
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status
from fastapi.responses import Response as RawResponse
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.academics.models import AcademicYear, Course
from app.accounts.models import RegistrationRequest, User
from app.accounts.schemas import (
    EmailTokenOut,
    RegistrationCreatedOut,
    RegistrationOptionsOut,
    RegistrationOtpSendIn,
    RegistrationOtpVerifyIn,
    RegistrationRequestOut,
    RegistrationReviewOut,
)
from app.config import get_settings
from app.core.audit import log_action
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.emails import send_otp
from app.core.errors import ApiError
from app.core.files import save_profile_photo, validate_profile_photo_upload
from app.core.pagination import Page, PageParams, paginate
from app.core.pii import encrypt_aadhaar
from app.core.roles import Role
from app.core.security.email_otp import OTP_RESEND_SECONDS, OTP_VALID_MINUTES, create_otp, verify_otp
from app.core.security.email_token import EmailTokenError, check_email_token
from app.students.service import issue_id_card
from app.core.security.password_validation import validate_password_strength
from app.core.security.passwords import hash_password
from app.core.security.rate_limit import shared_ip_rate_limit
from app.core.validators import normalize_mobile, validate_birth_date, validate_person_name
from app.schools.models import School
from app.students.models import Student
from app.teachers.models import Teacher


TEACHER_CLASS_LEVELS = ["Nursery", "LKG", "UKG", *[f"Class {n}" for n in range(1, 13)], "Graduation", "Postgraduation"]

router = APIRouter(tags=["accounts-registration"])

REGISTRATION_EMAIL_TOKEN_SALT = "portal-registration-email-verified"
REGISTRATION_EMAIL_TOKEN_MAX_AGE = 60 * 60  # 1 hour, matches Django's EMAIL_TOKEN_MAX_AGE


def _requires_admin(current: AuthenticatedUser) -> None:
    if current.user.role == Role.SUPER_ADMIN.value:
        return
    raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")


# ---------- RegistrationOptionsView ----------


def _rank_schools(rows, query):
    """Forgiving school search (same rules as the Django backend): word by word, small spelling slips allowed."""
    import re
    from difflib import SequenceMatcher

    def words(text):
        return [w for w in re.split(r"[^a-z0-9]+", (text or "").lower()) if w]

    wanted = [w for w in words(query) if len(w) >= 2] or words(query)
    if not wanted:
        return rows
    scored = []
    for row in rows:
        have = words(f"{row['name']} {row.get('city') or ''} {row.get('code') or ''}")
        joined = " ".join(have)
        initials = "".join(h[0] for h in words(row["name"]))
        score = 0.0
        for w in wanted:
            if any(h.startswith(w) or w in h for h in have) or (len(w) >= 2 and w in initials):
                score += 1
            elif len(w) >= 4 and any(SequenceMatcher(None, w, h).ratio() >= 0.75 for h in have):
                score += 0.8
        if " ".join(wanted) in joined:
            score += 1
        if score >= max(0.8, len(wanted) / 2):
            scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], item[1]["name"]))
    return [row for _, row in scored]


@router.get(
    "/registration-options/",
    response_model=RegistrationOptionsOut | dict,
    dependencies=[Depends(shared_ip_rate_limit(scope="registration_options", limit=60, window_seconds=60))],
)
async def registration_options(school_code: str = "", role: str = "", school_id: uuid.UUID | None = None, q: str = "", db: AsyncSession = Depends(get_db_session)):
    code = school_code.strip()
    if role in ("teacher", "student") and school_id is None:
        query = select(School.id, School.name, School.city, School.code).where(School.is_active.is_(True))
        rows = [{"id": str(item.id), "name": item.name, "city": item.city, "code": item.code} for item in (await db.execute(query.order_by(School.name))).all()]
        if q.strip():
            rows = _rank_schools(rows, q.strip()[:100])
        return {"schools": [{"id": r["id"], "name": r["name"], "city": r["city"]} for r in rows[:100]]}
    condition = School.id == school_id if role in ("teacher", "student") else School.code.ilike(code)
    school = (await db.execute(select(School).where(condition, School.is_active.is_(True)))).scalar_one_or_none()
    if not school:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Enter a valid code for an active school.")
    courses = (await db.execute(select(Course).where(Course.school_id == school.id, Course.is_active.is_(True)))).scalars().all()
    years = (await db.execute(select(AcademicYear).where(AcademicYear.school_id == school.id))).scalars().all()
    return RegistrationOptionsOut(
        school={"id": str(school.id), "name": school.name, "code": "" if role in ("teacher", "student") else school.code},
        courses=[{"id": str(c.id), "name": c.name, "code": c.code} for c in courses],
        academic_years=[{"id": str(y.id), "name": y.name} for y in years],
    )


# ---------- RegistrationOtpSendView / VerifyView ----------

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@router.post(
    "/registration-otp/send/",
    dependencies=[Depends(shared_ip_rate_limit(scope="registration_otp_send", limit=5, window_seconds=3600))],
)
async def registration_otp_send(body: RegistrationOtpSendIn, db: AsyncSession = Depends(get_db_session)):
    email = body.email.strip().lower()
    role = body.role.strip().lower()
    if role not in (Role.STUDENT.value, Role.TEACHER.value):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"role": ["Choose student or teacher registration."]})

    existing_user = await db.scalar(select(User.id).where(User.email == email))
    pending = await db.scalar(select(RegistrationRequest.id).where(
        RegistrationRequest.email == email, RegistrationRequest.status == "pending",
    ))
    if existing_user or pending:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["This email is already linked to an account or pending registration."]})

    code = await create_otp(db, email)
    if not await send_otp(email, code, purpose=f"{role} registration"):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["Could not send the OTP email. Please check the address and try again."]})
    return {"detail": f"OTP sent to {email}. It is valid for {OTP_VALID_MINUTES} minutes.", "resend_after": OTP_RESEND_SECONDS}


@router.post(
    "/registration-otp/verify/",
    response_model=EmailTokenOut,
    dependencies=[Depends(shared_ip_rate_limit(scope="registration_otp_verify", limit=10, window_seconds=600))],
)
async def registration_otp_verify(body: RegistrationOtpVerifyIn, db: AsyncSession = Depends(get_db_session)):
    email = body.email.strip().lower()
    code = "".join(ch for ch in body.code if ch.isdigit())
    if len(code) != 6:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"code": ["Enter the 6-digit OTP from your email."]})
    token = await verify_otp(db, email, code, token_salt=REGISTRATION_EMAIL_TOKEN_SALT)
    return EmailTokenOut(email_token=token, detail="Email verified.")


# ---------- RegistrationCreateView ----------

STUDENT_REQUIRED_FIELDS = ["last_name", "date_of_birth", "class_level", "gender", "caste_category", "state_code", "father_name", "mother_name", "guardian_phone", "address"]
TEACHER_REQUIRED_FIELDS = ["date_of_birth", "teaching_subjects", "teaching_medium", "permanent_address", "phone", "qualification", "experience", "gender", "caste_category", "state_code"]


def certificate_path(application_id: uuid.UUID) -> Path:
    return Path(get_settings().media_root).parent / "private-uploads" / "qualifications" / f"{application_id}.pdf"


def save_certificate(application_id: uuid.UUID, content: bytes) -> None:
    path = certificate_path(application_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


@router.post(
    "/register/",
    response_model=RegistrationCreatedOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(shared_ip_rate_limit(scope="registration_create", limit=10, window_seconds=600))],
)
async def register(
    request: Request,
    school_code: str = Form(""),
    school_id: uuid.UUID | None = Form(None),
    school_name: str = Form("", max_length=200),
    role: str = Form(...),
    email: str = Form(...),
    email_token: str = Form(...),
    password: str = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(""),
    phone: str = Form(""),
    class_level: str | None = Form(None),
    date_of_birth: str | None = Form(None),
    gender: str = Form(""),
    caste_category: str = Form(""),
    state_code: str = Form(""),
    father_name: str = Form(""),
    mother_name: str = Form(""),
    guardian_phone: str = Form(""),
    address: str = Form(""),
    aadhaar_number: str = Form(""),
    course_id: uuid.UUID | None = Form(None),
    academic_year_id: uuid.UUID | None = Form(None),
    teaching_subjects: str = Form("", max_length=200),
    permanent_address: str = Form("", max_length=500),
    teaching_medium: str = Form("", max_length=100),
    previous_school: str = Form("", max_length=200),
    qualification_certificate: UploadFile | None = File(None),
    qualification: str = Form(""),
    experience: str = Form(""),
    course_ids: str = Form(""),  # comma-separated UUIDs (multipart form has no native list)
    course_names: str = Form(""),  # newline-separated names; also accepts course_names[i] form keys
    class_levels: str = Form(""),  # newline-separated classes; also accepts class_levels[i] form keys
    profile_photo: UploadFile | None = File(None),
    db: AsyncSession = Depends(get_db_session),
):
    email = email.strip().lower()
    try:
        check_email_token(email, email_token, salt=REGISTRATION_EMAIL_TOKEN_SALT, max_age_seconds=REGISTRATION_EMAIL_TOKEN_MAX_AGE)
    except EmailTokenError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": [str(exc)]}) from None

    role = role.strip().lower()
    if role not in (Role.STUDENT.value, Role.TEACHER.value):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"role": ["Choose student or teacher registration."]})

    condition = School.id == school_id if school_id else School.code.ilike(school_code)
    school = (await db.execute(select(School).where(condition, School.is_active.is_(True)))).scalar_one_or_none()
    custom_school = not school_id and not school_code and bool(school_name.strip())
    if not school and not custom_school:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"school_id": ["Type your school name or select your school from the list."]})
    if await db.scalar(select(User.id).where(User.email == email)):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["An account with this email already exists."]})
    if await db.scalar(select(RegistrationRequest.id).where(RegistrationRequest.email == email, RegistrationRequest.status == "pending")):
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["A registration request for this email is already pending review."]})

    password_errors = validate_password_strength(password)
    if password_errors:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"password": password_errors})

    try:
        first_name = validate_person_name(first_name)
        last_name = validate_person_name(last_name, required=False)
    except ValueError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"first_name": [str(exc)]}) from None

    details: dict = {}
    certificate = None
    parsed_dob = None
    if date_of_birth:
        try:
            parsed_dob = date_type.fromisoformat(date_of_birth)
        except ValueError:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"date_of_birth": ["Enter a valid date."]}) from None
    try:
        parsed_dob = validate_birth_date(parsed_dob)
    except ValueError as exc:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"date_of_birth": [str(exc)]}) from None

    if role == Role.STUDENT.value:
        try:
            father_name = validate_person_name(father_name)
            mother_name = validate_person_name(mother_name)
        except ValueError as exc:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": str(exc)}) from None
        try:
            guardian_phone = normalize_mobile(guardian_phone)
        except ValueError as exc:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"guardian_phone": [str(exc)]}) from None

        required_values = {
            "last_name": last_name, "date_of_birth": parsed_dob, "class_level": class_level, "gender": gender,
            "caste_category": caste_category, "state_code": state_code, "father_name": father_name,
            "mother_name": mother_name, "guardian_phone": guardian_phone, "address": address,
        }
        has_courses = school is not None and bool(await db.scalar(select(Course.id).where(Course.school_id == school.id, Course.is_active.is_(True))))
        has_years = school is not None and bool(await db.scalar(select(AcademicYear.id).where(AcademicYear.school_id == school.id)))
        required = list(STUDENT_REQUIRED_FIELDS)
        if has_courses:
            required.append("course_id")
        if has_years:
            required.append("academic_year_id")
        missing = [name for name in required if not str(required_values.get(name) or (course_id if name == "course_id" else academic_year_id) or "").strip()]
        if missing:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {name: ["This field is required."] for name in missing})

        course = (await db.execute(select(Course).where(Course.id == course_id, Course.school_id == school.id, Course.is_active.is_(True)))).scalar_one_or_none() if course_id and school is not None else None
        year = (await db.execute(select(AcademicYear).where(AcademicYear.id == academic_year_id, AcademicYear.school_id == school.id))).scalar_one_or_none() if academic_year_id and school is not None else None
        if course_id and not course:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"course_id": ["Select an active course from this school."]})
        if academic_year_id and not year:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"academic_year_id": ["Select an academic year from this school."]})

        details = {
            "date_of_birth": parsed_dob.isoformat(), "class_level": class_level, "gender": gender,
            "caste_category": caste_category, "state_code": state_code, "father_name": father_name.strip(),
            "mother_name": mother_name.strip(), "guardian_phone": guardian_phone, "address": address,
        }
        if course:
            details.update({"course_id": str(course.id), "course_name": course.name})
        if year:
            details.update({"academic_year_id": str(year.id), "academic_year_name": year.name})
        if aadhaar_number:
            if not re.fullmatch(r"\d{12}", aadhaar_number):
                raise ApiError(status.HTTP_400_BAD_REQUEST, {"aadhaar_number": ["Enter a valid 12-digit Aadhaar number."]})
            details["aadhaar_encrypted"] = encrypt_aadhaar(aadhaar_number)
        try:
            phone = normalize_mobile(phone)
        except ValueError as exc:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"phone": [str(exc)]}) from None
    else:
        form = await request.form()
        ids = course_ids.split(",") if course_ids else [str(v) for k, v in form.multi_items() if k.startswith("course_ids[") and k.endswith("]")]
        try:
            requested_course_ids = [uuid.UUID(cid.strip()) for cid in ids if cid.strip()]
        except ValueError:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"course_ids": ["Select valid courses."]}) from None
        teaching_subjects = ", ".join(s.strip() for s in teaching_subjects.split(",") if s.strip())
        required_values = {"date_of_birth": parsed_dob, "teaching_subjects": teaching_subjects, "phone": phone, "qualification": qualification, "experience": experience, "gender": gender, "caste_category": caste_category, "state_code": state_code}
        required_values.update(teaching_medium=teaching_medium, permanent_address=permanent_address)
        missing = [name for name in TEACHER_REQUIRED_FIELDS if not str(required_values.get(name) or "").strip()]
        if missing:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {name: ["This field is required."] for name in missing})
        if requested_course_ids and not school:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"course_ids": ["Choose courses after your school is linked."]})
        courses = []
        if requested_course_ids:
            courses = (await db.execute(select(Course).where(Course.id.in_(requested_course_ids), Course.school_id == school.id, Course.is_active.is_(True)))).scalars().all()
        if len(courses) != len(set(requested_course_ids)):
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"course_ids": ["Select active courses from this school."]})
        # Courses picked or typed by name (standard school levels or the teacher's own), so a
        # teacher can apply even when the school has not created any course yet.
        typed_names = course_names.split("\n") if course_names else [str(v) for k, v in form.multi_items() if k.startswith("course_names[") and k.endswith("]")]
        if len(typed_names) > 20 or any(len(n) > 100 for n in typed_names):
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"course_names": ["Add up to 20 courses, each up to 100 characters."]})
        all_course_names = [c.name for c in courses]
        for name in typed_names:
            name = " ".join(name.split())
            if name and name.casefold() not in {n.casefold() for n in all_course_names}:
                all_course_names.append(name)
        # Classes are common to every school (Nursery to Class 12), so a teacher never waits for the school.
        picked_classes = class_levels.split("\n") if class_levels else [str(v) for k, v in form.multi_items() if k.startswith("class_levels[") and k.endswith("]")]
        picked_classes = [c.strip() for c in picked_classes if c.strip()]
        if any(c not in TEACHER_CLASS_LEVELS for c in picked_classes):
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"class_levels": ["Select classes from the list."]})
        all_class_levels = [c for c in TEACHER_CLASS_LEVELS if c in set(picked_classes)]
        if school and not all_course_names and not all_class_levels:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"class_levels": ["Select at least one class you can teach."]})
        try:
            phone = normalize_mobile(phone)
        except ValueError as exc:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"phone": [str(exc)]}) from None
        if qualification_certificate is not None:
            limit = 3 * 1024 * 1024
            certificate = await qualification_certificate.read(limit + 1)
            if (len(certificate) > limit or not certificate.startswith(b"%PDF-")
                    or not (qualification_certificate.filename or "").lower().endswith(".pdf")):
                raise ApiError(400, {"qualification_certificate": ["Choose a valid PDF up to 3 MB."]})
        details = {
            "date_of_birth": parsed_dob.isoformat(), "teaching_subjects": teaching_subjects,
            "permanent_address": permanent_address.strip(), "teaching_medium": teaching_medium.strip(),
            "previous_school": previous_school.strip(), "has_qualification_certificate": certificate is not None,
            "qualification": qualification.strip(), "experience": experience, "gender": gender,
            "caste_category": caste_category, "state_code": state_code,
            "course_ids": [str(c.id) for c in courses], "course_names": all_course_names,
            "class_levels": all_class_levels,
        }

    photo_path = ""
    if profile_photo is not None:
        content = await validate_profile_photo_upload(profile_photo)
        # Saved under a throwaway id placeholder since the RegistrationRequest row
        # doesn't exist yet; Django's upload_to callback has the same chicken/egg
        # problem and resolves it the same way (path keyed by a fresh id below).
        photo_path = save_profile_photo(uuid.uuid4(), content)

    if custom_school:
        details["school_name"] = school_name.strip()
    application = RegistrationRequest(
        id=uuid.uuid4(), school_id=school.id if school else None, role=role, email=email, first_name=first_name, last_name=last_name,
        phone=phone, profile_photo=photo_path, password_hash=hash_password(password), details=details,
        status="pending", created_at=datetime.now(timezone.utc),
    )
    db.add(application)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["A registration request for this email is already pending review."]}) from None

    # log_action commits the application. Write the private file first.
    try:
        if certificate is not None:
            await run_in_threadpool(save_certificate, application.id, certificate)
        await log_action(db, request, "registration_submitted", user_id=None, model_name="RegistrationRequest", object_id=application.id, school_id=school.id if school else None, changes={"role": role})
    except Exception:
        if certificate is not None:
            await run_in_threadpool(certificate_path(application.id).unlink, missing_ok=True)
        raise
    return RegistrationCreatedOut(id=application.id, detail="Registration submitted. Your account will be activated after school administrator approval.")


# ---------- RegistrationRequestViewSet (list/approve/reject) ----------

@router.get("/registration-requests/", response_model=Page[RegistrationRequestOut])
async def list_registration_requests(
    request: Request,
    status_filter: str = "",
    role_filter: str = "",
    params: PageParams = Depends(),
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _requires_admin(current)
    stmt = select(RegistrationRequest)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(RegistrationRequest.school_id == current.user.school_id)
    if status_filter:
        stmt = stmt.where(RegistrationRequest.status == status_filter)
    if role_filter:
        stmt = stmt.where(RegistrationRequest.role == role_filter)
    page = await paginate(db, stmt.order_by(RegistrationRequest.created_at.desc()), params, request)
    rows = []
    for application in page["results"]:
        school = (await db.execute(select(School).where(School.id == application.school_id))).scalar_one_or_none()
        rows.append({
            **{c.name: getattr(application, c.name) for c in RegistrationRequest.__table__.c},
            "school": application.school_id,
            "school_name": school.name if school else (application.details or {}).get("school_name", "School pending"),
            "profile_photo": f"/api/v1/auth/registration-photos/{application.id}/" if application.profile_photo else None,
        })
    page["results"] = rows
    return page


def _next_student_roll_no_sync(used_numbers: set[int]) -> str:
    number = 1
    while number in used_numbers:
        number += 1
    return str(number)


async def _next_student_roll_no(db: AsyncSession, school_id: uuid.UUID, class_level: str) -> str:
    rolls = (await db.execute(select(Student.roll_no).where(Student.school_id == school_id, Student.class_level == class_level))).scalars().all()
    used = {int(value) for value in rolls if str(value).strip().isdecimal() and int(value) > 0}
    return _next_student_roll_no_sync(used)



async def _find_or_create_school(db: AsyncSession, name: str) -> School:
    """Same rule as the Django backend: reuse an active school with the same name, else create it."""
    import re
    import secrets

    def norm(text: str) -> str:
        return " ".join(re.split(r"[^a-z0-9]+", (text or "").lower())).strip()

    wanted = norm(name)
    for school in (await db.execute(select(School).where(School.is_active.is_(True)))).scalars():
        if norm(school.name) == wanted:
            return school
    code = ""
    for _ in range(20):
        code = f"SCH{secrets.randbelow(900000) + 100000}"
        if not await db.scalar(select(School.id).where(School.code.ilike(code))):
            break
    school = School(name=name[:200], code=code, email="", phone="", address="", city="", state="", pincode="", plan="standard", is_active=True)
    db.add(school)
    await db.flush()
    return school


@router.post("/registration-requests/{registration_id}/approve/", response_model=RegistrationReviewOut)
async def approve_registration(
    request: Request,
    registration_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _requires_admin(current)
    stmt = select(RegistrationRequest).where(RegistrationRequest.id == registration_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(RegistrationRequest.school_id == current.user.school_id)
    application = (await db.execute(stmt)).scalar_one_or_none()
    if application is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if application.status != "pending":
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This registration has already been reviewed.")

    if application.school_id is None:
        if current.user.role != Role.SUPER_ADMIN.value:
            raise ApiError(403, "A platform administrator must link this school.")
        body = await request.json()
        raw_id = str(body.get("school_id") or "")
        typed_name = " ".join(str((application.details or {}).get("school_name", "")).split())
        if raw_id and raw_id != "__new__":
            try:
                chosen_id = uuid.UUID(raw_id)
            except ValueError:
                raise ApiError(400, {"school_id": ["Select the school to link, or choose “Create new school”."]}) from None
            chosen = await db.scalar(select(School).where(School.id == chosen_id, School.is_active.is_(True)))
            if chosen is None:
                raise ApiError(400, {"school_id": ["That school is no longer active. Select another school."]})
        elif raw_id == "__new__" or body.get("create_school"):
            if not typed_name:
                raise ApiError(400, {"school_id": ["This application has no school name. Select a school from the list."]})
            chosen = await _find_or_create_school(db, typed_name)
        else:
            raise ApiError(400, {"school_id": ["Select the school to link, or choose “Create new school”."]})
        application.school_id = chosen.id

    details = dict(application.details)
    generated_roll_no = None
    if application.role == Role.STUDENT.value:
        generated_roll_no = await _next_student_roll_no(db, application.school_id, details["class_level"])

    user = User(
        id=uuid.uuid4(), email=application.email, first_name=application.first_name, last_name=application.last_name,
        phone=application.phone, role=application.role, school_id=application.school_id, is_active=False,
        password=application.password_hash, date_joined=datetime.now(timezone.utc),
        profile_photo=application.profile_photo,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "An account or profile already exists. Contact your school administrator.") from None

    if application.role == Role.STUDENT.value:
        student = Student(
            id=uuid.uuid4(), school_id=application.school_id, user_id=user.id,
            admission_no=f"REG-{str(application.id)[:8].upper()}", roll_no=generated_roll_no,
            class_level=details["class_level"], date_of_birth=datetime.fromisoformat(details["date_of_birth"]).date(),
            gender=details.get("gender", ""), caste_category=details.get("caste_category", ""), state_code=details.get("state_code", ""),
            father_name=details.get("father_name") or details.get("guardian_name", ""), mother_name=details.get("mother_name", ""),
            guardian_phone=details["guardian_phone"], address=details["address"], is_active=False,
            created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
        )
        db.add(student)
    else:
        teacher = Teacher(
            id=uuid.uuid4(), school_id=application.school_id, user_id=user.id,
            employee_id=f"REG-{str(application.id)[:8].upper()}", phone=application.phone,
            qualification=details["qualification"], experience=details.get("experience", ""),
            gender=details.get("gender", ""), caste_category=details.get("caste_category", ""), state_code=details.get("state_code", ""),
            is_active=False, created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
        )
        db.add(teacher)

    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ApiError(status.HTTP_400_BAD_REQUEST, "An account or profile already exists. Contact your school administrator.") from None

    # Matches Django's Student/Teacher post_save signal: an ID card is issued the
    # moment the profile row is created, even while is_active is still False.
    if application.role == Role.STUDENT.value:
        await issue_id_card(db, school_id=application.school_id, student_id=student.id)
    else:
        await issue_id_card(db, school_id=application.school_id, teacher_id=teacher.id)

    # Keep Aadhaar only while an application is pending review.
    details.pop("aadhaar_encrypted", None)
    application.details = details
    application.status = "approved"
    application.reviewed_by_id = current.user.id
    application.reviewed_at = datetime.now(timezone.utc)
    application.password_hash = ""
    await db.flush()

    await log_action(db, request, "registration_approved", user_id=current.user.id, model_name="RegistrationRequest", object_id=application.id, school_id=application.school_id, changes={"role": application.role, "email": application.email, "roll_no": generated_roll_no})
    await db.commit()

    if generated_roll_no is not None:
        return RegistrationReviewOut(detail=f"Registration approved. Student roll number {generated_roll_no} was generated automatically. Assign a class to activate the profile.", roll_no=generated_roll_no)
    return RegistrationReviewOut(detail="Registration approved. Assign a class or teaching responsibilities to activate the profile.")


@router.post("/registration-requests/{registration_id}/reject/", response_model=RegistrationReviewOut)
async def reject_registration(
    request: Request,
    registration_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    _requires_admin(current)
    stmt = select(RegistrationRequest).where(RegistrationRequest.id == registration_id)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(RegistrationRequest.school_id == current.user.school_id)
    application = (await db.execute(stmt)).scalar_one_or_none()
    if application is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if application.status != "pending":
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This registration has already been reviewed.")

    has_certificate = application.details.get("has_qualification_certificate")
    application.status = "rejected"
    application.reviewed_by_id = current.user.id
    application.reviewed_at = datetime.now(timezone.utc)
    application.password_hash = ""
    application.details = {}
    await db.flush()
    await log_action(db, request, "registration_rejected", user_id=current.user.id, model_name="RegistrationRequest", object_id=application.id, school_id=application.school_id, changes={"role": application.role, "email": application.email})
    if has_certificate:
        await run_in_threadpool(certificate_path(application.id).unlink, missing_ok=True)
    return RegistrationReviewOut(detail="Registration rejected.")


@router.get("/registration-requests/{registration_id}/certificate/")
async def registration_certificate(
    registration_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    if current.user.role not in (Role.SUPER_ADMIN.value, Role.SCHOOL_ADMIN.value):
        raise ApiError(403, "Admin access required.")
    application = await db.get(RegistrationRequest, registration_id)
    if (not application or application.role != Role.TEACHER.value
            or (current.user.role != Role.SUPER_ADMIN.value and current.user.school_id != application.school_id)
            or not application.details.get("has_qualification_certificate")):
        raise ApiError(404, "Not found.")
    path = certificate_path(application.id)
    if not path.is_file():
        raise ApiError(404, "Not found.")
    return FileResponse(path, filename="qualification.pdf", media_type="application/pdf", headers={"Cache-Control": "private, no-store"})


# ---------- RegistrationPhotoView ----------

CONTENT_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}


@router.get("/registration-photos/{registration_id}/")
async def registration_photo(
    registration_id: uuid.UUID,
    current: AuthenticatedUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    application = (await db.execute(select(RegistrationRequest).where(RegistrationRequest.id == registration_id))).scalar_one_or_none()
    if application is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if current.user.role != Role.SUPER_ADMIN.value and current.user.school_id != application.school_id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to view this application photo.")
    if not application.profile_photo:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    extension = application.profile_photo.rsplit(".", 1)[-1].lower()
    content_type = CONTENT_TYPES.get(extension, "application/octet-stream")
    file_path = Path(get_settings().media_root) / application.profile_photo
    if not file_path.is_file():
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return RawResponse(content=file_path.read_bytes(), media_type=content_type)

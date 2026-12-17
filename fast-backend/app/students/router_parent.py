"""Port of backend/apps/students/parent_portal.py's ParentStudentLinkCollectionView/
ParentStudentLinkDetailView, and backend/apps/students/lifecycle.py's StudentLifecycleView.
ParentPortalView itself lives in router_parent_portal.py (bigger, separate file)."""
import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.academics.models import ClassRoom, Course
from app.accounts.models import User
from app.accounts.service import get_user_by_email
from app.core.audit import log_action
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.roles import Role
from app.core.security.password_validation import validate_password_strength
from app.core.security.passwords import hash_password
from app.core.security.sessions import revoke_user_sessions
from app.core.validators import normalize_mobile
from app.students.models import AdmissionDocument, IDCard, ParentStudentLink, Student, StudentCertificate, StudentWithdrawal
from app.students.schemas_parent import (
    CertificateIn,
    CertificateRecordOut,
    DocumentIn,
    DocumentRecordOut,
    ParentLinkCreateIn,
    ParentLinkOut,
    ParentOut,
    StudentBriefOut,
    StudentRecordOut,
    WithdrawalIn,
    WithdrawalRecordOut,
)

router = APIRouter(tags=["parent-links"])


def _require_school_admin(current: AuthenticatedUser) -> None:
    if current.user.role != Role.SCHOOL_ADMIN.value or not current.user.school_id:
        raise ApiError(status.HTTP_403_FORBIDDEN, "Only a school admin can manage parent access.")


async def _link_out(db: AsyncSession, link: ParentStudentLink) -> ParentLinkOut:
    parent = (await db.execute(select(User).where(User.id == link.parent_id))).scalar_one()
    student_row = (
        await db.execute(
            select(Student, User, ClassRoom)
            .join(User, User.id == Student.user_id)
            .outerjoin(ClassRoom, ClassRoom.id == Student.classroom_id)
            .where(Student.id == link.student_id)
        )
    ).first()
    student, student_user, classroom = student_row
    classroom_label = f"{classroom.section}" if classroom else ""
    return ParentLinkOut(
        id=str(link.id), is_active=link.is_active,
        parent=ParentOut(id=str(parent.id), name=f"{parent.first_name} {parent.last_name}".strip() or parent.email, email=parent.email, phone=parent.phone),
        student=StudentBriefOut(
            id=str(student.id), name=f"{student_user.first_name} {student_user.last_name}".strip() or student_user.email,
            roll_no=student.roll_no, admission_no=student.admission_no, class_level=student.class_level,
            classroom=classroom_label,
        ),
    )


@router.get("/parent-links/", response_model=list[ParentLinkOut])
async def list_parent_links(current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_school_admin(current)
    links = (await db.execute(select(ParentStudentLink).where(ParentStudentLink.school_id == current.user.school_id))).scalars().all()
    return [await _link_out(db, link) for link in links]


@router.post("/parent-links/", response_model=ParentLinkOut, status_code=status.HTTP_201_CREATED)
async def create_parent_link(
    body: ParentLinkCreateIn, request: Request, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_school_admin(current)
    email = body.email.strip().lower()
    first_name = body.first_name.strip()
    if not body.student or not email or not first_name:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Student, parent email, and first name are required.")
    try:
        phone = normalize_mobile(body.phone)
    except ValueError:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"contact": ["Enter a valid email and phone number."]})

    student = (
        await db.execute(
            select(Student).where(Student.id == body.student, Student.school_id == current.user.school_id, Student.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if student is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")

    parent = await get_user_by_email(db, email)
    if parent is not None:
        if parent.role != Role.PARENT.value or parent.school_id != current.user.school_id:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["This email is already used by another account."]})
    else:
        if not body.password:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"password": ["Set a temporary password for the new parent account."]})
        password_errors = validate_password_strength(body.password)
        if password_errors:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"password": password_errors})
        parent = User(
            email=email, password=hash_password(body.password), first_name=first_name, last_name=body.last_name,
            phone=phone, role=Role.PARENT.value, school_id=current.user.school_id, date_joined=datetime.now(timezone.utc),
        )
        db.add(parent)
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"email": ["An account with this email already exists."]})

    link = (
        await db.execute(
            select(ParentStudentLink).where(
                ParentStudentLink.school_id == current.user.school_id, ParentStudentLink.parent_id == parent.id, ParentStudentLink.student_id == student.id,
            )
        )
    ).scalar_one_or_none()
    if link is not None:
        if link.is_active:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"student": ["This parent is already linked to this student."]})
        link.is_active = True
        link.linked_by_id = current.user.id
    else:
        link = ParentStudentLink(school_id=current.user.school_id, parent_id=parent.id, student_id=student.id, linked_by_id=current.user.id, is_active=True)
        db.add(link)
    await db.flush()
    link_out = await _link_out(db, link)
    await log_action(
        db, request, "parent_student_link_created", user_id=current.user.id, model_name="Student", object_id=student.id,
        school_id=current.user.school_id, changes={"parent_user_id": str(parent.id)},
    )
    return link_out


@router.delete("/parent-links/{link_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_parent_link(
    link_id: uuid.UUID, request: Request, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_school_admin(current)
    link = (
        await db.execute(select(ParentStudentLink).where(ParentStudentLink.id == link_id, ParentStudentLink.school_id == current.user.school_id))
    ).scalar_one_or_none()
    if link is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if link.is_active:
        link.is_active = False
        await db.flush()
        await log_action(
            db, request, "parent_student_link_revoked", user_id=current.user.id, model_name="Student", object_id=link.student_id,
            school_id=current.user.school_id, changes={"parent_user_id": str(link.parent_id)},
        )
    else:
        await db.commit()
    return None


# ---------------------------------------------------------------- student lifecycle (admin)


def _student_scope(current: AuthenticatedUser):
    stmt = select(Student)
    if current.user.role != Role.SUPER_ADMIN.value:
        stmt = stmt.where(Student.school_id == current.user.school_id)
    return stmt


def _require_admin_only(current: AuthenticatedUser) -> None:
    if current.user.role == Role.SUPER_ADMIN.value:
        return
    if not current.user.school_id or current.user.role != Role.SCHOOL_ADMIN.value:
        raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")


async def _record_data(db: AsyncSession, student: Student) -> StudentRecordOut:
    student_user = (await db.execute(select(User).where(User.id == student.user_id))).scalar_one()
    withdrawal = (await db.execute(select(StudentWithdrawal).where(StudentWithdrawal.student_id == student.id))).scalar_one_or_none()
    documents = (
        await db.execute(select(AdmissionDocument).where(AdmissionDocument.student_id == student.id).order_by(AdmissionDocument.kind))
    ).scalars().all()
    certificates = (
        await db.execute(select(StudentCertificate).where(StudentCertificate.student_id == student.id).order_by(StudentCertificate.created_at.desc()))
    ).scalars().all()
    return StudentRecordOut(
        student_name=f"{student_user.first_name} {student_user.last_name}".strip() or student_user.email,
        admission_no=student.admission_no,
        documents=[DocumentRecordOut(kind=d.kind, reference=d.reference, verified=d.verified) for d in documents],
        withdrawal=WithdrawalRecordOut(left_on=withdrawal.left_on, reason=withdrawal.reason) if withdrawal else None,
        certificates=[
            CertificateRecordOut(id=str(c.id), number=c.number, kind=c.kind, issued_on=c.issued_on, snapshot=c.snapshot) for c in certificates
        ],
    )


@router.get("/students/{student_id}/records/", response_model=StudentRecordOut)
async def get_student_record(student_id: uuid.UUID, current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session)):
    _require_admin_only(current)
    student = (await db.execute(_student_scope(current).where(Student.id == student_id))).scalar_one_or_none()
    if student is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    return await _record_data(db, student)


@router.post("/students/{student_id}/records/document/", response_model=StudentRecordOut)
async def record_student_document(
    student_id: uuid.UUID, body: DocumentIn, request: Request,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin_only(current)
    student = (await db.execute(_student_scope(current).where(Student.id == student_id).with_for_update())).scalar_one_or_none()
    if student is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    document = (
        await db.execute(select(AdmissionDocument).where(AdmissionDocument.student_id == student.id, AdmissionDocument.kind == body.kind))
    ).scalar_one_or_none()
    if document is None:
        document = AdmissionDocument(school_id=student.school_id, student_id=student.id, kind=body.kind, reference=body.reference, verified=body.verified, reviewed_by_id=current.user.id)
        db.add(document)
    else:
        document.reference = body.reference
        document.verified = body.verified
        document.reviewed_by_id = current.user.id
    await db.flush()
    document_id, document_kind, document_verified = document.id, document.kind, document.verified
    record = await _record_data(db, student)
    await log_action(
        db, request, "admission_document_reviewed", user_id=current.user.id, model_name="AdmissionDocument", object_id=document_id,
        school_id=student.school_id, changes={"kind": document_kind, "verified": document_verified},
    )
    return record


@router.post("/students/{student_id}/records/withdrawal/", response_model=StudentRecordOut)
async def record_student_withdrawal(
    student_id: uuid.UUID, body: WithdrawalIn, request: Request,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin_only(current)
    student = (await db.execute(_student_scope(current).where(Student.id == student_id).with_for_update())).scalar_one_or_none()
    if student is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    if body.left_on > date.today():
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"left_on": ["Withdrawal date cannot be in the future."]})
    existing = (await db.execute(select(StudentWithdrawal).where(StudentWithdrawal.student_id == student.id))).scalar_one_or_none()
    if existing is not None:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "This student already has a withdrawal record.")

    withdrawal = StudentWithdrawal(school_id=student.school_id, student_id=student.id, recorded_by_id=current.user.id, left_on=body.left_on, reason=body.reason)
    db.add(withdrawal)
    student.is_active = False
    await db.execute(User.__table__.update().where(User.id == student.user_id).values(is_active=False))
    await db.execute(IDCard.__table__.update().where(IDCard.student_id == student.id).values(is_revoked=True))
    await db.execute(ParentStudentLink.__table__.update().where(ParentStudentLink.student_id == student.id).values(is_active=False))
    await db.flush()
    withdrawal_id = withdrawal.id
    student_user_id = student.user_id
    record = await _record_data(db, student)
    await log_action(
        db, request, "student_withdrawn", user_id=current.user.id, model_name="StudentWithdrawal", object_id=withdrawal_id,
        school_id=student.school_id, changes={"left_on": body.left_on.isoformat()},
    )
    await revoke_user_sessions(student_user_id)
    return record


@router.post("/students/{student_id}/records/certificate/", response_model=StudentRecordOut)
async def record_student_certificate(
    student_id: uuid.UUID, body: CertificateIn, request: Request,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session),
):
    _require_admin_only(current)
    student = (await db.execute(_student_scope(current).where(Student.id == student_id).with_for_update())).scalar_one_or_none()
    if student is None:
        raise ApiError(status.HTTP_404_NOT_FOUND, "Not found.")
    student_user = (await db.execute(select(User).where(User.id == student.user_id))).scalar_one()
    withdrawal = (await db.execute(select(StudentWithdrawal).where(StudentWithdrawal.student_id == student.id))).scalar_one_or_none()
    if body.kind == "transfer" and not withdrawal:
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Record the withdrawal before issuing a Transfer Certificate.")
    if body.kind == "bonafide" and (withdrawal or not student.is_active):
        raise ApiError(status.HTTP_400_BAD_REQUEST, "Bonafide certificates require an active student record.")
    if body.kind == "transfer":
        existing = (
            await db.execute(select(StudentCertificate).where(StudentCertificate.student_id == student.id, StudentCertificate.kind == "transfer"))
        ).scalar_one_or_none()
        if existing is not None:
            raise ApiError(status.HTTP_400_BAD_REQUEST, "A Transfer Certificate has already been issued for this withdrawal.")

    from app.schools.models import School

    school = (await db.execute(select(School).where(School.id == student.school_id))).scalar_one()
    today = date.today()
    certificate_id = uuid.uuid4()
    prefix = "TC" if body.kind == "transfer" else "BC"
    certificate = StudentCertificate(
        id=certificate_id, school_id=student.school_id, student_id=student.id, kind=body.kind, issued_by_id=current.user.id, issued_on=today,
        number=f"{prefix}-{today.year}-{certificate_id.hex[:20].upper()}",
        snapshot={
            "school": school.name, "school_address": school.address,
            "student": f"{student_user.first_name} {student_user.last_name}".strip() or student_user.email,
            "admission_no": student.admission_no, "class_level": student.class_level,
            "left_on": withdrawal.left_on.isoformat() if withdrawal else None,
        },
    )
    db.add(certificate)
    await db.flush()
    certificate_id_out, certificate_number = certificate.id, certificate.number
    record = await _record_data(db, student)
    await log_action(
        db, request, "student_certificate_issued", user_id=current.user.id, model_name="StudentCertificate", object_id=certificate_id_out,
        school_id=student.school_id, changes={"number": certificate_number, "kind": body.kind},
    )
    return record

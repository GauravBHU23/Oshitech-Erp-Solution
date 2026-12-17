"""Maps onto Django's existing students_student table — column names/types verified
against the live schema (information_schema.columns)."""
import uuid

from sqlalchemy import JSON, Boolean, Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.accounts.models import User
from app.db.base import Base
from app.db.mixins import TenantModel


class Student(Base, TenantModel):
    __tablename__ = "students_student"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    user_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="CASCADE"), unique=True)
    user: Mapped[User] = relationship(User, lazy="select")
    admission_no: Mapped[str] = mapped_column(String(30))
    roll_no: Mapped[str] = mapped_column(String(20), default="")
    class_level: Mapped[str] = mapped_column(String(2), default="")
    classroom_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_classroom.id", ondelete="SET NULL"), nullable=True)
    date_of_birth = mapped_column(Date, nullable=True)
    gender: Mapped[str] = mapped_column(String(1), default="")
    caste_category: Mapped[str] = mapped_column(String(10), default="")
    state_code: Mapped[str] = mapped_column(String(2), default="")
    father_name: Mapped[str] = mapped_column(String(150), default="")
    mother_name: Mapped[str] = mapped_column(String(150), default="")
    guardian_phone: Mapped[str] = mapped_column(String(15), default="")
    blood_group: Mapped[str] = mapped_column(String(3), default="")
    address: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class StudentWithdrawal(Base, TenantModel):
    """Minimal port — just enough for accounts' AccountManagementActionView block/
    unblock check (a withdrawn student's portal access can't be restored from that
    screen). The full withdrawal-recording flow (left_on/reason/recorded_by) is a
    later phase's job; this only needs to exist for the one-to-one FK/exists check."""
    __tablename__ = "students_studentwithdrawal"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="RESTRICT"), unique=True)
    left_on = mapped_column(Date)
    reason: Mapped[str] = mapped_column(String(250))
    recorded_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)


class ParentStudentLink(Base, TenantModel):
    """A school-approved, read-only relationship between a parent account and student."""
    __tablename__ = "students_parentstudentlink"
    __table_args__ = (UniqueConstraint("school_id", "parent_id", "student_id", name="uniq_parent_student_link"),)

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    parent_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="CASCADE"))
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="CASCADE"))
    linked_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class AdmissionDocument(Base, TenantModel):
    __tablename__ = "students_admissiondocument"
    __table_args__ = (UniqueConstraint("student_id", "kind", name="uniq_admission_document_kind"),)

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(20))
    reference: Mapped[str] = mapped_column(String(140))
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)


class StudentCertificate(Base, TenantModel):
    __tablename__ = "students_studentcertificate"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(12))
    number: Mapped[str] = mapped_column(String(35), unique=True)
    issued_on = mapped_column(Date)
    issued_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)
    snapshot: Mapped[dict] = mapped_column(JSONB)


class IDCard(Base, TenantModel):
    """Identity card: admission (student) ya joining (teacher) par automatically
    issue hota hai — see issue_id_card() below, called from the Student/Teacher
    create routes the same way Django's post_save signal does."""
    __tablename__ = "students_idcard"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    holder_type: Mapped[str] = mapped_column(String(10))
    student_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="CASCADE"), unique=True, nullable=True)
    teacher_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("teachers_teacher.id", ondelete="CASCADE"), unique=True, nullable=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    issued_on = mapped_column(Date)
    valid_until = mapped_column(Date)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class StudentPromotion(Base, TenantModel):
    """Session change ka record: kaun kis class se kahan gaya (undo aur TC ke liye bhi kaam aata hai)."""
    __tablename__ = "students_studentpromotion"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    batch: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), index=True)
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(12))
    from_class_level: Mapped[str] = mapped_column(String(2), default="")
    to_class_level: Mapped[str] = mapped_column(String(2), default="")
    from_classroom_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_classroom.id", ondelete="SET NULL"), nullable=True)
    to_classroom_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_classroom.id", ondelete="SET NULL"), nullable=True)
    from_roll_no: Mapped[str] = mapped_column(String(20), default="")
    from_valid_until = mapped_column(Date, nullable=True)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_academicyear.id", ondelete="CASCADE"))
    performed_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)
    undone: Mapped[bool] = mapped_column(Boolean, default=False)


class StudentImportJob(Base, TenantModel):
    """Excel/CSV se bulk admission: background me chalta hai (password hashing slow hai)."""
    __tablename__ = "students_studentimportjob"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    file_name: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(10), default="running")
    total: Mapped[int] = mapped_column(Integer, default=0)
    done: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(Text, default="")
    credentials: Mapped[list] = mapped_column(JSON, default=list)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)

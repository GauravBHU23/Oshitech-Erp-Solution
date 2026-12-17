"""Maps onto Django's existing exams_exam/exams_examschedule/exams_admitcard/
exams_result tables — column names/types verified against the live schema
(apps.exams.models field introspection)."""
import secrets
import uuid
from datetime import date, time
from decimal import Decimal

from sqlalchemy import Boolean, Date, ForeignKey, Numeric, SmallInteger, String, Time, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TenantModel


def _new_code() -> str:
    return secrets.token_hex(6).upper()  # 12 chars, QR me use hoga


class Exam(Base, TenantModel):
    __tablename__ = "exams_exam"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    name: Mapped[str] = mapped_column(String(200))
    course_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_course.id", ondelete="CASCADE"))
    academic_year_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_academicyear.id", ondelete="CASCADE"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    results_published: Mapped[bool] = mapped_column(Boolean, default=False)
    results_locked: Mapped[bool] = mapped_column(Boolean, default=False)


class ExamSchedule(Base, TenantModel):
    __tablename__ = "exams_examschedule"
    __table_args__ = (UniqueConstraint("exam_id", "subject_id", name="uniq_schedule_subject"),)

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    exam_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("exams_exam.id", ondelete="CASCADE"))
    subject_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_subject.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    max_marks: Mapped[int] = mapped_column(SmallInteger, default=100)
    pass_marks: Mapped[int] = mapped_column(SmallInteger, default=33)
    venue: Mapped[str] = mapped_column(String(100), default="")


class AdmitCard(Base, TenantModel):
    __tablename__ = "exams_admitcard"
    __table_args__ = (UniqueConstraint("exam_id", "student_id", name="uniq_admit_card"),)

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    exam_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("exams_exam.id", ondelete="CASCADE"))
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(16), unique=True, default=_new_code)
    is_revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class Result(Base, TenantModel):
    __tablename__ = "exams_result"
    __table_args__ = (UniqueConstraint("exam_id", "student_id", "subject_id", name="uniq_result"),)

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    exam_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("exams_exam.id", ondelete="CASCADE"))
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="CASCADE"))
    subject_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_subject.id", ondelete="CASCADE"))
    marks_obtained: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    is_absent: Mapped[bool] = mapped_column(Boolean, default=False)
    remarks: Mapped[str] = mapped_column(String(200), default="")

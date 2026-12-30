"""Port of backend/apps/stre/models.py — STRE (Student Talent Recognition Exam),
a separate public registration/admin portal, independent of the school ERP's
tenant model (no school_id on any of these tables). Column names/types/constraints
verified against the live schema via Django model introspection (`get_fields()`,
`_meta.constraints`) before writing, same as every other ported app this session.

StreCaptcha/StreEmailOtp already live in app/core/models.py (shared with the
main-ERP login/registration OTP flow); not redeclared here."""
import secrets
import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, SmallInteger, String, Text, Time, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import BaseModel, _utcnow


def _access_token() -> str:
    return secrets.token_urlsafe(24)


def _certificate_code() -> str:
    return secrets.token_hex(5).upper()


class StreExam(Base, BaseModel):
    __tablename__ = "stre_streexam"

    title: Mapped[str] = mapped_column(String(200), default="Student Talent Recognition Exam")
    code: Mapped[str] = mapped_column(String(20), unique=True)
    exam_date: Mapped[date] = mapped_column(Date)
    exam_date_note: Mapped[str] = mapped_column(String(60), default="Tentative")
    reporting_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    exam_time: Mapped[str] = mapped_column(String(60), default="")
    venue: Mapped[str] = mapped_column(Text, default="")
    fee: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("0"))
    last_date: Mapped[date] = mapped_column(Date)
    registration_open: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_admit_card: Mapped[bool] = mapped_column(Boolean, default=False)
    instructions: Mapped[str] = mapped_column(Text, default="")
    total_marks: Mapped[int] = mapped_column(SmallInteger, default=100)
    merit_count: Mapped[int] = mapped_column(SmallInteger, default=10)
    results_published: Mapped[bool] = mapped_column(Boolean, default=False)
    results_published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    online_window_start: Mapped[time | None] = mapped_column(Time, nullable=True)
    online_window_end: Mapped[time | None] = mapped_column(Time, nullable=True)
    online_duration_minutes: Mapped[int] = mapped_column(SmallInteger, default=90)
    online_exam_open: Mapped[bool] = mapped_column(Boolean, default=False)
    admit_card_open: Mapped[bool] = mapped_column(Boolean, default=False)
    section_time_limits: Mapped[dict] = mapped_column(JSONB, default=dict)
    negative_marking: Mapped[Decimal] = mapped_column(Numeric(4, 2), default=Decimal("0"))


class StreExamSlot(Base):
    __tablename__ = "stre_streexamslot"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exam_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streexam.id", ondelete="CASCADE"))
    label: Mapped[str] = mapped_column(String(60))
    reporting_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    slot_time: Mapped[str] = mapped_column(String(60), default="")
    venue: Mapped[str] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class StreSubject(Base):
    __tablename__ = "stre_stresubject"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


# Class 1-12 ke baad college-level candidates: value "grad"/"pg" DB me, label UI/PDF me
CLASS_LEVEL_CHOICES = [(str(n), f"Class {n}") for n in range(1, 13)] + [("grad", "Graduation"), ("pg", "Post-Graduation")]
CLASS_LEVEL_LABELS = dict(CLASS_LEVEL_CHOICES)
COLLEGE_LEVELS = {"11", "12", "grad", "pg"}
GENDER_CHOICES = [("male", "Male"), ("female", "Female"), ("other", "Other")]


def class_level_label(value: str) -> str:
    return CLASS_LEVEL_LABELS.get(value, "")


class ExamMode:
    OFFLINE = "offline"
    ONLINE = "online"


EXAM_MODE_CHOICES = [(ExamMode.OFFLINE, "Offline (exam centre)"), (ExamMode.ONLINE, "Online (through the website)")]
EXAM_MODE_LABELS = dict(EXAM_MODE_CHOICES)


class StreRegistration(Base, BaseModel):
    __tablename__ = "stre_streregistration"
    __table_args__ = (
        UniqueConstraint("exam_id", "email", name="stre_one_registration_per_email"),
        UniqueConstraint("exam_id", "mobile", name="stre_one_registration_per_mobile"),
    )

    class Status:
        PAYMENT_PENDING = "payment_pending"
        PAYMENT_SUBMITTED = "payment_submitted"
        PAID = "paid"
        ADMIT_CARD_ISSUED = "admit_card_issued"
        CANCELLED = "cancelled"

    STATUS_LABELS = {
        Status.PAYMENT_PENDING: "Payment pending",
        Status.PAYMENT_SUBMITTED: "Payment submitted (verify)",
        Status.PAID: "Paid",
        Status.ADMIT_CARD_ISSUED: "Admit card issued",
        Status.CANCELLED: "Cancelled",
    }

    exam_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streexam.id", ondelete="RESTRICT"))
    slot_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streexamslot.id", ondelete="SET NULL"), nullable=True)
    registration_no: Mapped[str] = mapped_column(String(30), unique=True)
    access_token: Mapped[str] = mapped_column(String(64), unique=True, default=_access_token)
    exam_mode: Mapped[str] = mapped_column(String(10), default=ExamMode.OFFLINE)

    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254))
    mobile: Mapped[str] = mapped_column(String(10))
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    login_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    father_name: Mapped[str] = mapped_column(String(150))
    gender: Mapped[str] = mapped_column(String(10), default="")
    caste_category: Mapped[str] = mapped_column(String(10), default="")
    state_code: Mapped[str] = mapped_column(String(2), default="")
    school_name: Mapped[str] = mapped_column(String(200), default="")
    class_level: Mapped[str] = mapped_column(String(4), default="")
    address: Mapped[str] = mapped_column(String(500), default="")
    subject: Mapped[str] = mapped_column(String(100))
    subject_interest: Mapped[str] = mapped_column(String(1000), default="")
    interests: Mapped[list] = mapped_column(JSONB, default=list)
    aim_of_life: Mapped[str] = mapped_column(String(1000))
    aadhaar_encrypted: Mapped[str] = mapped_column(Text, default="")
    aadhaar_last4: Mapped[str] = mapped_column(String(4), default="")
    id_proof_type: Mapped[str] = mapped_column(String(20), default="")
    id_proof_number_encrypted: Mapped[str] = mapped_column(Text, default="")
    id_proof_number_last4: Mapped[str] = mapped_column(String(4), default="")
    photo: Mapped[str] = mapped_column(String(100))
    signature: Mapped[str] = mapped_column(String(100))

    status: Mapped[str] = mapped_column(String(20), default=Status.PAYMENT_PENDING, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal("0"))
    payment_method: Mapped[str] = mapped_column(String(20), default="")
    payment_reference: Mapped[str] = mapped_column(String(100), default="")
    razorpay_order_id: Mapped[str] = mapped_column(String(60), default="")
    razorpay_payment_id: Mapped[str] = mapped_column(String(60), default="")
    gateway_order_id: Mapped[str] = mapped_column(String(60), default="", index=True)
    gateway_payment_id: Mapped[str] = mapped_column(String(60), default="")
    payment_attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    last_payment_status: Mapped[str] = mapped_column(String(20), default="")
    last_payment_error: Mapped[str] = mapped_column(String(300), default="")
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    roll_no: Mapped[str] = mapped_column(String(30), default="", index=True)
    admit_card_issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admit_card_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_note: Mapped[str] = mapped_column(String(300), default="")

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_paid(self) -> bool:
        return self.status in (self.Status.PAID, self.Status.ADMIT_CARD_ISSUED)

    def status_label(self) -> str:
        return self.STATUS_LABELS.get(self.status, self.status)


class StreEmailLog(Base):
    __tablename__ = "stre_streemaillog"

    class Kind:
        REGISTRATION = "registration"
        PAYMENT = "payment"
        ADMIT_CARD = "admit_card"
        RESULT = "result"
        ANNOUNCEMENT = "announcement"
        FEEDBACK_REQUEST = "feedback_request"

    class Status:
        QUEUED = "queued"
        SENT = "sent"
        FAILED = "failed"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registration_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streregistration.id", ondelete="CASCADE"))
    batch: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(20))
    subject: Mapped[str] = mapped_column(String(200), default="")
    message: Mapped[str] = mapped_column(String(5000), default="")
    to_email: Mapped[str] = mapped_column(String(254))
    status: Mapped[str] = mapped_column(String(10), default=Status.QUEUED, index=True)
    error: Mapped[str] = mapped_column(String(500), default="")
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StreSupportTicket(Base):
    __tablename__ = "stre_stresupportticket"

    class Category:
        CORRECTION = "correction"
        PAYMENT = "payment"
        ADMIT_CARD = "admit_card"
        OTHER = "other"

    CATEGORY_LABELS = {
        Category.CORRECTION: "Correction in my registration",
        Category.PAYMENT: "Payment problem",
        Category.ADMIT_CARD: "Admit card problem",
        Category.OTHER: "Other question",
    }

    class Status:
        OPEN = "open"
        IN_PROGRESS = "in_progress"
        RESOLVED = "resolved"

    STATUS_LABELS = {Status.OPEN: "Open", Status.IN_PROGRESS: "In progress", Status.RESOLVED: "Resolved"}

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ticket_no: Mapped[str] = mapped_column(String(20), unique=True)
    registration_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streregistration.id", ondelete="SET NULL"), nullable=True)
    registration_no: Mapped[str] = mapped_column(String(30), default="")
    name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(254))
    mobile: Mapped[str] = mapped_column(String(10))
    category: Mapped[str] = mapped_column(String(20), default=Category.OTHER)
    subject: Mapped[str] = mapped_column(String(160))
    message: Mapped[str] = mapped_column(String(3000))
    status: Mapped[str] = mapped_column(String(20), default=Status.OPEN, index=True)
    admin_reply: Mapped[str] = mapped_column(String(3000), default="")
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    def category_label(self) -> str:
        return self.CATEGORY_LABELS.get(self.category, self.category)

    def status_label(self) -> str:
        return self.STATUS_LABELS.get(self.status, self.status)


class StreSupportTicketCounter(Base):
    """Single transactional counter for unique, sequential support ticket numbers."""
    __tablename__ = "stre_stresupportticketcounter"

    name: Mapped[str] = mapped_column(String(20), primary_key=True)
    next_value: Mapped[int] = mapped_column(Integer, default=1)


class StreNotice(Base):
    __tablename__ = "stre_strenotice"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(3000), default="")
    attachment: Mapped[str] = mapped_column(String(100), default="")
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    publish_on: Mapped[date] = mapped_column(Date, default=date.today)
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class StreResult(Base):
    __tablename__ = "stre_streresult"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registration_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streregistration.id", ondelete="CASCADE"), unique=True)
    exam_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streexam.id", ondelete="CASCADE"))
    marks: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    correct_answers: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    wrong_answers: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    unanswered_answers: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    accuracy: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    is_absent: Mapped[bool] = mapped_column(Boolean, default=False)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    percentile: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    certificate_code: Mapped[str] = mapped_column(String(12), unique=True, default=_certificate_code)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    def percentage(self, exam: "StreExam") -> float | None:
        if self.marks is None or not exam.total_marks:
            return None
        return round(float(self.marks) * 100 / exam.total_marks, 2)

    def award(self, exam: "StreExam") -> str:
        if self.is_absent or self.marks is None:
            return ""
        # Ranks 1-3 are the toppers; a top rank with 0 marks is not a topper.
        if self.rank in TOPPER_AWARDS and self.marks > 0:
            return TOPPER_AWARDS[self.rank]
        return "Certificate of Participation"


TOPPER_AWARDS = {1: "First Topper Certificate", 2: "Second Topper Certificate", 3: "Third Topper Certificate"}


class StreQuestion(Base):
    __tablename__ = "stre_strequestion"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exam_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streexam.id", ondelete="CASCADE"))
    subject: Mapped[str] = mapped_column(String(100), default="")
    class_band: Mapped[str] = mapped_column(String(10), default="all")
    section: Mapped[str] = mapped_column(String(100), default="General")
    text: Mapped[str] = mapped_column(Text)
    marks: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("1"))
    order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class StreQuestionOption(Base):
    __tablename__ = "stre_strequestionoption"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    question_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_strequestion.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(String(500))
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False)
    order: Mapped[int] = mapped_column(Integer, default=0)


class StreExamSession(Base):
    __tablename__ = "stre_streexamsession"

    class Status:
        NOT_STARTED = "not_started"
        IN_PROGRESS = "in_progress"
        SUBMITTED = "submitted"
        AUTO_SUBMITTED = "auto_submitted"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registration_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streregistration.id", ondelete="CASCADE"), unique=True)
    status: Mapped[str] = mapped_column(String(20), default=Status.NOT_STARTED, index=True)
    system_check_passed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    issue_reported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    issue_note: Mapped[str] = mapped_column(String(500), default="")
    issue_resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    warning_count: Mapped[int] = mapped_column(Integer, default=0)
    warnings: Mapped[list] = mapped_column(JSONB, default=list)
    auto_submit_reason: Mapped[str] = mapped_column(String(120), default="")
    question_order: Mapped[list] = mapped_column(JSONB, default=list)
    section_plan: Mapped[list] = mapped_column(JSONB, default=list)
    score: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class StreExamAttendance(Base):
    __tablename__ = "stre_streexamattendance"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registration_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streregistration.id", ondelete="CASCADE"), unique=True)
    status: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(10))
    marked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, index=True)
    note: Mapped[str] = mapped_column(String(200), default="")


class StreProctorSnapshot(Base):
    __tablename__ = "stre_streproctorsnapshot"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streexamsession.id", ondelete="CASCADE"), index=True)
    image: Mapped[str] = mapped_column(String(100))
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class StreExamAnswer(Base):
    __tablename__ = "stre_streexamanswer"
    __table_args__ = (UniqueConstraint("session_id", "question_id", name="stre_one_answer_per_question_per_session"),)

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streexamsession.id", ondelete="CASCADE"))
    question_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_strequestion.id", ondelete="RESTRICT"))
    selected_option_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_strequestionoption.id", ondelete="SET NULL"), nullable=True)
    option_order: Mapped[list] = mapped_column(JSONB, default=list)
    answered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class StreFeedback(Base):
    __tablename__ = "stre_strefeedback"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registration_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("stre_streregistration.id", ondelete="CASCADE"), unique=True)
    rating: Mapped[int] = mapped_column(SmallInteger)
    design_rating: Mapped[int] = mapped_column(SmallInteger)
    comments: Mapped[str] = mapped_column(Text, default="")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

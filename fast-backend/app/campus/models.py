"""Maps onto Django's existing campus_* tables — column names/types verified
against the live schema (apps.campus.models field introspection). Covers the
simple-CRUD modules (notices, library, transport, inventory, payroll, timetable,
homework, leave, appointments) and fees (structure/invoice/payment/online
checkout/adjustment)."""
import uuid
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Numeric, SmallInteger, String, Text, Time, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import BaseModel, TenantModel


class Notice(Base, TenantModel):
    __tablename__ = "campus_notice"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(10), default="notice")
    audience: Mapped[str] = mapped_column(String(10), default="all")
    class_level: Mapped[str] = mapped_column(String(2), default="")
    event_date = mapped_column(Date, nullable=True)
    end_date = mapped_column(Date, nullable=True)
    attachment: Mapped[str] = mapped_column(String(100), default="")
    publish_on = mapped_column(Date)
    expires_on = mapped_column(Date, nullable=True)
    is_pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    published_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)


class LibraryBook(Base, TenantModel):
    __tablename__ = "campus_librarybook"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    title: Mapped[str] = mapped_column(String(200))
    author: Mapped[str] = mapped_column(String(160), default="")
    isbn: Mapped[str] = mapped_column(String(32), default="")
    barcode: Mapped[str] = mapped_column(String(64), default="")
    category: Mapped[str] = mapped_column(String(100), default="")
    total_copies: Mapped[int] = mapped_column(SmallInteger, default=1)
    available_copies: Mapped[int] = mapped_column(SmallInteger, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class LibraryLoan(Base, TenantModel):
    __tablename__ = "campus_libraryloan"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    book_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_librarybook.id", ondelete="RESTRICT"))
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="RESTRICT"))
    issued_by_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="RESTRICT"))
    issued_on = mapped_column(Date)
    due_on = mapped_column(Date)
    returned_on = mapped_column(Date, nullable=True)
    fine_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)


class TransportVehicle(Base, TenantModel):
    __tablename__ = "campus_transportvehicle"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    registration_no: Mapped[str] = mapped_column(String(30))
    driver_name: Mapped[str] = mapped_column(String(150))
    driver_phone: Mapped[str] = mapped_column(String(15), default="")
    capacity: Mapped[int] = mapped_column(SmallInteger, default=40)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class TransportRoute(Base, TenantModel):
    __tablename__ = "campus_transportroute"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    name: Mapped[str] = mapped_column(String(120))
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_transportvehicle.id", ondelete="SET NULL"), nullable=True)
    morning_departure = mapped_column(Time, nullable=True)
    evening_departure = mapped_column(Time, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class TransportStop(Base, TenantModel):
    __tablename__ = "campus_transportstop"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    route_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_transportroute.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(150))
    sequence: Mapped[int] = mapped_column(SmallInteger, default=1)
    pickup_time = mapped_column(Time, nullable=True)


class StudentTransportAssignment(Base, TenantModel):
    __tablename__ = "campus_studenttransportassignment"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="CASCADE"))
    route_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_transportroute.id", ondelete="RESTRICT"))
    stop_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_transportstop.id", ondelete="RESTRICT"))
    active_from = mapped_column(Date)
    active_until = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class InventoryItem(Base, TenantModel):
    __tablename__ = "campus_inventoryitem"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(100), default="")
    sku: Mapped[str] = mapped_column(String(64), default="")
    quantity: Mapped[int] = mapped_column(SmallInteger, default=0)
    minimum_quantity: Mapped[int] = mapped_column(SmallInteger, default=0)
    unit: Mapped[str] = mapped_column(String(30), default="unit")
    location: Mapped[str] = mapped_column(String(120), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class InventoryTransaction(Base, TenantModel):
    __tablename__ = "campus_inventorytransaction"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    item_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_inventoryitem.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(12))
    quantity: Mapped[int] = mapped_column(SmallInteger)
    note: Mapped[str] = mapped_column(String(300), default="")
    recorded_by_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="RESTRICT"))
    recorded_at = mapped_column(DateTime(timezone=True))


class SalaryStructure(Base, TenantModel):
    __tablename__ = "campus_salarystructure"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    employee_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="CASCADE"))
    monthly_basic: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    allowances: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    deductions: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    effective_from = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class PayrollRun(Base, TenantModel):
    __tablename__ = "campus_payrollrun"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    month = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    processed_at = mapped_column(DateTime(timezone=True), nullable=True)


class Payslip(Base, TenantModel):
    __tablename__ = "campus_payslip"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    run_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_payrollrun.id", ondelete="CASCADE"))
    employee_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="RESTRICT"))
    basic: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    allowances: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    deductions: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0)
    net_pay: Mapped[Decimal] = mapped_column(Numeric(12, 2))


class TimetableEntry(Base, TenantModel):
    __tablename__ = "campus_timetableentry"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    classroom_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_classroom.id", ondelete="CASCADE"))
    day: Mapped[int] = mapped_column(SmallInteger)
    period: Mapped[int] = mapped_column(SmallInteger)
    start_time = mapped_column(Time)
    end_time = mapped_column(Time)
    subject_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_subject.id", ondelete="CASCADE"))
    teacher_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("teachers_teacher.id", ondelete="SET NULL"), nullable=True)
    room: Mapped[str] = mapped_column(String(50), default="")


class Homework(Base, TenantModel):
    __tablename__ = "campus_homework"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    classroom_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_classroom.id", ondelete="CASCADE"))
    subject_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_subject.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    assigned_on = mapped_column(Date)
    due_date = mapped_column(Date)
    assigned_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)


class LeaveRequest(Base, TenantModel):
    __tablename__ = "campus_leaverequest"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    applicant_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="CASCADE"))
    applicant_role: Mapped[str] = mapped_column(String(20))
    student_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="CASCADE"), nullable=True)
    from_date = mapped_column(Date)
    to_date = mapped_column(Date)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="pending")
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str] = mapped_column(String(300), default="")


class ParentTeacherAppointment(Base, TenantModel):
    __tablename__ = "campus_parentteacherappointment"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    parent_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="CASCADE"))
    teacher_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="CASCADE"))
    starts_at = mapped_column(DateTime(timezone=True))
    ends_at = mapped_column(DateTime(timezone=True))
    mode: Mapped[str] = mapped_column(String(10), default="offline")
    note: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(12), default="requested")
    response_note: Mapped[str] = mapped_column(String(500), default="")


class FeeStructure(Base, TenantModel):
    __tablename__ = "campus_feestructure"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    name: Mapped[str] = mapped_column(String(150))
    academic_year_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("academics_academicyear.id", ondelete="SET NULL"), nullable=True)
    class_level: Mapped[str] = mapped_column(String(2), default="")
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    due_date = mapped_column(Date)
    description: Mapped[str] = mapped_column(String(300), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class FeeInvoice(Base, TenantModel):
    __tablename__ = "campus_feeinvoice"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    student_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("students_student.id", ondelete="CASCADE"))
    fee_structure_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_feestructure.id", ondelete="SET NULL"), nullable=True)
    invoice_no: Mapped[str] = mapped_column(String(20), unique=True)
    title: Mapped[str] = mapped_column(String(150))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    discount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    fine: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    due_date = mapped_column(Date)
    notes: Mapped[str] = mapped_column(String(300), default="")


class FeePayment(Base, TenantModel):
    __tablename__ = "campus_feepayment"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    invoice_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_feeinvoice.id", ondelete="CASCADE"))
    receipt_no: Mapped[str] = mapped_column(String(20), unique=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    paid_on = mapped_column(Date)
    mode: Mapped[str] = mapped_column(String(10), default="cash")
    reference: Mapped[str] = mapped_column(String(100), default="")
    received_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)


class FeeCheckout(Base, BaseModel):
    """Not tenant-scoped (no school_id column) — matches Django's FeeCheckout
    (BaseModel, not TenantModel); its school is reached via invoice.school_id."""
    __tablename__ = "campus_feecheckout"

    invoice_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_feeinvoice.id", ondelete="RESTRICT"))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    merchant_key: Mapped[str] = mapped_column(String(200))
    customer_phone: Mapped[str] = mapped_column(String(15))
    expires_at = mapped_column(DateTime(timezone=True))
    closed: Mapped[bool] = mapped_column(Boolean, default=False)
    payment_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_feepayment.id", ondelete="RESTRICT"), unique=True, nullable=True)
    gateway_payment_id: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)


class FeeAdjustment(Base, BaseModel):
    """Not tenant-scoped — matches Django's FeeAdjustment (BaseModel, not
    TenantModel); its school is reached via payment.invoice.school_id."""
    __tablename__ = "campus_feeadjustment"
    __table_args__ = (UniqueConstraint("payment_id", "reference", name="uniq_fee_adjustment_reference"),)

    payment_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("campus_feepayment.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(20))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    effective_date = mapped_column(Date)
    reference: Mapped[str] = mapped_column(String(100))
    reason: Mapped[str] = mapped_column(String(250))
    recorded_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)

"""Matches apps/campus/serializers.py's field sets/validators for the simple-CRUD
campus modules and the Fees core (structure/invoice/payment). Online checkout
(Cashfree)/refund-adjustment/CSV-export schemas are a later phase's job."""
import uuid
from datetime import date as date_type
from datetime import datetime
from datetime import time as time_type
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

CLASS_CHOICES = [""] + [str(n) for n in range(1, 13)]


# ---------- Notice ----------

class NoticeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    title: str
    body: str
    category: str
    audience: str
    class_level: str
    event_date: date_type | None
    end_date: date_type | None
    attachment: str
    publish_on: date_type
    expires_on: date_type | None
    is_pinned: bool
    is_public: bool
    published_by: uuid.UUID | None = Field(validation_alias="published_by_id")
    published_by_name: str = ""
    created_at: datetime
    updated_at: datetime


class NoticeCreate(BaseModel):
    title: str = Field(max_length=200)
    body: str = Field(default="", max_length=5000)
    category: str = "notice"
    audience: str = "all"
    class_level: str = ""
    event_date: date_type | None = None
    end_date: date_type | None = None
    publish_on: date_type = Field(default_factory=date_type.today)
    expires_on: date_type | None = None
    is_pinned: bool = False
    is_public: bool = False
    school: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_dates(self):
        if self.event_date and self.end_date and self.end_date < self.event_date:
            raise ValueError("The end date must be on or after the event date.")
        if self.publish_on and self.expires_on and self.expires_on < self.publish_on:
            raise ValueError("The expiry date must be on or after the publish date.")
        return self


class NoticeUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    body: str | None = Field(default=None, max_length=5000)
    category: str | None = None
    audience: str | None = None
    class_level: str | None = None
    event_date: date_type | None = None
    end_date: date_type | None = None
    publish_on: date_type | None = None
    expires_on: date_type | None = None
    is_pinned: bool | None = None
    is_public: bool | None = None


# ---------- LibraryBook ----------

class LibraryBookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    title: str
    author: str
    isbn: str
    barcode: str
    category: str
    total_copies: int
    available_copies: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class LibraryBookCreate(BaseModel):
    title: str = Field(max_length=200)
    author: str = Field(default="", max_length=160)
    isbn: str = Field(default="", max_length=32)
    barcode: str = Field(default="", max_length=64)
    category: str = Field(default="", max_length=100)
    total_copies: int = 1
    available_copies: int = 1
    is_active: bool = True
    school: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_copies(self):
        if self.available_copies > self.total_copies:
            raise ValueError("Available copies cannot exceed total copies.")
        return self


class LibraryBookUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    author: str | None = None
    isbn: str | None = None
    barcode: str | None = None
    category: str | None = None
    total_copies: int | None = None
    available_copies: int | None = None
    is_active: bool | None = None


# ---------- LibraryLoan ----------

class LibraryLoanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    book: uuid.UUID = Field(validation_alias="book_id")
    book_title: str = ""
    student: uuid.UUID = Field(validation_alias="student_id")
    student_name: str = ""
    issued_by: uuid.UUID = Field(validation_alias="issued_by_id")
    issued_by_name: str = ""
    issued_on: date_type
    due_on: date_type
    returned_on: date_type | None
    fine_amount: Decimal
    is_open: bool
    created_at: datetime
    updated_at: datetime


class LibraryLoanCreate(BaseModel):
    book: uuid.UUID
    student: uuid.UUID
    due_on: date_type
    issued_on: date_type = Field(default_factory=date_type.today)
    school: uuid.UUID | None = None


class LibraryLoanUpdate(BaseModel):
    """Matches Django's LibraryLoanSerializer: all writable fields except the
    read_only ones (issued_by, returned_on, fine_amount — those only change via
    return_book())."""
    book: uuid.UUID | None = None
    student: uuid.UUID | None = None
    due_on: date_type | None = None
    issued_on: date_type | None = None


# ---------- Transport ----------

class TransportVehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    registration_no: str
    driver_name: str
    driver_phone: str
    capacity: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TransportVehicleCreate(BaseModel):
    registration_no: str = Field(max_length=30)
    driver_name: str = Field(max_length=150)
    driver_phone: str = Field(default="", max_length=15)
    capacity: int = 40
    is_active: bool = True
    school: uuid.UUID | None = None


class TransportVehicleUpdate(BaseModel):
    registration_no: str | None = None
    driver_name: str | None = None
    driver_phone: str | None = None
    capacity: int | None = None
    is_active: bool | None = None


class TransportRouteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    name: str
    vehicle: uuid.UUID | None = Field(validation_alias="vehicle_id")
    morning_departure: time_type | None
    evening_departure: time_type | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TransportRouteCreate(BaseModel):
    name: str = Field(max_length=120)
    vehicle: uuid.UUID | None = None
    morning_departure: time_type | None = None
    evening_departure: time_type | None = None
    is_active: bool = True
    school: uuid.UUID | None = None


class TransportRouteUpdate(BaseModel):
    name: str | None = None
    vehicle: uuid.UUID | None = None
    morning_departure: time_type | None = None
    evening_departure: time_type | None = None
    is_active: bool | None = None


class TransportStopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    route: uuid.UUID = Field(validation_alias="route_id")
    name: str
    sequence: int
    pickup_time: time_type | None
    created_at: datetime
    updated_at: datetime


class TransportStopCreate(BaseModel):
    route: uuid.UUID
    name: str = Field(max_length=150)
    sequence: int = 1
    pickup_time: time_type | None = None
    school: uuid.UUID | None = None


class TransportStopUpdate(BaseModel):
    route: uuid.UUID | None = None
    name: str | None = None
    sequence: int | None = None
    pickup_time: time_type | None = None


class StudentTransportAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    student: uuid.UUID = Field(validation_alias="student_id")
    route: uuid.UUID = Field(validation_alias="route_id")
    stop: uuid.UUID = Field(validation_alias="stop_id")
    active_from: date_type
    active_until: date_type | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class StudentTransportAssignmentCreate(BaseModel):
    student: uuid.UUID
    route: uuid.UUID
    stop: uuid.UUID
    active_from: date_type = Field(default_factory=date_type.today)
    active_until: date_type | None = None
    is_active: bool = True
    school: uuid.UUID | None = None


class StudentTransportAssignmentUpdate(BaseModel):
    student: uuid.UUID | None = None
    route: uuid.UUID | None = None
    stop: uuid.UUID | None = None
    active_from: date_type | None = None
    active_until: date_type | None = None
    is_active: bool | None = None


# ---------- Inventory ----------

class InventoryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    name: str
    category: str
    sku: str
    quantity: int
    minimum_quantity: int
    unit: str
    location: str
    is_active: bool
    low_stock: bool = False
    created_at: datetime
    updated_at: datetime


class InventoryItemCreate(BaseModel):
    name: str = Field(max_length=160)
    category: str = Field(default="", max_length=100)
    sku: str = Field(default="", max_length=64)
    quantity: int = 0
    minimum_quantity: int = 0
    unit: str = Field(default="unit", max_length=30)
    location: str = Field(default="", max_length=120)
    is_active: bool = True
    school: uuid.UUID | None = None


class InventoryItemUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    sku: str | None = None
    quantity: int | None = None
    minimum_quantity: int | None = None
    unit: str | None = None
    location: str | None = None
    is_active: bool | None = None


class InventoryTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    item: uuid.UUID = Field(validation_alias="item_id")
    kind: str
    quantity: int
    note: str
    recorded_by: uuid.UUID = Field(validation_alias="recorded_by_id")
    recorded_at: datetime
    created_at: datetime
    updated_at: datetime


class InventoryTransactionCreate(BaseModel):
    item: uuid.UUID
    kind: str
    quantity: int = Field(gt=0)
    note: str = Field(default="", max_length=300)
    school: uuid.UUID | None = None


class InventoryTransactionUpdate(BaseModel):
    """Matches Django's InventoryTransactionSerializer: all writable fields
    except the read_only ones (recorded_by, recorded_at). Does NOT re-apply the
    item-quantity adjustment create does — a straight field edit, same as
    Django's plain serializer.save() on PATCH (no perform_update override there)."""
    item: uuid.UUID | None = None
    kind: str | None = None
    quantity: int | None = Field(default=None, gt=0)
    note: str | None = Field(default=None, max_length=300)


# ---------- Payroll ----------

class SalaryStructureOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    employee: uuid.UUID = Field(validation_alias="employee_id")
    monthly_basic: Decimal
    allowances: Decimal
    deductions: Decimal
    effective_from: date_type
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SalaryStructureCreate(BaseModel):
    employee: uuid.UUID
    monthly_basic: Decimal
    allowances: Decimal = Decimal("0")
    deductions: Decimal = Decimal("0")
    effective_from: date_type = Field(default_factory=date_type.today)
    is_active: bool = True
    school: uuid.UUID | None = None


class SalaryStructureUpdate(BaseModel):
    monthly_basic: Decimal | None = None
    allowances: Decimal | None = None
    deductions: Decimal | None = None
    effective_from: date_type | None = None
    is_active: bool | None = None


class PayrollRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    month: date_type
    status: str
    processed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class PayrollRunCreate(BaseModel):
    month: date_type
    school: uuid.UUID | None = None


class PayrollRunUpdate(BaseModel):
    """Matches Django's PayrollRunSerializer: all writable fields except the
    read_only processed_at (that only changes via process())."""
    month: date_type | None = None
    status: str | None = None


class PayslipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    run: uuid.UUID = Field(validation_alias="run_id")
    employee: uuid.UUID = Field(validation_alias="employee_id")
    basic: Decimal
    allowances: Decimal
    deductions: Decimal
    net_pay: Decimal
    created_at: datetime
    updated_at: datetime


class PayslipUpdate(BaseModel):
    """Matches Django's PayslipSerializer: all writable fields except the
    read_only net_pay — a plain field edit doesn't recompute it in Django
    either (no perform_update override there)."""
    run: uuid.UUID | None = None
    employee: uuid.UUID | None = None
    basic: Decimal | None = None
    allowances: Decimal | None = None
    deductions: Decimal | None = None


# ---------- Timetable ----------

class TimetableEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    classroom: uuid.UUID = Field(validation_alias="classroom_id")
    classroom_name: str = ""
    day: int
    day_name: str = ""
    period: int
    start_time: time_type
    end_time: time_type
    subject: uuid.UUID = Field(validation_alias="subject_id")
    subject_name: str = ""
    teacher: uuid.UUID | None = Field(validation_alias="teacher_id")
    teacher_name: str = ""
    room: str
    created_at: datetime
    updated_at: datetime


class TimetableEntryCreate(BaseModel):
    classroom: uuid.UUID
    day: int = Field(ge=1, le=6)
    period: int = Field(gt=0)
    start_time: time_type
    end_time: time_type
    subject: uuid.UUID
    teacher: uuid.UUID | None = None
    room: str = Field(default="", max_length=50)
    school: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("The end time must be after the start time.")
        return self


class TimetableEntryUpdate(BaseModel):
    classroom: uuid.UUID | None = None
    day: int | None = Field(default=None, ge=1, le=6)
    period: int | None = None
    start_time: time_type | None = None
    end_time: time_type | None = None
    subject: uuid.UUID | None = None
    teacher: uuid.UUID | None = None
    room: str | None = None


# ---------- Homework ----------

class HomeworkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    classroom: uuid.UUID = Field(validation_alias="classroom_id")
    classroom_name: str = ""
    subject: uuid.UUID = Field(validation_alias="subject_id")
    subject_name: str = ""
    title: str
    description: str
    assigned_on: date_type
    due_date: date_type
    assigned_by: uuid.UUID | None = Field(validation_alias="assigned_by_id")
    assigned_by_name: str = ""
    created_at: datetime
    updated_at: datetime


class HomeworkCreate(BaseModel):
    classroom: uuid.UUID
    subject: uuid.UUID
    title: str = Field(max_length=200)
    description: str = Field(default="", max_length=5000)
    assigned_on: date_type = Field(default_factory=date_type.today)
    due_date: date_type
    school: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_dates(self):
        if self.due_date < self.assigned_on:
            raise ValueError("The due date must be on or after the assigned date.")
        return self


class HomeworkUpdate(BaseModel):
    classroom: uuid.UUID | None = None
    subject: uuid.UUID | None = None
    title: str | None = None
    description: str | None = None
    assigned_on: date_type | None = None
    due_date: date_type | None = None


# ---------- LeaveRequest ----------

class LeaveRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    applicant: uuid.UUID = Field(validation_alias="applicant_id")
    applicant_name: str = ""
    applicant_role: str
    student: uuid.UUID | None = Field(validation_alias="student_id")
    student_class: str = ""
    from_date: date_type
    to_date: date_type
    reason: str
    status: str
    days: int = 0
    reviewed_by: uuid.UUID | None = Field(validation_alias="reviewed_by_id")
    reviewed_by_name: str = ""
    reviewed_at: datetime | None
    review_note: str
    created_at: datetime
    updated_at: datetime


class LeaveRequestCreate(BaseModel):
    from_date: date_type
    to_date: date_type
    reason: str = Field(max_length=2000)
    school: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_dates(self):
        if self.to_date < self.from_date:
            raise ValueError("The end date must be on or after the start date.")
        return self


class LeaveReviewIn(BaseModel):
    review_note: str = Field(default="", max_length=300)


# ---------- ParentTeacherAppointment ----------

class ParentTeacherAppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    parent: uuid.UUID = Field(validation_alias="parent_id")
    parent_name: str = ""
    teacher: uuid.UUID = Field(validation_alias="teacher_id")
    teacher_name: str = ""
    starts_at: datetime
    ends_at: datetime
    mode: str
    note: str
    status: str
    response_note: str
    created_at: datetime
    updated_at: datetime


class ParentTeacherAppointmentCreate(BaseModel):
    teacher: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    mode: str = "offline"
    note: str = Field(default="", max_length=500)
    school: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_times(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("End time must be after start time.")
        return self


class ParentTeacherAppointmentUpdate(BaseModel):
    status: str | None = None
    response_note: str | None = Field(default=None, max_length=500)
    note: str | None = Field(default=None, max_length=500)


# ---------- Fees ----------

class FeeStructureOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    name: str
    academic_year: uuid.UUID | None = Field(validation_alias="academic_year_id")
    academic_year_name: str = ""
    class_level: str
    amount: Decimal
    due_date: date_type
    description: str
    is_active: bool
    invoice_count: int = 0
    created_at: datetime
    updated_at: datetime


class FeeStructureCreate(BaseModel):
    name: str = Field(max_length=150)
    academic_year: uuid.UUID | None = None
    class_level: str = ""
    amount: Decimal = Field(gt=0)
    due_date: date_type
    description: str = Field(default="", max_length=300)
    is_active: bool = True
    school: uuid.UUID | None = None


class FeeStructureUpdate(BaseModel):
    name: str | None = None
    academic_year: uuid.UUID | None = None
    class_level: str | None = None
    amount: Decimal | None = Field(default=None, gt=0)
    due_date: date_type | None = None
    description: str | None = None
    is_active: bool | None = None


class FeeInvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    student: uuid.UUID = Field(validation_alias="student_id")
    student_name: str = ""
    admission_no: str = ""
    class_level: str = ""
    fee_structure: uuid.UUID | None = Field(validation_alias="fee_structure_id")
    invoice_no: str
    title: str
    amount: Decimal
    discount: Decimal
    fine: Decimal
    due_date: date_type
    notes: str
    total: Decimal = Decimal("0")
    paid: Decimal = Decimal("0")
    balance: Decimal = Decimal("0")
    status: str = "unpaid"
    pending_checkout_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime


class FeeInvoiceCreate(BaseModel):
    student: uuid.UUID
    title: str = Field(max_length=150)
    amount: Decimal = Field(gt=0)
    discount: Decimal = Decimal("0")
    fine: Decimal = Decimal("0")
    due_date: date_type
    notes: str = Field(default="", max_length=300)
    school: uuid.UUID | None = None

    @model_validator(mode="after")
    def _check_discount(self):
        if self.discount < 0 or self.discount > self.amount:
            raise ValueError("Discount must be between 0 and the amount.")
        return self


class FeeInvoiceUpdate(BaseModel):
    student: uuid.UUID | None = None
    title: str | None = None
    amount: Decimal | None = Field(default=None, gt=0)
    discount: Decimal | None = None
    fine: Decimal | None = None
    due_date: date_type | None = None
    notes: str | None = None


class FeeAdjustmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    label: str
    amount: Decimal
    effective_date: date_type
    reference: str


class FeePaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    invoice: uuid.UUID = Field(validation_alias="invoice_id")
    invoice_no: str = ""
    invoice_title: str = ""
    student_name: str = ""
    admission_no: str = ""
    receipt_no: str
    amount: Decimal
    paid_on: date_type
    mode: str
    reference: str
    received_by: uuid.UUID | None = Field(validation_alias="received_by_id")
    received_by_name: str = ""
    school_details: dict = Field(default_factory=dict)
    adjustments: list[FeeAdjustmentOut] = Field(default_factory=list)
    adjustment_total: str = "0.00"
    cashfree_payment: bool = False
    created_at: datetime
    updated_at: datetime


class FeePaymentCreate(BaseModel):
    invoice: uuid.UUID
    amount: Decimal = Field(gt=0)
    paid_on: date_type = Field(default_factory=date_type.today)
    mode: str = "cash"
    reference: str = Field(default="", max_length=100)
    school: uuid.UUID | None = None


class FeeInvoiceSummaryOut(BaseModel):
    invoices: int
    total: Decimal
    collected: Decimal
    due: Decimal
    overdue: int


class GenerateInvoicesOut(BaseModel):
    created: int
    detail: str


# ---------- Fee checkout / adjustments ----------

class CashfreeRefundIn(BaseModel):
    refund_id: str = Field(max_length=100, pattern=r"^[A-Za-z0-9_-]+$")
    reason: str = Field(max_length=250)


class OfflineAdjustmentIn(BaseModel):
    kind: str  # "offline_refund" | "correction"
    amount: Decimal = Field(ge=Decimal("0.01"))
    effective_date: date_type = Field(default_factory=date_type.today)
    reference: str = Field(max_length=100)
    reason: str = Field(max_length=250)

    @model_validator(mode="after")
    def _check_kind(self):
        if self.kind not in ("offline_refund", "correction"):
            raise ValueError("kind must be offline_refund or correction.")
        return self


class RecordAdjustmentOut(BaseModel):
    id: uuid.UUID
    recorded: bool


class CollectionDatesIn(BaseModel):
    start: date_type
    end: date_type

    @model_validator(mode="after")
    def _check_range(self):
        if self.start > self.end:
            raise ValueError("The start date must be on or before the end date.")
        return self


class FeeCheckoutStatusOut(BaseModel):
    checkout_id: uuid.UUID
    status: str
    payment_id: uuid.UUID | None = None
    payment_session_id: str | None = None
    mode: str | None = None

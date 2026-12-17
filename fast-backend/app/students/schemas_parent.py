"""Port of backend/apps/students/parent_portal.py and lifecycle.py's serializers."""
import uuid
from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

DocumentKind = Literal["birth", "prior_record", "address", "other"]
CertificateKind = Literal["transfer", "bonafide"]


class ParentLinkCreateIn(BaseModel):
    student: uuid.UUID
    email: str
    first_name: str = Field(max_length=150)
    last_name: str = ""
    phone: str = ""
    password: str = ""


class ParentOut(BaseModel):
    id: str
    name: str
    email: str
    phone: str


class StudentBriefOut(BaseModel):
    id: str
    name: str
    roll_no: str
    admission_no: str
    class_level: str
    classroom: str


class ParentLinkOut(BaseModel):
    id: str
    is_active: bool
    parent: ParentOut
    student: StudentBriefOut


class DocumentIn(BaseModel):
    kind: DocumentKind
    reference: str = Field(max_length=140)
    verified: bool


class WithdrawalIn(BaseModel):
    left_on: date
    reason: str = Field(max_length=250)


class CertificateIn(BaseModel):
    kind: CertificateKind


class DocumentRecordOut(BaseModel):
    kind: str
    reference: str
    verified: bool


class WithdrawalRecordOut(BaseModel):
    left_on: date
    reason: str


class CertificateRecordOut(BaseModel):
    id: str
    number: str
    kind: str
    issued_on: date
    snapshot: dict


class StudentRecordOut(BaseModel):
    student_name: str
    admission_no: str
    documents: list[DocumentRecordOut]
    withdrawal: WithdrawalRecordOut | None
    certificates: list[CertificateRecordOut]


# ---------------------------------------------------------------- parent portal payload


class ChildProfileOut(BaseModel):
    photo_url: str | None
    date_of_birth: date | None
    gender: str
    blood_group: str
    father_name: str
    mother_name: str
    guardian_phone: str
    student_phone: str
    course: str
    academic_year: str
    section: str


class AttendanceSummaryOut(BaseModel):
    period_days: int
    total: int
    present: int
    percentage: int | None


class AttendanceHistoryItemOut(BaseModel):
    date: date
    status: str
    status_code: str


class ResultItemOut(BaseModel):
    exam: str
    subject: str
    marks: str | None
    absent: bool
    max_marks: int | None
    remarks: str


class TimetableItemOut(BaseModel):
    day: str
    period: int
    start_time: str
    end_time: str
    subject: str
    teacher: str
    room: str


class HomeworkItemOut(BaseModel):
    title: str
    description: str
    subject: str
    assigned_on: date
    due_date: date


class LeaveRequestItemOut(BaseModel):
    from_date: date
    to_date: date
    status: str
    status_code: str
    reason: str
    review_note: str


class FeePaymentItemOut(BaseModel):
    id: str
    receipt_no: str
    paid_on: date | None
    amount: str
    adjustment_total: str
    mode: str


class FeeInvoiceItemOut(BaseModel):
    id: str
    invoice_no: str
    title: str
    amount: str
    paid: str
    balance: str
    due_date: date
    status: str
    payments: list[FeePaymentItemOut]


class FeesSummaryOut(BaseModel):
    total: str
    paid: str
    balance: str
    overdue_invoices: int
    online_payment_enabled: bool
    invoices: list[FeeInvoiceItemOut]


class ExamScheduleItemOut(BaseModel):
    exam: str
    date: date
    start_time: str
    end_time: str
    subject: str
    venue: str


class AdmitCardItemOut(BaseModel):
    exam: str
    exam_start_date: date
    exam_end_date: date
    issued_at: str


class NoticeItemOut(BaseModel):
    title: str
    body: str
    category: str
    publish_on: date
    event_date: date | None


class ChildPortalOut(BaseModel):
    id: str
    name: str
    roll_no: str
    admission_no: str
    class_level: str
    classroom: str
    school_name: str
    profile: ChildProfileOut
    attendance: AttendanceSummaryOut
    attendance_history: list[AttendanceHistoryItemOut]
    results: list[ResultItemOut]
    timetable: list[TimetableItemOut]
    homework: list[HomeworkItemOut]
    leave_requests: list[LeaveRequestItemOut]
    fees: FeesSummaryOut
    exam_schedule: list[ExamScheduleItemOut]
    admit_cards: list[AdmitCardItemOut]
    notices: list[NoticeItemOut]


class ParentPortalOut(BaseModel):
    children: list[ChildPortalOut]

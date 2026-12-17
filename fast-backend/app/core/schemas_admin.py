"""Port of backend/apps/core/views.py's AdminOverviewView/SecurityEventsView/
SecurityAlertsView/SecurityAlertAcknowledgeView + serializers_audit.py's AuditLogSerializer."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class StudentCountsOut(BaseModel):
    total: int
    active: int
    inactive: int
    boys: int
    girls: int
    other: int
    unspecified: int


class TeacherCountsOut(BaseModel):
    total: int
    active: int
    inactive: int


class RegistrationCountsOut(BaseModel):
    students: int
    teachers: int
    total: int


class AcademicsOut(BaseModel):
    academic_years: int
    courses: int
    classrooms: int
    exams: int
    admit_cards: int
    published_results: int


class AttendanceAnalyticsOut(BaseModel):
    records: int
    present: int
    absent: int
    rate: float


class FeesAnalyticsOut(BaseModel):
    invoiced: str
    collected: str
    invoice_count: int


class ResultsAnalyticsOut(BaseModel):
    average_marks: float | None


class AnalyticsOut(BaseModel):
    attendance_last_30_days: AttendanceAnalyticsOut
    fees: FeesAnalyticsOut
    results: ResultsAnalyticsOut


class AdminOverviewOut(BaseModel):
    school_count: int
    students: StudentCountsOut
    teachers: TeacherCountsOut
    pending_registrations: RegistrationCountsOut
    academics: AcademicsOut
    analytics: AnalyticsOut


class SecurityEventOut(BaseModel):
    id: str
    created_at: str
    kind: str
    email: str
    user_id: str | None
    school_id: str | None
    ip_address: str | None
    details: dict


class SecurityEventListOut(BaseModel):
    count: int
    next: str | None
    previous: str | None
    results: list[SecurityEventOut]


class SecurityAlertOut(BaseModel):
    fingerprint: str
    email: str
    ip_address: str | None
    attempts: int
    severity: Literal["critical", "high"]
    window_minutes: int
    acknowledged: bool
    acknowledged_at: str | None
    acknowledgement_note: str


class SecurityAlertListOut(BaseModel):
    count: int
    next: str | None
    previous: str | None
    results: list[SecurityAlertOut]


class SecurityAlertAcknowledgeIn(BaseModel):
    note: str = ""


class SecurityAlertAcknowledgeOut(BaseModel):
    fingerprint: str
    acknowledged: bool
    note: str


class AuditLogOut(BaseModel):
    id: int
    created_at: datetime
    user_email: str | None
    user_name: str
    user_role: str
    school_name: str
    action: str
    model: str
    object_id: str
    changes: dict
    ip_address: str | None


class AuditLogListOut(BaseModel):
    count: int
    next: str | None
    previous: str | None
    results: list[AuditLogOut]

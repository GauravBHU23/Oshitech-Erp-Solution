import secrets
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import OuterRef, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from apps.core.models import BaseModel, TenantModel


class Notice(TenantModel):
    """Notice board / circular / holiday / event."""

    class Category(models.TextChoices):
        NOTICE = "notice", "Notice"
        CIRCULAR = "circular", "Circular"
        HOLIDAY = "holiday", "Holiday"
        EVENT = "event", "Event"
        EXAM = "exam", "Exam"

    class Audience(models.TextChoices):
        ALL = "all", "Everyone"
        STUDENTS = "students", "Students"
        TEACHERS = "teachers", "Teachers"
        STAFF = "staff", "All staff"

    title = models.CharField(max_length=200)
    body = models.TextField(max_length=5000, blank=True)
    category = models.CharField(max_length=10, choices=Category.choices, default=Category.NOTICE)
    audience = models.CharField(max_length=10, choices=Audience.choices, default=Audience.ALL)
    class_level = models.CharField(max_length=2, blank=True, help_text="Blank = all classes")
    event_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    attachment = models.FileField(upload_to="notices/%Y/%m/", blank=True)  # PDF circular / notice
    publish_on = models.DateField(default=timezone.localdate)
    expires_on = models.DateField(null=True, blank=True)
    is_pinned = models.BooleanField(default=False)
    is_public = models.BooleanField(default=False, help_text="Show on the public website homepage")
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-is_pinned", "-publish_on", "-created_at"]

    def __str__(self):
        return self.title


class LibraryBook(TenantModel):
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=160, blank=True)
    isbn = models.CharField(max_length=32, blank=True)
    barcode = models.CharField(max_length=64, blank=True, db_index=True)
    category = models.CharField(max_length=100, blank=True)
    total_copies = models.PositiveIntegerField(default=1)
    available_copies = models.PositiveIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["title", "author"]
        constraints = [models.CheckConstraint(check=models.Q(total_copies__gte=0), name="library_total_nonnegative"), models.CheckConstraint(check=models.Q(available_copies__gte=0), name="library_available_nonnegative")]

    def __str__(self):
        return self.title


class LibraryLoan(TenantModel):
    book = models.ForeignKey(LibraryBook, on_delete=models.PROTECT, related_name="loans")
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="library_loans")
    issued_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="library_loans_issued")
    issued_on = models.DateField(default=timezone.localdate)
    due_on = models.DateField()
    returned_on = models.DateField(null=True, blank=True)
    fine_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ["-issued_on"]
        constraints = [models.UniqueConstraint(fields=["book", "student"], condition=models.Q(returned_on__isnull=True), name="library_one_open_loan")]

    @property
    def is_open(self):
        return self.returned_on is None


class TransportVehicle(TenantModel):
    registration_no = models.CharField(max_length=30)
    driver_name = models.CharField(max_length=150)
    driver_phone = models.CharField(max_length=15, blank=True)
    capacity = models.PositiveIntegerField(default=40)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "registration_no"], name="transport_unique_registration")]


class TransportRoute(TenantModel):
    name = models.CharField(max_length=120)
    vehicle = models.ForeignKey(TransportVehicle, null=True, blank=True, on_delete=models.SET_NULL, related_name="routes")
    morning_departure = models.TimeField(null=True, blank=True)
    evening_departure = models.TimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)


class TransportStop(TenantModel):
    route = models.ForeignKey(TransportRoute, on_delete=models.CASCADE, related_name="stops")
    name = models.CharField(max_length=150)
    sequence = models.PositiveIntegerField(default=1)
    pickup_time = models.TimeField(null=True, blank=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [models.UniqueConstraint(fields=["route", "sequence"], name="transport_unique_stop_sequence")]


class StudentTransportAssignment(TenantModel):
    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="transport_assignments")
    route = models.ForeignKey(TransportRoute, on_delete=models.PROTECT, related_name="assignments")
    stop = models.ForeignKey(TransportStop, on_delete=models.PROTECT, related_name="assignments")
    active_from = models.DateField(default=timezone.localdate)
    active_until = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "route"], condition=models.Q(is_active=True), name="transport_one_active_assignment")]


class InventoryItem(TenantModel):
    name = models.CharField(max_length=160)
    category = models.CharField(max_length=100, blank=True)
    sku = models.CharField(max_length=64, blank=True)
    quantity = models.PositiveIntegerField(default=0)
    minimum_quantity = models.PositiveIntegerField(default=0)
    unit = models.CharField(max_length=30, default="unit")
    location = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "sku"], condition=~models.Q(sku=""), name="inventory_unique_sku")]


class InventoryTransaction(TenantModel):
    class Kind(models.TextChoices):
        IN = "in", "Stock in"
        OUT = "out", "Stock out"
        ADJUSTMENT = "adjustment", "Adjustment"

    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name="transactions")
    kind = models.CharField(max_length=12, choices=Kind.choices)
    quantity = models.PositiveIntegerField()
    note = models.CharField(max_length=300, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="inventory_transactions")
    recorded_at = models.DateTimeField(default=timezone.now)


class SalaryStructure(TenantModel):
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="salary_structures")
    monthly_basic = models.DecimalField(max_digits=12, decimal_places=2)
    allowances = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    deductions = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    effective_from = models.DateField(default=timezone.localdate)
    is_active = models.BooleanField(default=True)


class PayrollRun(TenantModel):
    month = models.DateField(help_text="Use the first day of the payroll month")
    status = models.CharField(max_length=20, default="draft", choices=[("draft", "Draft"), ("processed", "Processed"), ("paid", "Paid")])
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "month"], name="payroll_unique_school_month")]


class Payslip(TenantModel):
    run = models.ForeignKey(PayrollRun, on_delete=models.CASCADE, related_name="payslips")
    employee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payslips")
    basic = models.DecimalField(max_digits=12, decimal_places=2)
    allowances = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    deductions = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0"))
    net_pay = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["run", "employee"], name="payroll_unique_payslip")]


class TimetableEntry(TenantModel):
    class Day(models.IntegerChoices):
        MONDAY = 1, "Monday"
        TUESDAY = 2, "Tuesday"
        WEDNESDAY = 3, "Wednesday"
        THURSDAY = 4, "Thursday"
        FRIDAY = 5, "Friday"
        SATURDAY = 6, "Saturday"

    classroom = models.ForeignKey("academics.ClassRoom", on_delete=models.CASCADE, related_name="timetable")
    day = models.PositiveSmallIntegerField(choices=Day.choices)
    period = models.PositiveSmallIntegerField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="+")
    teacher = models.ForeignKey("teachers.Teacher", null=True, blank=True, on_delete=models.SET_NULL, related_name="timetable")
    room = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ["day", "period"]
        constraints = [models.UniqueConstraint(fields=["classroom", "day", "period"], name="uniq_timetable_slot")]

    def __str__(self):
        return f"{self.get_day_display()} P{self.period} {self.subject}"


class Homework(TenantModel):
    classroom = models.ForeignKey("academics.ClassRoom", on_delete=models.CASCADE, related_name="homework")
    subject = models.ForeignKey("academics.Subject", on_delete=models.CASCADE, related_name="+")
    title = models.CharField(max_length=200)
    description = models.TextField(max_length=5000, blank=True)
    assigned_on = models.DateField(default=timezone.localdate)
    due_date = models.DateField()
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-assigned_on", "-created_at"]

    def __str__(self):
        return self.title


class LeaveRequest(TenantModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="leave_requests")
    applicant_role = models.CharField(max_length=20, editable=False)
    student = models.ForeignKey("students.Student", null=True, blank=True, on_delete=models.CASCADE, related_name="leave_requests")
    from_date = models.DateField()
    to_date = models.DateField()
    reason = models.TextField(max_length=2000)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Leave {self.applicant_id} {self.from_date}"


class FeeStructure(TenantModel):
    name = models.CharField(max_length=150)
    academic_year = models.ForeignKey("academics.AcademicYear", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    class_level = models.CharField(max_length=2, blank=True, help_text="Blank = all classes")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    due_date = models.DateField()
    description = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["due_date", "name"]

    def __str__(self):
        return self.name


def _invoice_no():
    return "INV-" + secrets.token_hex(4).upper()


def _receipt_no():
    return "RCT-" + secrets.token_hex(4).upper()


class FeeInvoice(TenantModel):
    student = models.ForeignKey("students.Student", on_delete=models.CASCADE, related_name="fee_invoices")
    fee_structure = models.ForeignKey(FeeStructure, null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices")
    invoice_no = models.CharField(max_length=20, unique=True, default=_invoice_no, editable=False)
    title = models.CharField(max_length=150)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    fine = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0"))
    due_date = models.DateField()
    notes = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-due_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["student", "fee_structure"], condition=models.Q(fee_structure__isnull=False), name="uniq_invoice_per_structure")
        ]

    @property
    def total(self):
        return (self.amount or 0) - (self.discount or 0) + (self.fine or 0)

    @property
    def paid(self):
        if "_paid_total" in self.__dict__:
            return self._paid_total or Decimal("0")
        received = self.payments.aggregate(total=Sum("amount", default=Decimal("0")))["total"]
        adjusted = FeeAdjustment.objects.filter(payment__invoice=self).aggregate(total=Sum("amount", default=Decimal("0")))["total"]
        return received - adjusted

    @property
    def balance(self):
        return self.total - self.paid

    @property
    def status(self):
        paid = self.paid
        if paid >= self.total:
            return "paid"
        if paid > 0:
            return "partial"
        if self.due_date < timezone.localdate():
            return "overdue"
        return "unpaid"

    def __str__(self):
        return f"{self.invoice_no} {self.title}"


class FeePayment(TenantModel):
    class Mode(models.TextChoices):
        CASH = "cash", "Cash"
        UPI = "upi", "UPI"
        CARD = "card", "Card"
        BANK = "bank", "Bank transfer"
        CHEQUE = "cheque", "Cheque"
        ONLINE = "online", "Online"

    invoice = models.ForeignKey(FeeInvoice, on_delete=models.CASCADE, related_name="payments")
    receipt_no = models.CharField(max_length=20, unique=True, default=_receipt_no, editable=False)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_on = models.DateField(default=timezone.localdate)
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.CASH)
    reference = models.CharField(max_length=100, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-paid_on", "-created_at"]

    def __str__(self):
        return self.receipt_no


class FeeCheckout(BaseModel):
    invoice = models.ForeignKey(FeeInvoice, on_delete=models.PROTECT, related_name="online_checkouts")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    merchant_key = models.CharField(max_length=200)
    customer_phone = models.CharField(max_length=15)
    expires_at = models.DateTimeField()
    closed = models.BooleanField(default=False)
    payment = models.OneToOneField(FeePayment, null=True, on_delete=models.PROTECT, related_name="online_checkout")
    gateway_payment_id = models.CharField(max_length=100, null=True, unique=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["invoice"], condition=models.Q(closed=False), name="uniq_open_fee_checkout"),
        ]

    @property
    def order_id(self):
        return f"fee_{self.id.hex}"


class FeeAdjustment(BaseModel):
    class Kind(models.TextChoices):
        CASHFREE_REFUND = "cashfree_refund", "Cashfree refund"
        OFFLINE_REFUND = "offline_refund", "Refund recorded by school"
        CORRECTION = "correction", "Payment correction"

    payment = models.ForeignKey(FeePayment, on_delete=models.PROTECT, related_name="adjustments")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    effective_date = models.DateField(db_index=True)
    reference = models.CharField(max_length=100)
    reason = models.CharField(max_length=250)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="fee_adjustment_positive_amount"),
            models.UniqueConstraint(fields=["payment", "reference"], name="uniq_fee_adjustment_reference"),
        ]


class ParentTeacherAppointment(TenantModel):
    """Parent meeting request with an explicit approval lifecycle."""
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    parent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="parent_appointments")
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="teacher_appointments")
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField()
    mode = models.CharField(max_length=10, choices=[("online", "Online"), ("offline", "Offline")], default="offline")
    note = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    response_note = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["starts_at"]
        constraints = [models.CheckConstraint(condition=models.Q(ends_at__gt=models.F("starts_at")), name="appointment_end_after_start")]


def with_fee_invoice_totals(invoices):
    money = models.DecimalField(max_digits=12, decimal_places=2)
    payments = FeePayment.objects.filter(invoice_id=OuterRef("pk")).order_by().values("invoice_id")
    adjustments = FeeAdjustment.objects.filter(payment__invoice_id=OuterRef("pk")).order_by().values("payment__invoice_id")
    received = Coalesce(Subquery(payments.annotate(total=Sum("amount")).values("total"), output_field=money), Value(Decimal("0.00")), output_field=money)
    adjusted = Coalesce(Subquery(adjustments.annotate(total=Sum("amount")).values("total"), output_field=money), Value(Decimal("0.00")), output_field=money)
    return invoices.annotate(_paid_total=received - adjusted)

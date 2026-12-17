import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class BaseModel(models.Model):
    """UUID primary key: ID guess/enumeration attack se bachata hai."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantModel(BaseModel):
    """Har school ka data alag: har tenant model me school FK."""

    school = models.ForeignKey(
        "schools.School", on_delete=models.CASCADE, related_name="%(app_label)s_%(class)s_set"
    )

    class Meta:
        abstract = True


class AuditLog(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    school = models.ForeignKey(
        "schools.School", null=True, blank=True, on_delete=models.SET_NULL, related_name="audit_logs"
    )
    action = models.CharField(max_length=50)
    model = models.CharField(max_length=100)
    object_id = models.CharField(max_length=64)
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} {self.model} {self.object_id}"


class SecurityEvent(models.Model):
    """Authentication signals for security monitoring; no secrets are stored."""

    class Kind(models.TextChoices):
        LOGIN_FAILURE = "login_failure", "Login failure"
        ACCOUNT_LOCKED = "account_locked", "Account locked"
        MFA_FAILURE = "mfa_failure", "MFA failure"

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    kind = models.CharField(max_length=32, choices=Kind.choices, db_index=True)
    email = models.EmailField(blank=True, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="security_events")
    school = models.ForeignKey("schools.School", null=True, blank=True, on_delete=models.SET_NULL, related_name="security_events")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["kind", "created_at"], name="security_kind_created_idx"),
            models.Index(fields=["email", "created_at"], name="security_email_created_idx"),
        ]


class SecurityAlertAcknowledgement(models.Model):
    """Super Admin review state for a repeated-login alert fingerprint."""

    fingerprint = models.CharField(max_length=64, unique=True)
    acknowledged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="security_alert_acknowledgements")
    acknowledged_at = models.DateTimeField(auto_now=True)
    note = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["-acknowledged_at"]


class ScheduledReport(TenantModel):
    """School-scoped recurring report delivery configuration."""

    class ReportType(models.TextChoices):
        ATTENDANCE = "attendance", "Attendance"
        FEES = "fees", "Fees"
        RESULTS = "results", "Results"

    class Frequency(models.TextChoices):
        DAILY = "daily", "Daily"
        WEEKLY = "weekly", "Weekly"
        MONTHLY = "monthly", "Monthly"

    report_type = models.CharField(max_length=20, choices=ReportType.choices)
    frequency = models.CharField(max_length=10, choices=Frequency.choices, default=Frequency.WEEKLY)
    recipient_email = models.EmailField()
    next_run_at = models.DateTimeField(db_index=True)
    last_run_at = models.DateTimeField(null=True, blank=True)
    last_status = models.CharField(max_length=20, blank=True)
    last_error = models.CharField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["next_run_at"]
        constraints = [models.UniqueConstraint(fields=["school", "report_type", "recipient_email"], name="uniq_scheduled_report_recipient")]


class SiteVisitor(models.Model):
    """Anonymous unique website visitors; only a one-way browser key hash is stored."""

    visitor_hash = models.CharField(max_length=64, unique=True)
    first_seen = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["first_seen"]


class StudentParentNotification(models.Model):
    """A durable, school-scoped alert delivered in-app and by email."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="student_parent_notifications")
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="student_parent_notifications")
    event_key = models.CharField(max_length=100)
    kind = models.CharField(max_length=20)
    title = models.CharField(max_length=200)
    body = models.CharField(max_length=500)
    href = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    email_sent_at = models.DateTimeField(null=True, blank=True)
    email_attempts = models.PositiveSmallIntegerField(default=0)
    email_error = models.CharField(max_length=200, blank=True)
    # Historical mobile delivery receipts are retained alongside email delivery state.
    mobile_attempted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    mobile_status = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "event_key"], name="uniq_user_notification_event")]
        indexes = [
            models.Index(fields=["user", "created_at"], name="notif_user_created_idx"),
            models.Index(fields=["email_sent_at", "email_attempts"], name="notif_email_pending_idx"),
        ]


class CommunicationMessage(TenantModel):
    """School announcement delivered to a role/class audience."""

    class Audience(models.TextChoices):
        PARENTS = "parents", "Parents"
        TEACHERS = "teachers", "Teachers"
        ALL = "all", "Parents and teachers"

    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sent_communications")
    title = models.CharField(max_length=200)
    body = models.TextField(max_length=5000)
    audience = models.CharField(max_length=10, choices=Audience.choices, default=Audience.PARENTS)
    class_level = models.CharField(max_length=2, blank=True)
    publish_at = models.DateTimeField(default=timezone.now, db_index=True)
    send_email = models.BooleanField(default=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-publish_at", "-created_at"]
        indexes = [models.Index(fields=["school", "publish_at"], name="comm_school_publish_idx")]


class CommunicationRecipient(models.Model):
    message = models.ForeignKey(CommunicationMessage, on_delete=models.CASCADE, related_name="recipients")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="communication_messages")
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["message", "user"], name="uniq_communication_recipient")]
        indexes = [models.Index(fields=["user", "created_at"], name="comm_recipient_user_idx")]


class SupportRequest(BaseModel):
    class Category(models.TextChoices):
        LOGIN = "login", "Login problem"
        BUG = "bug", "Website issue"
        ACCOUNT = "account", "Account help"
        QUESTION = "question", "Question"
        ADMISSION = "admission", "Admission enquiry"
        CONTACT = "contact", "Contact / general enquiry"
        FEES = "fees", "Fees enquiry"
        DEMO = "demo", "Book a demo"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_requests",
    )
    school = models.ForeignKey(
        "schools.School",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_requests",
    )
    name = models.CharField(max_length=150, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField()
    role = models.CharField(max_length=20, blank=True)
    category = models.CharField(max_length=20, choices=Category.choices)
    subject = models.CharField(max_length=160)
    message = models.TextField(max_length=4000)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    chat_token_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    chat_closed_at = models.DateTimeField(null=True, blank=True, db_index=True)
    tracking_token_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_category_display()}: {self.subject}"


class SupportMessage(BaseModel):
    class SenderType(models.TextChoices):
        VISITOR = "visitor", "Visitor"
        STAFF = "staff", "Staff"

    conversation = models.ForeignKey(
        SupportRequest, on_delete=models.CASCADE, related_name="messages"
    )
    sender_type = models.CharField(max_length=10, choices=SenderType.choices)
    sender_name = models.CharField(max_length=150)
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="support_messages",
    )
    body = models.TextField(max_length=4000)

    class Meta:
        ordering = ["created_at", "id"]

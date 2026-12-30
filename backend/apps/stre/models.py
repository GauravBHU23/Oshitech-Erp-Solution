"""STRE (Student Talent Recognition Exam) — school ERP se bilkul alag, apna registration aur admin portal."""
import secrets
import uuid
from decimal import Decimal

from django.db import models, transaction
from django.utils import timezone

from apps.core.demographics import CASTE_CATEGORY_CHOICES, STATE_CHOICES


def _upload(instance, filename, kind):
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "jpg").lower()[:5]
    return f"stre/{instance.exam_id}/{kind}/{uuid.uuid4().hex}.{ext}"


def photo_path(instance, filename):
    return _upload(instance, filename, "photo")


def snapshot_path(instance, filename):
    return _upload(instance.session.registration, filename, "proctor-snapshot")


def signature_path(instance, filename):
    return _upload(instance, filename, "signature")


class StreExam(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200, default="Student Talent Recognition Exam")
    code = models.CharField(max_length=20, unique=True, help_text="Short code used in registration numbers, e.g. STRE26")
    exam_date = models.DateField()
    exam_date_note = models.CharField(max_length=60, blank=True, default="Tentative", help_text="Shown next to the exam date, e.g. Tentative or Confirmed. Leave blank to show only the date.")
    reporting_time = models.TimeField(null=True, blank=True)
    exam_time = models.CharField(max_length=60, blank=True, help_text="e.g. 10:00 AM – 12:00 PM")
    venue = models.TextField(blank=True)
    fee = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0"))
    last_date = models.DateField(help_text="Last date to register")
    registration_open = models.BooleanField(default=True)
    # Default band: admin khud tay karta hai kise admit card issue karna hai
    auto_admit_card = models.BooleanField(
        default=False, help_text="Issue the admit card and email it automatically as soon as the fee is paid"
    )
    instructions = models.TextField(blank=True)
    # Result
    total_marks = models.PositiveSmallIntegerField(default=100)
    merit_count = models.PositiveSmallIntegerField(default=10, help_text="Top ranks that get a Certificate of Merit")
    results_published = models.BooleanField(default=False)
    results_published_at = models.DateTimeField(null=True, blank=True)
    # Online exam: window + duration. Leave both window fields blank to not offer online mode for this exam.
    online_window_start = models.TimeField(null=True, blank=True, help_text="e.g. 09:00 — candidates can start the online exam any time after this")
    online_window_end = models.TimeField(null=True, blank=True, help_text="e.g. 18:00 — candidates must start the online exam before this")
    online_duration_minutes = models.PositiveSmallIntegerField(default=90, help_text="Fixed duration given to each candidate once they start")
    online_exam_open = models.BooleanField(default=False, help_text="Admin switch: signed-in candidates can start the online exam only while this is on")
    admit_card_open = models.BooleanField(default=False, help_text="Admin switch: the public Admit Card link is shown on the website only while this is on")
    section_time_limits = models.JSONField(default=dict, blank=True, help_text="Optional per-section time limits in minutes, keyed by exact section label; the sum must not exceed the online duration")
    negative_marking = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0"), help_text="Marks deducted per wrong answer in the online exam (0 = no negative marking)")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-exam_date"]

    def __str__(self):
        return f"{self.title} ({self.code})"

    @property
    def is_accepting(self):
        return self.registration_open and self.last_date >= timezone.localdate()


    def save(self, *args, **kwargs):
        # The online window is the real exam time; keep the displayed text in step with it.
        from .placeholders import window_label

        label = window_label(self.online_window_start, self.online_window_end)
        if label and label != self.exam_time:
            self.exam_time = label
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = {*kwargs["update_fields"], "exam_time"}
        super().save(*args, **kwargs)


class StreExamSlot(models.Model):
    """Ek exam ke multiple time-slots (e.g. Slot 1: 10 AM, Slot 2: 2 PM). Candidate registration
    ke time ek slot choose karta hai."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    exam = models.ForeignKey(StreExam, on_delete=models.CASCADE, related_name="slots")
    label = models.CharField(max_length=60, help_text="e.g. Slot 1")
    reporting_time = models.TimeField(null=True, blank=True)
    slot_time = models.CharField(max_length=60, blank=True, help_text="e.g. 10:00 AM – 12:00 PM")
    venue = models.TextField(blank=True, help_text="Leave blank to use the exam's main venue")
    is_active = models.BooleanField(default=True, help_text="Show this slot to candidates during registration")

    class Meta:
        ordering = ["label"]

    def __str__(self):
        return f"{self.exam.code} — {self.label}"


class StreSubject(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


def _token():
    return secrets.token_urlsafe(24)


# Class 1-12 ke baad college-level candidates: value "grad"/"pg" DB me, label UI/PDF me
CLASS_LEVEL_CHOICES = [(str(n), f"Class {n}") for n in range(1, 13)] + [
    ("grad", "Graduation"),
    ("pg", "Post-Graduation"),
]
COLLEGE_LEVELS = {"11", "12", "grad", "pg"}
GENDER_CHOICES = [
    ("male", "Male"),
    ("female", "Female"),
    ("other", "Other"),
]
def class_level_label(value):
    return dict(CLASS_LEVEL_CHOICES).get(value, "")


EXAM_MODE_CHOICES = [
    ("offline", "Offline (exam centre)"),
    ("online", "Online (through the website)"),
]

ID_PROOF_CHOICES = [
    ("school_id", "School ID Card"),
    ("college_id", "College ID Card"),
    ("aadhaar", "Aadhaar"),
    ("government_id", "Other Government ID Card"),
]


class StreRegistration(models.Model):
    class Status(models.TextChoices):
        PAYMENT_PENDING = "payment_pending", "Payment pending"
        PAYMENT_SUBMITTED = "payment_submitted", "Payment submitted (verify)"
        PAID = "paid", "Paid"
        ADMIT_CARD_ISSUED = "admit_card_issued", "Admit card issued"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    exam = models.ForeignKey(StreExam, on_delete=models.PROTECT, related_name="registrations")
    slot = models.ForeignKey(StreExamSlot, on_delete=models.SET_NULL, null=True, blank=True, related_name="registrations")
    registration_no = models.CharField(max_length=30, unique=True, editable=False)
    access_token = models.CharField(max_length=64, unique=True, default=_token, editable=False)
    exam_mode = models.CharField(max_length=10, choices=EXAM_MODE_CHOICES, default="offline")

    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    mobile = models.CharField(max_length=10)
    date_of_birth = models.DateField(null=True, blank=True, help_text="Default candidate portal login password (DDMMYYYY), unless password_hash is set")
    password_hash = models.CharField(max_length=128, blank=True, help_text="Set via the forgot-password flow; overrides date-of-birth login once set")
    login_enabled = models.BooleanField(default=False, help_text="Admin-controlled: lets this candidate log in to the candidate portal with registration no. + DOB")
    father_name = models.CharField(max_length=150)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True, default="")
    caste_category = models.CharField(max_length=10, choices=CASTE_CATEGORY_CHOICES, blank=True, default="")
    state_code = models.CharField(max_length=2, choices=STATE_CHOICES, blank=True, default="")
    school_name = models.CharField(max_length=200, blank=True, help_text="School, or college/university for Class 11+ candidates")
    class_level = models.CharField(max_length=4, blank=True, choices=CLASS_LEVEL_CHOICES)
    address = models.TextField(max_length=500, blank=True)
    subject = models.CharField(max_length=100)
    subject_interest = models.TextField(max_length=1000, blank=True)
    interests = models.JSONField(default=list, blank=True)
    aim_of_life = models.TextField(max_length=1000)
    aadhaar_encrypted = models.TextField(blank=True)
    aadhaar_last4 = models.CharField(max_length=4, blank=True)
    id_proof_type = models.CharField(max_length=20, choices=ID_PROOF_CHOICES, blank=True, default="")
    id_proof_number_encrypted = models.TextField(blank=True, default="")
    id_proof_number_last4 = models.CharField(max_length=4, blank=True, default="")
    photo = models.FileField(upload_to=photo_path)
    signature = models.FileField(upload_to=signature_path)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PAYMENT_PENDING, db_index=True)
    amount = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("0"))
    payment_method = models.CharField(max_length=20, blank=True)  # razorpay / upi / free / offline
    payment_reference = models.CharField(max_length=100, blank=True)
    razorpay_order_id = models.CharField(max_length=60, blank=True)
    razorpay_payment_id = models.CharField(max_length=60, blank=True)
    gateway_order_id = models.CharField(max_length=60, blank=True, db_index=True)  # Cashfree order id
    gateway_payment_id = models.CharField(max_length=60, blank=True)
    payment_attempts = models.PositiveSmallIntegerField(default=0)
    last_payment_status = models.CharField(max_length=20, blank=True)  # started / failed / pending / cancelled
    last_payment_error = models.CharField(max_length=300, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    roll_no = models.CharField(max_length=30, blank=True, db_index=True)
    admit_card_issued_at = models.DateTimeField(null=True, blank=True)
    admit_card_sent_at = models.DateTimeField(null=True, blank=True)
    admin_note = models.CharField(max_length=300, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["exam", "email"], name="stre_one_registration_per_email"),
            models.UniqueConstraint(fields=["exam", "mobile"], name="stre_one_registration_per_mobile"),
        ]
        # stre_reg_pending_cashfree_idx: physically created by migration 0017 via
        # AddIndexConcurrently, declared here only so makemigrations stops proposing
        # to drop it (see migration 0018a's SeparateDatabaseAndState comment).
        indexes = [
            models.Index(
                fields=["payment_method", "-updated_at"],
                name="stre_reg_pending_cashfree_idx",
                condition=models.Q(status="payment_pending") & ~models.Q(gateway_order_id=""),
            ),
        ]

    def __str__(self):
        return f"{self.registration_no} {self.full_name}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_paid(self):
        return self.status in (self.Status.PAID, self.Status.ADMIT_CARD_ISSUED)

    @property
    def is_authenticated(self):
        """Duck-types the Django User/AnonymousUser contract — DRF's throttling and
        permission internals call this on request.user regardless of its real type,
        when a StreRegistration is set as request.user by StreCandidateJWTAuthentication."""
        return True

    def save(self, *args, **kwargs):
        if not self.registration_no:
            # Upload paths use the exam id and a UUID, never the sequence.
            # Do disk I/O before serializing concurrent inserts on the exam.
            written = []
            try:
                for upload in (self.photo, self.signature):
                    if upload and not upload._committed:
                        upload.save(upload.name, upload.file, save=False)
                        written.append(upload)
                # Lock the parent exam so two simultaneous registrations cannot
                # reserve the same next number before the unique constraint runs.
                with transaction.atomic():
                    exam = StreExam.objects.select_for_update().get(pk=self.exam_id)
                    last = StreRegistration.objects.filter(exam_id=self.exam_id).order_by("-created_at").values_list("registration_no", flat=True).first()
                    seq = int(last.rsplit("-", 1)[-1]) + 1 if last else 1
                    while StreRegistration.objects.filter(registration_no=f"{exam.code}-{seq:06d}").exists():
                        seq += 1
                    self.registration_no = f"{exam.code}-{seq:06d}"
                    super().save(*args, **kwargs)
            except Exception:
                self.registration_no = ""
                for upload in written:
                    upload.delete(save=False)
                raise
            return
        super().save(*args, **kwargs)

    def mark_paid(self, method, reference=""):
        # Roll number ab payment par hi ban jaata hai; admit card tabhi 'issued' jab admin (ya auto setting) issue kare
        self.status = self.Status.ADMIT_CARD_ISSUED if self.admit_card_issued_at else self.Status.PAID
        self.payment_method = method
        if reference:
            self.payment_reference = reference
        self.paid_at = timezone.now()
        self.save()



class StreEmailLog(models.Model):
    """Har STRE email ka record: fail ho to admin dobara bhej sake."""

    class Kind(models.TextChoices):
        REGISTRATION = "registration", "Registration received"
        PAYMENT = "payment", "Payment confirmed"
        ADMIT_CARD = "admit_card", "Admit card"
        RESULT = "result", "Result"
        ANNOUNCEMENT = "announcement", "Announcement"
        FEEDBACK_REQUEST = "feedback_request", "Feedback request"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    registration = models.ForeignKey(StreRegistration, on_delete=models.CASCADE, related_name="email_logs")
    batch = models.UUIDField(null=True, blank=True, db_index=True)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    subject = models.CharField(max_length=200, blank=True)
    message = models.TextField(blank=True, max_length=5000)  # announcement ka text
    to_email = models.EmailField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED, db_index=True)
    error = models.CharField(max_length=500, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.kind} -> {self.to_email} ({self.status})"


class StreSupportTicket(models.Model):
    """Candidate ki samasya (support request) — STRE admin solve karta hai."""

    class Category(models.TextChoices):
        CORRECTION = "correction", "Correction in my registration"
        PAYMENT = "payment", "Payment problem"
        ADMIT_CARD = "admit_card", "Admit card problem"
        OTHER = "other", "Other question"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_PROGRESS = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ticket_no = models.CharField(max_length=20, unique=True, editable=False)
    registration = models.ForeignKey(StreRegistration, null=True, blank=True, on_delete=models.SET_NULL, related_name="support_tickets")
    registration_no = models.CharField(max_length=30, blank=True)
    name = models.CharField(max_length=150)
    email = models.EmailField()
    mobile = models.CharField(max_length=10)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    subject = models.CharField(max_length=160)
    message = models.TextField(max_length=3000)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    admin_reply = models.TextField(max_length=3000, blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.ticket_no:
            with transaction.atomic():
                counter = StreSupportTicketCounter.objects.select_for_update().get(name="tickets")
                self.ticket_no = f"STRE-T{counter.next_value:05d}"
                counter.next_value += 1
                counter.save(update_fields=["next_value"])
                super().save(*args, **kwargs)
            return
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.ticket_no} {self.subject}"


class StreSupportTicketCounter(models.Model):
    """Single transactional counter for unique, sequential support ticket numbers."""

    name = models.CharField(max_length=20, primary_key=True)
    next_value = models.PositiveBigIntegerField(default=1)


class StreNotice(models.Model):
    """STRE notices: registration / status page aur home page par dikhte hain."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=200)
    body = models.TextField(max_length=3000, blank=True)
    attachment = models.FileField(upload_to="stre/notices/%Y/%m/", blank=True)  # PDF (syllabus, notice waghera)
    is_pinned = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    publish_on = models.DateField(default=timezone.localdate)
    expires_on = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_pinned", "-publish_on", "-created_at"]

    def __str__(self):
        return self.title


class StreEmailOtp(models.Model):
    """Registration se pehle email verify karne ka OTP (hash me save hota hai)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(db_index=True)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    verified = models.BooleanField(default=False)
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class StreCaptcha(models.Model):
    """Status / admit card ke liye captcha (ek baar use)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    answer_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)



TOPPER_AWARDS = {1: "First Topper Certificate", 2: "Second Topper Certificate", 3: "Third Topper Certificate"}


def _certificate_code():
    return secrets.token_hex(5).upper()


class StreResult(models.Model):
    """Ek candidate ka result. Rank publish par (aur baad me har badlav par) apne aap nikalti hai."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    registration = models.OneToOneField(StreRegistration, on_delete=models.CASCADE, related_name="result")
    exam = models.ForeignKey(StreExam, on_delete=models.CASCADE, related_name="results")
    marks = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    correct_answers = models.PositiveSmallIntegerField(null=True, blank=True)
    wrong_answers = models.PositiveSmallIntegerField(null=True, blank=True)
    unanswered_answers = models.PositiveSmallIntegerField(null=True, blank=True)
    accuracy = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    is_absent = models.BooleanField(default=False)
    rank = models.PositiveIntegerField(null=True, blank=True)
    percentile = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    certificate_code = models.CharField(max_length=12, unique=True, default=_certificate_code, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["rank", "-marks"]

    @property
    def percentage(self):
        if self.marks is None or not self.exam.total_marks:
            return None
        return round(float(self.marks) * 100 / self.exam.total_marks, 2)

    @property
    def award(self):
        if self.is_absent or self.marks is None:
            return ""
        # Ranks 1-3 are the toppers; a top rank with 0 marks is not a topper.
        if self.rank in TOPPER_AWARDS and self.marks > 0:
            return TOPPER_AWARDS[self.rank]
        return "Certificate of Participation"


class StreQuestion(models.Model):
    """Ek MCQ, exam ke question bank me. Shuffling serve-time par hoti hai —
    is `order` field ko admin ke authored order ke liye use karo, candidate
    ko dikhne wala order alag (StreExamSession.question_order) me store hota hai."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    exam = models.ForeignKey(StreExam, on_delete=models.CASCADE, related_name="questions")
    subject = models.CharField(max_length=100, blank=True, default="", help_text="Blank means shared across all subjects")
    class_band = models.CharField(max_length=10, default="all", choices=[("all", "All classes"), ("3-5", "Classes 3–5"), ("6-8", "Classes 6–8"), ("9-12", "Classes 9–12"), ("higher", "Graduation / post-graduation")])
    section = models.CharField(max_length=100, default="General")
    text = models.TextField()
    marks = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("1"))
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, help_text="Inactive questions are kept for history but not served to candidates")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "created_at"]

    def __str__(self):
        return self.text[:60]


class StreQuestionOption(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    question = models.ForeignKey(StreQuestion, on_delete=models.CASCADE, related_name="options")
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.text[:60]


class StreExamSession(models.Model):
    """Ek online candidate ka exam attempt — timer/state machine. Sirf tab banta
    hai jab registration.exam_mode == 'online'. started_at/ends_at server par
    fix ho jaate hain taaki client clock ya disconnect se deadline na badle."""

    class Status(models.TextChoices):
        NOT_STARTED = "not_started", "Not started"
        IN_PROGRESS = "in_progress", "In progress"
        SUBMITTED = "submitted", "Submitted"
        AUTO_SUBMITTED = "auto_submitted", "Auto-submitted (time over)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    registration = models.OneToOneField(StreRegistration, on_delete=models.CASCADE, related_name="exam_session")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NOT_STARTED, db_index=True)
    system_check_passed_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True, db_index=True)
    issue_reported_at = models.DateTimeField(null=True, blank=True, db_index=True)
    issue_note = models.CharField(max_length=500, blank=True)
    issue_resolved_at = models.DateTimeField(null=True, blank=True)
    warning_count = models.PositiveSmallIntegerField(default=0)
    warnings = models.JSONField(default=list, blank=True, help_text="Suspicious-activity warnings seen by the exam page: [{kind, at}]")
    auto_submit_reason = models.CharField(max_length=120, blank=True)
    question_order = models.JSONField(default=list, blank=True, help_text="This candidate's shuffled question id order, fixed once at start")
    section_plan = models.JSONField(default=list, blank=True, help_text="Server-authoritative timed section plan fixed when this candidate starts")
    score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.registration.registration_no} session ({self.status})"


class StreExamAttendance(models.Model):
    """One exam-day attendance record per submitted STRE application."""

    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        ABSENT = "absent", "Absent"

    class Source(models.TextChoices):
        ONLINE = "online", "Online exam started"
        ADMIN = "admin", "Marked by admin"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    registration = models.OneToOneField(StreRegistration, on_delete=models.CASCADE, related_name="attendance")
    status = models.CharField(max_length=10, choices=Status.choices)
    source = models.CharField(max_length=10, choices=Source.choices)
    marked_at = models.DateTimeField(default=timezone.now, db_index=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["registration__registration_no"]


class StreProctorSnapshot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(StreExamSession, on_delete=models.CASCADE, related_name="snapshots")
    image = models.FileField(upload_to=snapshot_path)
    captured_at = models.DateTimeField(auto_now_add=True)


class StreExamAnswer(models.Model):
    """Ek candidate ka answer, ek question ke liye, ek session ke andar.
    Auto-save ka unit — update_or_create(session, question) naturally idempotent
    hai, isliye reconnect/resume safe hai."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(StreExamSession, on_delete=models.CASCADE, related_name="answers")
    question = models.ForeignKey(StreQuestion, on_delete=models.PROTECT, related_name="answers")
    selected_option = models.ForeignKey(StreQuestionOption, on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    option_order = models.JSONField(default=list, blank=True, help_text="This candidate's shuffled option id order for this question, fixed once at start")
    answered_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["session", "question"], name="stre_one_answer_per_question_per_session"),
        ]

    def __str__(self):
        return f"{self.session_id} -> {self.question_id}"


class StreFeedback(models.Model):
    """Online exam complete hone ke baad candidate se liya gaya feedback —
    ek baar hi bharta hai, email me diye link se (token-authenticated, login nahi)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    registration = models.OneToOneField(StreRegistration, on_delete=models.CASCADE, related_name="feedback")
    rating = models.PositiveSmallIntegerField(help_text="Overall exam experience, 1 (poor) to 5 (excellent)")
    design_rating = models.PositiveSmallIntegerField(help_text="Exam portal's design/ease of use, 1 to 5")
    comments = models.TextField(blank=True, max_length=2000)
    submitted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feedback from {self.registration.registration_no}"

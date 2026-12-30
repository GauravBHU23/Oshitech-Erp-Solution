"""Port of backend/apps/stre/serializers.py's Pydantic equivalents. Views/routers
(Phase 2/3) build on these; file-upload validation (photo/signature) stays in the
router since it needs the UploadFile/async I/O that app/core/files.py provides."""
import uuid
from datetime import date as date_type
from datetime import datetime
from datetime import time as time_type
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.demographics import CASTE_CATEGORY_LABELS, STATE_LABELS
from app.core.validators import normalize_mobile, validate_person_name
from app.stre.models import CLASS_LEVEL_LABELS, GENDER_CHOICES, StreRegistration, StreSupportTicket

ID_PROOF_TYPES = {"school_id", "college_id", "aadhaar", "government_id"}

INTEREST_OPTIONS = [
    "Game Development", "App Development", "Web Development", "Artificial Intelligence", "Robotics",
    "Coding / Programming", "Science Experiments", "Mathematics Olympiad", "Drawing & Painting", "Music",
    "Dance", "Sports", "Reading & Writing", "Public Speaking / Debate", "Photography", "Quiz",
]
GENDER_VALUES = {value for value, _ in GENDER_CHOICES}


def _capitalize_initials(value: str) -> str:
    result = []
    capitalize_next = True
    for char in value:
        if capitalize_next and char.isalpha():
            result.append(char.upper())
            capitalize_next = False
        else:
            result.append(char)
        if char.isspace() or char in "-'’":
            capitalize_next = True
    return "".join(result)


# ---------------------------------------------------------------- exam / slot / subject


class StreExamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    code: str
    exam_date: date_type
    exam_date_note: str = ""
    reporting_time: time_type | None
    exam_time: str
    venue: str
    fee: Decimal
    last_date: date_type
    registration_open: bool
    auto_admit_card: bool
    instructions: str
    total_marks: int
    negative_marking: Decimal = Decimal("0")
    merit_count: int
    results_published: bool
    results_published_at: datetime | None
    online_window_start: time_type | None = None
    online_window_end: time_type | None = None
    online_duration_minutes: int = 90
    online_exam_open: bool = False
    admit_card_open: bool = False
    section_time_limits: dict[str, int] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime
    registration_count: int = 0
    is_accepting: bool = False
    label: str = ""


class StreExamCreate(BaseModel):
    title: str = Field(default="Student Talent Recognition Exam", max_length=200)
    code: str = Field(max_length=20)
    exam_date: date_type
    exam_date_note: str = Field(default="Tentative", max_length=60)
    reporting_time: time_type | None = None
    exam_time: str = Field(default="", max_length=60)
    venue: str = ""
    fee: Decimal = Decimal("0")
    last_date: date_type
    registration_open: bool = True
    auto_admit_card: bool = False
    instructions: str = ""
    total_marks: int = 100
    negative_marking: Decimal = Decimal("0")
    merit_count: int = 10
    online_window_start: time_type | None = None
    online_window_end: time_type | None = None
    online_duration_minutes: int = 90
    online_exam_open: bool = False
    admit_card_open: bool = False
    section_time_limits: dict[str, int] = Field(default_factory=dict)

    @field_validator("section_time_limits")
    @classmethod
    def _validate_section_times(cls, value: dict[str, int]) -> dict[str, int]:
        clean: dict[str, int] = {}
        for label, minutes in value.items():
            if not str(label).strip() or isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= 180:
                raise ValueError("Each section needs a label and a whole-number time from 1 to 180 minutes.")
            clean[str(label).strip()] = minutes
        return clean

    @field_validator("code")
    @classmethod
    def _validate_code(cls, value: str) -> str:
        value = value.strip().upper()
        if not value.isalnum():
            raise ValueError("Use letters and numbers only, e.g. STRE26.")
        return value

    @field_validator("fee")
    @classmethod
    def _validate_fee(cls, value: Decimal) -> Decimal:
        if value < 0:
            raise ValueError("Fee cannot be negative.")
        return value

    @field_validator("negative_marking")
    @classmethod
    def _validate_negative_marking(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and value < 0:
            raise ValueError("Negative marking cannot be below 0. Use 0 for no negative marking.")
        return value

    @model_validator(mode="after")
    def _check_dates(self):
        if self.last_date > self.exam_date:
            raise ValueError("The last date to register must be on or before the exam date.")
        if sum(self.section_time_limits.values()) > self.online_duration_minutes:
            raise ValueError("The sum of section times cannot exceed the online exam duration.")
        return self


class StreExamUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    code: str | None = Field(default=None, max_length=20)
    exam_date: date_type | None = None
    exam_date_note: str | None = Field(default=None, max_length=60)
    reporting_time: time_type | None = None
    exam_time: str | None = Field(default=None, max_length=60)
    venue: str | None = None
    fee: Decimal | None = None
    last_date: date_type | None = None
    registration_open: bool | None = None
    auto_admit_card: bool | None = None
    instructions: str | None = None
    total_marks: int | None = None
    negative_marking: Decimal | None = None
    merit_count: int | None = None
    online_window_start: time_type | None = None
    online_window_end: time_type | None = None
    online_duration_minutes: int | None = None
    online_exam_open: bool | None = None
    admit_card_open: bool | None = None
    section_time_limits: dict[str, int] | None = None

    @field_validator("code")
    @classmethod
    def _validate_code(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip().upper()
        if not value.isalnum():
            raise ValueError("Use letters and numbers only, e.g. STRE26.")
        return value

    @field_validator("fee")
    @classmethod
    def _validate_fee(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and value < 0:
            raise ValueError("Fee cannot be negative.")
        return value

    @field_validator("negative_marking")
    @classmethod
    def _validate_negative_marking(cls, value: Decimal | None) -> Decimal | None:
        if value is not None and value < 0:
            raise ValueError("Negative marking cannot be below 0. Use 0 for no negative marking.")
        return value

    @field_validator("section_time_limits")
    @classmethod
    def _validate_section_time_limits(cls, value: dict[str, int] | None) -> dict[str, int] | None:
        if value is None:
            return value
        clean: dict[str, int] = {}
        for label, minutes in value.items():
            if not str(label).strip() or isinstance(minutes, bool) or not isinstance(minutes, int) or not 1 <= minutes <= 180:
                raise ValueError("Each section needs a label and a whole-number time from 1 to 180 minutes.")
            clean[str(label).strip()] = minutes
        return clean


class StreExamSlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    exam_id: uuid.UUID
    label: str
    reporting_time: time_type | None
    slot_time: str
    venue: str
    is_active: bool


class StreExamSlotCreate(BaseModel):
    exam_id: uuid.UUID
    label: str = Field(max_length=60)
    reporting_time: time_type | None = None
    slot_time: str = Field(default="", max_length=60)
    venue: str = ""
    is_active: bool = True

    @field_validator("label")
    @classmethod
    def _normalize_label(cls, value: str) -> str:
        return " ".join(value.split())


class StreExamSlotUpdate(BaseModel):
    exam_id: uuid.UUID | None = None
    label: str | None = Field(default=None, max_length=60)
    reporting_time: time_type | None = None
    slot_time: str | None = Field(default=None, max_length=60)
    venue: str | None = None
    is_active: bool | None = None

    @field_validator("label")
    @classmethod
    def _normalize_label(cls, value: str | None) -> str | None:
        return " ".join(value.split()) if value is not None else value


class StreSubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_active: bool


class StreSubjectCreate(BaseModel):
    name: str = Field(max_length=100)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def _normalize_name(cls, value: str) -> str:
        return " ".join(value.split())


class StreSubjectUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def _normalize_name(cls, value: str | None) -> str | None:
        return " ".join(value.split()) if value is not None else value


# ---------------------------------------------------------------- registration


class StreRegistrationCreate(BaseModel):
    """Mirrors StreRegistrationCreateSerializer. The router still has to pull
    photo/signature out of multipart form data separately (UploadFile isn't a
    JSON-compatible Pydantic field in this codebase's upload pattern — see
    app/core/files.py); this model covers every other field + its validation."""

    first_name: str = Field(max_length=100)
    last_name: str = Field(max_length=100)
    email: EmailStr
    mobile: str = Field(max_length=16)
    date_of_birth: date_type
    father_name: str = Field(max_length=150)
    gender: str
    caste_category: str
    state_code: str
    school_name: str = Field(max_length=200)
    class_level: str
    address: str = Field(max_length=500)
    subject: str = Field(max_length=100)
    subject_interest: str = Field(default="", max_length=1000)
    interests: list[str] = Field(max_length=15)
    aim_of_life: str = Field(max_length=1000)
    id_proof_type: str | None = None
    id_proof_number: str | None = Field(default=None, max_length=100)
    aadhaar_number: str | None = None  # backwards compatibility for existing API clients
    slot: uuid.UUID | None = None
    email_token: str = ""
    exam_mode: str = "offline"

    @field_validator("date_of_birth")
    @classmethod
    def _validate_date_of_birth(cls, value: date_type) -> date_type:
        today = datetime.now().date()
        if value >= today:
            raise ValueError("Date of birth must be in the past.")
        if today.year - value.year > 100:
            raise ValueError("Enter a valid date of birth.")
        return value

    @field_validator("exam_mode")
    @classmethod
    def _validate_exam_mode(cls, value: str) -> str:
        if value not in ("offline", "online"):
            raise ValueError("Select a valid exam mode.")
        return value

    @field_validator("first_name", "last_name", "father_name")
    @classmethod
    def _validate_names(cls, value: str) -> str:
        return validate_person_name(value)

    @field_validator("school_name")
    @classmethod
    def _validate_school_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("Enter your school's full name.")
        return value

    @field_validator("address")
    @classmethod
    def _validate_address(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Enter your full address (house, area, city, PIN code).")
        return value

    @field_validator("mobile")
    @classmethod
    def _validate_mobile(cls, value: str) -> str:
        normalized = normalize_mobile(value)
        if not normalized:
            raise ValueError("This field is required.")
        return normalized

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("gender")
    @classmethod
    def _validate_gender(cls, value: str) -> str:
        if value not in GENDER_VALUES:
            raise ValueError("Select a valid gender.")
        return value

    @field_validator("caste_category")
    @classmethod
    def _validate_caste_category(cls, value: str) -> str:
        if value not in CASTE_CATEGORY_LABELS:
            raise ValueError("Select a valid caste category.")
        return value

    @field_validator("state_code")
    @classmethod
    def _validate_state_code(cls, value: str) -> str:
        if value not in STATE_LABELS:
            raise ValueError("Select a valid state.")
        return value

    @field_validator("class_level")
    @classmethod
    def _validate_class_level(cls, value: str) -> str:
        if value in {"1", "2"}:
            raise ValueError("STRE registration starts at Class 3.")
        if value not in CLASS_LEVEL_LABELS:
            raise ValueError("Select your class or qualification.")
        return value

    @field_validator("subject")
    @classmethod
    def _validate_subject(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Select or type a subject.")
        return value

    @field_validator("interests")
    @classmethod
    def _validate_interests(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen_lower: list[str] = []
        for item in value:
            item = " ".join(item.split())
            if item and item.lower() not in seen_lower:
                cleaned.append(item)
                seen_lower.append(item.lower())
        if not cleaned:
            raise ValueError("Choose at least one interest or skill.")
        return cleaned

    @field_validator("aim_of_life")
    @classmethod
    def _validate_aim_of_life(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 5:
            raise ValueError("Please write a few words about your aim in life.")
        return value

    @field_validator("aadhaar_number")
    @classmethod
    def _validate_aadhaar(cls, value: str) -> str:
        if value is not None and not (len(value) == 12 and value.isdigit()):
            raise ValueError("Aadhaar number must have exactly 12 digits.")
        return value

    @model_validator(mode="after")
    def _capitalize_text_fields(self):
        legacy_aadhaar = (self.aadhaar_number or "").strip()
        if not self.id_proof_type and legacy_aadhaar:
            self.id_proof_type = "aadhaar"
        if not (self.id_proof_number or "").strip() and legacy_aadhaar:
            self.id_proof_number = legacy_aadhaar
        if self.id_proof_type not in ID_PROOF_TYPES:
            raise ValueError("Select an identity document type.")
        self.id_proof_number = (self.id_proof_number or "").strip()
        if not self.id_proof_number:
            raise ValueError("Enter the identity document number.")
        if self.id_proof_type == "aadhaar" and not (len(self.id_proof_number) == 12 and self.id_proof_number.isdigit()):
            raise ValueError("Aadhaar number must have exactly 12 digits.")
        for field in ("first_name", "last_name", "father_name", "school_name", "address", "subject", "subject_interest", "aim_of_life"):
            setattr(self, field, _capitalize_initials(getattr(self, field)))
        self.interests = [_capitalize_initials(item) for item in self.interests]
        return self


class StrePublicRegistrationOut(BaseModel):
    """Mirrors StrePublicRegistrationSerializer — built by the router from the
    ORM row + its exam/slot (from_attributes alone can't reach across relations
    the way DRF's `source=` can), not decoded directly from the SQLAlchemy model."""

    results_published: bool
    registration_no: str
    access_token: str
    full_name: str
    email: str
    mobile: str
    subject: str
    exam_title: str
    exam_date: date_type
    status: str
    status_label: str
    amount: Decimal
    payment_method: str
    payment_reference: str
    paid_at: datetime | None
    roll_no: str
    admit_card_issued_at: datetime | None
    created_at: datetime
    payment_attempts: int
    last_payment_status: str
    last_payment_error: str
    slot_label: str = ""
    slot_time: str = ""
    exam_mode: str = "offline"


def stre_public_registration_out(reg: StreRegistration, exam, slot=None) -> StrePublicRegistrationOut:
    return StrePublicRegistrationOut(
        results_published=exam.results_published, registration_no=reg.registration_no, access_token=reg.access_token,
        full_name=reg.full_name, email=reg.email, mobile=reg.mobile, subject=reg.subject, exam_title=exam.title,
        exam_date=exam.exam_date, status=reg.status, status_label=reg.status_label(), amount=reg.amount,
        payment_method=reg.payment_method, payment_reference=reg.payment_reference, paid_at=reg.paid_at,
        roll_no=reg.roll_no, admit_card_issued_at=reg.admit_card_issued_at, created_at=reg.created_at,
        payment_attempts=reg.payment_attempts, last_payment_status=reg.last_payment_status,
        last_payment_error=reg.last_payment_error, slot_label=slot.label if slot else "", slot_time=slot.slot_time if slot else "",
        exam_mode=reg.exam_mode,
    )


class StreAdminRegistrationOut(BaseModel):
    """Mirrors StreAdminRegistrationSerializer (Meta.exclude = aadhaar_encrypted,
    access_token, photo, signature — replaced here with masked aadhaar + file URLs)."""

    id: uuid.UUID
    exam_id: uuid.UUID
    exam_title: str
    slot_id: uuid.UUID | None
    slot_label: str = ""
    registration_no: str
    first_name: str
    last_name: str
    full_name: str
    email: str
    mobile: str
    date_of_birth: date_type | None = None
    login_enabled: bool = False
    father_name: str
    gender: str
    gender_label: str
    caste_category: str
    caste_category_label: str
    state_code: str
    state_label: str
    school_name: str
    class_level: str
    address: str
    subject: str
    subject_interest: str
    interests: list[str]
    aim_of_life: str
    id_proof_type: str = ""
    id_proof_number: str = ""
    aadhaar_number: str = ""
    photo_url: str | None = None
    signature_url: str | None = None
    status: str
    status_label: str
    amount: Decimal
    payment_method: str
    payment_reference: str
    razorpay_order_id: str
    razorpay_payment_id: str
    gateway_order_id: str
    gateway_payment_id: str
    payment_attempts: int
    last_payment_status: str
    last_payment_error: str
    paid_at: datetime | None
    roll_no: str
    admit_card_issued_at: datetime | None
    admit_card_sent_at: datetime | None
    admin_note: str
    created_at: datetime
    updated_at: datetime
    exam_mode: str = "offline"


def stre_admin_registration_out(reg: StreRegistration, exam, slot=None, *, aadhaar_number: str = "", id_proof_type: str = "", id_proof_number: str = "") -> StreAdminRegistrationOut:
    from app.core.demographics import CASTE_CATEGORY_LABELS as _CASTE, STATE_LABELS as _STATE

    gender_labels = dict(GENDER_CHOICES)
    return StreAdminRegistrationOut(
        id=reg.id, exam_id=reg.exam_id, exam_title=exam.title, slot_id=reg.slot_id, slot_label=slot.label if slot else "",
        registration_no=reg.registration_no, first_name=reg.first_name, last_name=reg.last_name, full_name=reg.full_name,
        email=reg.email, mobile=reg.mobile, date_of_birth=reg.date_of_birth, login_enabled=reg.login_enabled,
        father_name=reg.father_name, gender=reg.gender,
        gender_label=gender_labels.get(reg.gender, reg.gender), caste_category=reg.caste_category,
        caste_category_label=_CASTE.get(reg.caste_category, reg.caste_category), state_code=reg.state_code,
        state_label=_STATE.get(reg.state_code, reg.state_code), school_name=reg.school_name, class_level=reg.class_level,
        address=reg.address, subject=reg.subject, subject_interest=reg.subject_interest, interests=list(reg.interests or []),
        aim_of_life=reg.aim_of_life, id_proof_type=id_proof_type, id_proof_number=id_proof_number, aadhaar_number=aadhaar_number,
        photo_url=f"/api/v1/stre/admin/registrations/{reg.id}/file/photo/" if reg.photo else None,
        signature_url=f"/api/v1/stre/admin/registrations/{reg.id}/file/signature/" if reg.signature else None,
        status=reg.status, status_label=reg.status_label(), amount=reg.amount, payment_method=reg.payment_method,
        payment_reference=reg.payment_reference, razorpay_order_id=reg.razorpay_order_id,
        razorpay_payment_id=reg.razorpay_payment_id, gateway_order_id=reg.gateway_order_id,
        gateway_payment_id=reg.gateway_payment_id, payment_attempts=reg.payment_attempts,
        last_payment_status=reg.last_payment_status, last_payment_error=reg.last_payment_error, paid_at=reg.paid_at,
        roll_no=reg.roll_no, admit_card_issued_at=reg.admit_card_issued_at, admit_card_sent_at=reg.admit_card_sent_at,
        admin_note=reg.admin_note, created_at=reg.created_at, updated_at=reg.updated_at, exam_mode=reg.exam_mode,
    )


class StreAdminRegistrationUpdate(BaseModel):
    """Mirrors StreAdminRegistrationUpdateSerializer — every field optional (partial update)."""

    first_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)
    email: EmailStr | None = None
    mobile: str | None = Field(default=None, max_length=16)
    date_of_birth: date_type | None = None
    login_enabled: bool | None = None
    father_name: str | None = Field(default=None, max_length=150)
    gender: str | None = None
    caste_category: str | None = None
    state_code: str | None = None
    school_name: str | None = Field(default=None, max_length=200)
    class_level: str | None = None
    address: str | None = Field(default=None, max_length=500)
    subject: str | None = Field(default=None, max_length=100)
    subject_interest: str | None = Field(default=None, max_length=1000)
    interests: list[str] | None = Field(default=None, max_length=15)
    aim_of_life: str | None = Field(default=None, max_length=1000)
    id_proof_type: str | None = None
    id_proof_number: str | None = Field(default=None, max_length=100)
    aadhaar_number: str | None = None
    admin_note: str | None = Field(default=None, max_length=300)

    _validate_names = field_validator("first_name", "last_name", "father_name")(StreRegistrationCreate._validate_names.__func__)
    _validate_school_name = field_validator("school_name")(StreRegistrationCreate._validate_school_name.__func__)
    _validate_address = field_validator("address")(StreRegistrationCreate._validate_address.__func__)
    _validate_mobile = field_validator("mobile")(StreRegistrationCreate._validate_mobile.__func__)
    _normalize_email = field_validator("email")(StreRegistrationCreate._normalize_email.__func__)
    _validate_subject = field_validator("subject")(StreRegistrationCreate._validate_subject.__func__)
    _validate_aim_of_life = field_validator("aim_of_life")(StreRegistrationCreate._validate_aim_of_life.__func__)

    @field_validator("gender")
    @classmethod
    def _validate_gender(cls, value: str | None) -> str | None:
        if value is not None and value not in GENDER_VALUES and value != "":
            raise ValueError("Select a valid gender.")
        return value

    @field_validator("caste_category")
    @classmethod
    def _validate_caste_category(cls, value: str | None) -> str | None:
        if value is not None and value not in CASTE_CATEGORY_LABELS and value != "":
            raise ValueError("Select a valid caste category.")
        return value

    @field_validator("state_code")
    @classmethod
    def _validate_state_code(cls, value: str | None) -> str | None:
        if value is not None and value not in STATE_LABELS and value != "":
            raise ValueError("Select a valid state.")
        return value

    @field_validator("class_level")
    @classmethod
    def _validate_class_level(cls, value: str | None) -> str | None:
        if value is not None and value not in CLASS_LEVEL_LABELS:
            raise ValueError("Select your class or qualification.")
        return value

    @field_validator("interests")
    @classmethod
    def _validate_interests(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return value
        cleaned: list[str] = []
        seen_lower: list[str] = []
        for item in value:
            item = " ".join(item.split())
            if item and item.lower() not in seen_lower:
                cleaned.append(item)
                seen_lower.append(item.lower())
        if not cleaned:
            raise ValueError("Choose at least one interest or skill.")
        return cleaned

    @field_validator("aadhaar_number")
    @classmethod
    def _validate_aadhaar(cls, value: str | None) -> str | None:
        if value is not None and not (len(value) == 12 and value.isdigit()):
            raise ValueError("Aadhaar number must have exactly 12 digits.")
        return value

    @field_validator("id_proof_type")
    @classmethod
    def _validate_id_proof_type(cls, value: str | None) -> str | None:
        if value is not None and value not in ID_PROOF_TYPES:
            raise ValueError("Select a valid identity document type.")
        return value

    @field_validator("id_proof_number")
    @classmethod
    def _validate_id_proof_number(cls, value: str | None) -> str | None:
        value = value.strip() if value is not None else value
        if value == "":
            raise ValueError("Enter the identity document number.")
        return value

    @model_validator(mode="after")
    def _capitalize_text_fields(self):
        for field in ("first_name", "last_name", "father_name", "school_name", "address", "subject", "subject_interest", "aim_of_life"):
            value = getattr(self, field)
            if value is not None:
                setattr(self, field, _capitalize_initials(value))
        if self.interests is not None:
            self.interests = [_capitalize_initials(item) for item in self.interests]
        return self


# ---------------------------------------------------------------- email log


class StreEmailLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    registration_id: uuid.UUID
    registration_no: str = ""
    candidate: str = ""
    batch: uuid.UUID | None
    kind: str
    kind_label: str = ""
    subject: str
    to_email: str
    status: str
    error: str
    attempts: int
    created_at: datetime
    sent_at: datetime | None


# ---------------------------------------------------------------- support tickets


class StreSupportCreate(BaseModel):
    name: str = Field(max_length=150)
    email: EmailStr
    mobile: str = Field(max_length=16)
    registration_no: str = Field(default="", max_length=30)
    category: str
    subject: str = Field(max_length=160)
    message: str = Field(max_length=3000)

    _validate_name = field_validator("name")(StreRegistrationCreate._validate_names.__func__)
    _validate_mobile = field_validator("mobile")(StreRegistrationCreate._validate_mobile.__func__)
    _normalize_email = field_validator("email")(StreRegistrationCreate._normalize_email.__func__)

    @field_validator("category")
    @classmethod
    def _validate_category(cls, value: str) -> str:
        valid = {StreSupportTicket.Category.CORRECTION, StreSupportTicket.Category.PAYMENT, StreSupportTicket.Category.ADMIT_CARD, StreSupportTicket.Category.OTHER}
        if value not in valid:
            raise ValueError("Choose a valid category.")
        return value

    @field_validator("subject")
    @classmethod
    def _validate_subject(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3:
            raise ValueError("Write a short subject (at least 3 letters).")
        return value

    @field_validator("message")
    @classmethod
    def _validate_message(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Please describe the problem in at least 10 characters.")
        return value

    @field_validator("registration_no")
    @classmethod
    def _normalize_registration_no(cls, value: str) -> str:
        return value.strip().upper()


class StreSupportTicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_no: str
    linked_registration_id: uuid.UUID | None = None
    linked_candidate: str = ""
    registration_no: str
    name: str
    email: str
    mobile: str
    category: str
    category_label: str = ""
    subject: str
    message: str
    status: str
    status_label: str = ""
    admin_reply: str
    replied_at: datetime | None
    created_at: datetime
    updated_at: datetime


class StreSupportTicketUpdate(BaseModel):
    """Mirrors the viewset's allowed PATCH surface: status + admin_reply only
    (StreSupportTicketSerializer's read_only_fields excludes everything else)."""

    status: str | None = None
    admin_reply: str | None = Field(default=None, max_length=3000)

    @field_validator("status")
    @classmethod
    def _validate_status(cls, value: str | None) -> str | None:
        if value is not None and value not in (StreSupportTicket.Status.OPEN, StreSupportTicket.Status.IN_PROGRESS, StreSupportTicket.Status.RESOLVED):
            raise ValueError("Choose a valid status.")
        return value


# ---------------------------------------------------------------- notices


class StreNoticeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    body: str
    is_pinned: bool
    is_active: bool
    publish_on: date_type
    expires_on: date_type | None
    created_at: datetime
    attachment_url: str | None = None
    attachment_name: str | None = None


class StreNoticeCreate(BaseModel):
    title: str = Field(max_length=200)
    body: str = Field(default="", max_length=3000)
    is_pinned: bool = False
    is_active: bool = True
    publish_on: date_type | None = None
    expires_on: date_type | None = None

    @model_validator(mode="after")
    def _check_dates(self):
        if self.publish_on and self.expires_on and self.expires_on < self.publish_on:
            raise ValueError("The hide date must be on or after the publish date.")
        return self


class StreNoticeUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    body: str | None = Field(default=None, max_length=3000)
    is_pinned: bool | None = None
    is_active: bool | None = None
    publish_on: date_type | None = None
    expires_on: date_type | None = None
    remove_attachment: bool = False


# ---------------------------------------------------------------- results


class StreResultRow(BaseModel):
    registration: uuid.UUID
    roll_no: str
    full_name: str
    class_level: str
    school_name: str
    subject: str
    marks: float | None
    is_absent: bool
    rank: int | None
    percentile: float | None
    award: str


class StreResultExamOut(BaseModel):
    id: uuid.UUID
    title: str
    total_marks: int
    merit_count: int
    results_published: bool
    results_published_at: datetime | None


class StreResultSummaryOut(BaseModel):
    candidates: int
    entered: int
    pending: int
    absent: int


class StreResultListOut(BaseModel):
    exam: StreResultExamOut
    summary: StreResultSummaryOut
    rows: list[StreResultRow]


class StreResultSaveRow(BaseModel):
    """One row of the marks-entry grid or an uploaded sheet — loosely typed
    (marks/absent arrive as strings from a grid or raw Excel cell values) and
    validated row-by-row by apps/stre/results.py's apply_rows()/._parse_marks()."""

    line: int | str | None = None
    roll_no: str = ""
    marks: str | float | int | None = None
    absent: str | bool | None = None


class StreResultSaveIn(BaseModel):
    exam: uuid.UUID
    rows: list[StreResultSaveRow]


class StreResultRowError(BaseModel):
    line: int | str
    roll_no: str
    error: str


class StrePublicResultOut(BaseModel):
    roll_no: str
    registration_no: str
    full_name: str
    exam_title: str
    exam_date: date_type
    total_marks: int
    marks: float | None
    is_absent: bool
    rank: int | None
    percentile: float | None
    percentage: float | None
    correct_answers: int | None = None
    wrong_answers: int | None = None
    unanswered_answers: int | None = None
    accuracy: float | None = None
    award: str
    candidates: int
    class_band: str = ""
    review: dict | None = None
    father_name: str | None = None
    school_name: str | None = None
    class_level: str | None = None
    subject: str | None = None
    certificate_code: str | None = None
    published_at: datetime | None = None


# ---------------------------------------------------------------- online exam: question bank


class StreQuestionOptionIn(BaseModel):
    """Admin-facing — includes is_correct. NEVER reuse for candidate-facing payloads."""

    id: uuid.UUID | None = None
    text: str = Field(max_length=500)
    is_correct: bool = False
    order: int = 0


class StreQuestionOptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    text: str
    is_correct: bool
    order: int


class StreQuestionCreate(BaseModel):
    exam_id: uuid.UUID
    subject: str = ""
    class_band: str = "all"
    section: str = "General"
    text: str
    marks: Decimal = Decimal("1")
    order: int = 0
    is_active: bool = True
    options: list[StreQuestionOptionIn]

    @field_validator("class_band")
    @classmethod
    def _validate_class_band(cls, value: str) -> str:
        if value not in {"all", "3-5", "6-8", "9-12", "higher"}:
            raise ValueError("Choose all, 3-5, 6-8, 9-12 or higher.")
        return value

    @field_validator("options")
    @classmethod
    def _validate_options(cls, value: list[StreQuestionOptionIn]) -> list[StreQuestionOptionIn]:
        if len(value) < 2:
            raise ValueError("Add at least 2 options.")
        if sum(1 for opt in value if opt.is_correct) != 1:
            raise ValueError("Exactly one option must be marked correct.")
        return value


class StreQuestionUpdate(BaseModel):
    subject: str | None = None
    class_band: str | None = None
    section: str | None = None
    text: str | None = None
    marks: Decimal | None = None
    order: int | None = None
    is_active: bool | None = None
    options: list[StreQuestionOptionIn] | None = None

    @field_validator("class_band")
    @classmethod
    def _validate_class_band(cls, value: str | None) -> str | None:
        if value is not None and value not in {"all", "3-5", "6-8", "9-12", "higher"}:
            raise ValueError("Choose all, 3-5, 6-8, 9-12 or higher.")
        return value

    @field_validator("options")
    @classmethod
    def _validate_options(cls, value: list[StreQuestionOptionIn] | None) -> list[StreQuestionOptionIn] | None:
        if value is None:
            return value
        if len(value) < 2:
            raise ValueError("Add at least 2 options.")
        if sum(1 for opt in value if opt.is_correct) != 1:
            raise ValueError("Exactly one option must be marked correct.")
        return value


class StreQuestionOut(BaseModel):
    id: uuid.UUID
    exam_id: uuid.UUID
    subject: str
    class_band: str
    section: str
    text: str
    marks: Decimal
    order: int
    is_active: bool
    created_at: datetime
    options: list[StreQuestionOptionOut]


# ---------------------------------------------------------------- online exam: candidate session


class StreExamOptionOut(BaseModel):
    """Candidate-safe option — is_correct is deliberately never included here."""

    id: uuid.UUID
    text: str


class StreExamQuestionOut(BaseModel):
    """Candidate-safe question, built by the router from the shuffled order — never
    pass a StreQuestion/StreQuestionOption ORM instance through a generic schema here,
    or is_correct could leak."""

    id: uuid.UUID
    subject: str
    section: str
    section_key: str
    text: str
    marks: Decimal
    options: list[StreExamOptionOut]
    selected_option_id: uuid.UUID | None


class StreExamStateOut(BaseModel):
    status: str
    started_at: datetime | None
    ends_at: datetime | None
    remaining_seconds: int | None
    active_section_key: str | None = None
    active_section_label: str | None = None
    section_remaining_seconds: int | None = None
    section_number: int | None = None
    section_count: int = 0
    section_time_limits: dict[str, int] = Field(default_factory=dict)
    questions: list[StreExamQuestionOut]
    score: Decimal | None
    total_marks: int | None = None
    negative_marking: Decimal
    warning_count: int = 0
    max_warnings: int = 5
    auto_submit_reason: str = ""
    correct_answers: int | None = None
    wrong_answers: int | None = None
    unanswered_answers: int | None = None
    accuracy: float | None = None


class StreExamAnswerIn(BaseModel):
    token: str
    question_id: uuid.UUID
    selected_option_id: uuid.UUID | None = None


class StreSnapshotOut(BaseModel):
    id: uuid.UUID
    captured_at: datetime
    url: str


class StreExamTokenIn(BaseModel):
    token: str


class StreExamCandidateOut(BaseModel):
    full_name: str
    roll_no: str
    registration_no: str
    exam_title: str
    photo_url: str | None
    signature_url: str | None
    not_ready_reason: str | None = None
    pattern: dict | None = None


class StreFeedbackIn(BaseModel):
    token: str
    rating: int = Field(ge=1, le=5)
    design_rating: int = Field(ge=1, le=5)
    comments: str = Field(default="", max_length=2000)


class StreFeedbackStatusOut(BaseModel):
    already_submitted: bool


class StreCandidateLoginIn(BaseModel):
    registration_no: str
    password: str
    captcha_id: uuid.UUID
    captcha: str = Field(max_length=10)
    turnstile_token: str = Field(max_length=2048)


class StreCandidateLoginOut(BaseModel):
    detail: str
    registration_no: str
    full_name: str


class StreCandidateMeOut(BaseModel):
    registration_no: str
    full_name: str
    roll_no: str
    status: str
    status_label: str
    exam_mode: str
    exam_title: str
    exam_date: date_type
    access_token: str


class StreCertificateVerifyOut(BaseModel):
    valid: bool
    roll_no: str = ""
    registration_no: str = ""
    full_name: str = ""
    exam_title: str = ""
    exam_date: date_type | None = None
    total_marks: int = 0
    marks: float | None = None
    is_absent: bool = False
    rank: int | None = None
    percentile: float | None = None
    percentage: float | None = None
    award: str = ""
    candidates: int = 0
    certificate_code: str = ""

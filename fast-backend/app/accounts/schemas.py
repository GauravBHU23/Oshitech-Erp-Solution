"""Pydantic schemas matching backend/apps/accounts/serializers.py field names/shapes
exactly, so JSON responses are indistinguishable from the Django backend's."""
import uuid

from datetime import date, datetime

from pydantic import AliasChoices, BaseModel, ConfigDict, EmailStr, Field, model_validator


class LoginIn(BaseModel):
    email: EmailStr
    password: str
    portal_role: str | None = None
    captcha_id: uuid.UUID
    captcha: str = Field(max_length=10)
    turnstile_token: str = Field(max_length=2048)
    authenticator_code: str = Field(default="", max_length=16)


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    role: str
    school: uuid.UUID | None = Field(validation_alias=AliasChoices("school_id", "school"))
    phone: str
    profile_photo: str | None

    model_config = {"from_attributes": True}

    @model_validator(mode="after")
    def _photo_url(self):
        """Matches UserSerializer.get_profile_photo: the API never exposes the raw
        storage path, only the access-controlled serving URL."""
        self.profile_photo = f"/api/v1/auth/profile-photos/{self.id}/" if self.profile_photo else None
        return self


class SessionInfoOut(BaseModel):
    idle_minutes: int
    max_hours: int
    expires_at: int | None = None


class MobileTokensOut(BaseModel):
    """Only populated when the request sent X-Client: mobile — a non-browser
    client has no httpOnly-cookie jar to rely on, so it also gets the raw
    tokens in the body to store itself (e.g. Expo SecureStore) and resend as
    Authorization: Bearer on every later request. Cookies are still set
    alongside this for any client that does keep a cookie jar."""
    access: str
    refresh: str


class LoginOut(BaseModel):
    user: UserOut
    session: SessionInfoOut
    tokens: MobileTokensOut | None = None
    last_sign_in: dict | None = None


class MeOut(UserOut):
    session: SessionInfoOut


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str


class ProfileOut(UserOut):
    """Matches ProfileView._data: UserSerializer fields plus teacher-only extras."""
    qualification: str = ""
    experience: str = ""
    is_public: bool = False


class SelfProfileUpdateIn(BaseModel):
    """Matches SelfProfileUpdateSerializer — profile_photo is a separate multipart
    field on the route (see RegistrationCreateIn's pattern in schools/router.py),
    not part of this JSON-ish body."""
    first_name: str | None = Field(default=None, max_length=150)
    last_name: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=15)
    qualification: str | None = Field(default=None, max_length=200)
    is_public: bool | None = None


class NotificationPreferencesOut(BaseModel):
    family_alert_channel: str


class AccountDirectoryEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    phone: str
    profile_photo: str | None = None
    role: str
    school: uuid.UUID | None = Field(validation_alias=AliasChoices("school_id", "school"))
    school_name: str = ""
    is_active: bool
    last_login: datetime | None = None
    date_joined: datetime
    profile_reference: str = ""
    profile_active: bool = False
    classroom_name: str = ""
    teacher_assignments: list[str] = Field(default_factory=list)
    profile_id: str = ""
    profile_details: dict = Field(default_factory=dict)


class AccountManagementUpdateIn(BaseModel):
    """Matches AccountManagementView.patch's allowed_fields union across both
    profile kinds — the router enforces which subset is valid per target role."""
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    phone: str | None = None
    admission_no: str | None = None
    roll_no: str | None = None
    class_level: str | None = None
    classroom: uuid.UUID | None = None
    date_of_birth: date | None = None
    gender: str | None = None
    father_name: str | None = None
    mother_name: str | None = None
    guardian_phone: str | None = None
    blood_group: str | None = None
    address: str | None = None
    employee_id: str | None = None
    qualification: str | None = None
    joining_date: date | None = None
    is_public: bool | None = None
    is_active: bool | None = None


class CreateTeacherProfileIn(BaseModel):
    employee_id: str = Field(max_length=30)
    qualification: str = Field(default="", max_length=200)
    joining_date: date | None = None


class AccountActionIn(BaseModel):
    password: str | None = None


class RegistrationOtpSendIn(BaseModel):
    email: EmailStr
    role: str


class RegistrationOtpVerifyIn(BaseModel):
    email: EmailStr
    code: str


class EmailTokenOut(BaseModel):
    email_token: str
    detail: str


class RegistrationOptionsOut(BaseModel):
    school: dict
    courses: list[dict]
    academic_years: list[dict]


class RegistrationCreateIn(BaseModel):
    """Matches RegistrationRequestCreateSerializer's non-file fields; profile_photo
    is a separate multipart field on the route (see schools/router.py's pattern)."""
    school_code: str = Field(default="", max_length=20)
    school_id: uuid.UUID | None = None
    school_name: str = Field(default="", max_length=200)
    role: str
    email: EmailStr
    email_token: str
    password: str
    first_name: str = Field(max_length=150)
    last_name: str = Field(default="", max_length=150)
    phone: str = Field(default="", max_length=15)
    class_level: str | None = None
    date_of_birth: date | None = None
    gender: str = ""
    caste_category: str = ""
    state_code: str = ""
    father_name: str = ""
    mother_name: str = ""
    guardian_phone: str = ""
    address: str = ""
    aadhaar_number: str = ""
    course_id: uuid.UUID | None = None
    academic_year_id: uuid.UUID | None = None
    qualification: str = ""
    experience: str = ""
    teaching_subjects: str = Field(default="", max_length=200)
    permanent_address: str = Field(default="", max_length=500)
    teaching_medium: str = Field(default="", max_length=100)
    previous_school: str = Field(default="", max_length=200)
    course_ids: list[uuid.UUID] = Field(default_factory=list)


class RegistrationCreatedOut(BaseModel):
    id: uuid.UUID
    detail: str


class RegistrationRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID | None = Field(validation_alias=AliasChoices("school_id", "school"))
    school_name: str = ""
    role: str
    email: str
    first_name: str
    last_name: str
    phone: str
    profile_photo: str | None = None
    details: dict
    status: str
    created_at: datetime
    reviewed_at: datetime | None = None


class RegistrationReviewOut(BaseModel):
    detail: str
    roll_no: str | None = None


class PasswordResetRequestIn(BaseModel):
    email: str
    portal: str = ""
    captcha_id: uuid.UUID
    captcha: str = Field(max_length=10)
    turnstile_token: str = Field(max_length=2048)


class PasswordResetRequestOut(BaseModel):
    detail: str
    resend_after: int


class PasswordResetConfirmIn(BaseModel):
    email: str
    code: str
    new_password: str
    portal: str = ""


class PasswordResetConfirmOut(BaseModel):
    detail: str

"""Matches apps/students/serializers.py's StudentSerializer(UserBackedSerializer)
field set, and apps/students/serializers_idcards.py's IDCardSerializer."""
import uuid
from datetime import date as date_type
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.accounts.schemas import UserOut
from app.core.validators import normalize_mobile


class StudentCreate(BaseModel):
    email: str
    first_name: str
    last_name: str = ""
    password: str
    phone: str = ""
    admission_no: str = Field(max_length=30)
    roll_no: str = Field(default="", max_length=20)
    class_level: str = ""
    classroom: uuid.UUID | None = None
    date_of_birth: date_type | None = None
    gender: str = ""
    caste_category: str = ""
    state_code: str = ""
    father_name: str = Field(max_length=150)
    mother_name: str = Field(max_length=150)
    guardian_phone: str = ""
    blood_group: str = ""
    address: str = ""
    is_active: bool = True
    school: uuid.UUID | None = None

    @field_validator("father_name", "mother_name")
    @classmethod
    def _require_name(cls, value):
        if not value.strip():
            raise ValueError("This field is required.")
        return value

    @field_validator("guardian_phone")
    @classmethod
    def _normalize_phone(cls, value):
        return normalize_mobile(value)


class StudentUpdate(BaseModel):
    email: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    password: str | None = None
    phone: str | None = None
    admission_no: str | None = Field(default=None, max_length=30)
    roll_no: str | None = Field(default=None, max_length=20)
    class_level: str | None = None
    classroom: uuid.UUID | None = None
    date_of_birth: date_type | None = None
    gender: str | None = None
    caste_category: str | None = None
    state_code: str | None = None
    father_name: str | None = Field(default=None, max_length=150)
    mother_name: str | None = Field(default=None, max_length=150)
    guardian_phone: str | None = None
    blood_group: str | None = None
    address: str | None = None
    is_active: bool | None = None

    @field_validator("guardian_phone")
    @classmethod
    def _normalize_phone(cls, value):
        return normalize_mobile(value) if value is not None else value


class StudentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    admission_no: str
    roll_no: str
    class_level: str
    classroom: uuid.UUID | None = Field(validation_alias="classroom_id")
    classroom_name: str = ""
    date_of_birth: date_type | None
    gender: str
    caste_category: str
    state_code: str
    father_name: str
    mother_name: str
    guardian_phone: str
    blood_group: str
    address: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    user: UserOut


class IDCardOut(BaseModel):
    id: uuid.UUID
    holder_type: str
    student: uuid.UUID | None
    teacher: uuid.UUID | None
    code: str
    issued_on: date_type
    valid_until: date_type
    is_revoked: bool
    is_valid: bool
    holder_name: str
    holder_photo: str | None
    reference_no: str
    details: dict
    school: uuid.UUID
    school_name: str
    school_code: str
    school_address: str
    school_phone: str
    school_email: str
    created_at: datetime


class IDCardVerifyOut(BaseModel):
    found: bool
    valid: bool = False
    holder_type: str | None = None
    school: str | None = None
    valid_until: date_type | None = None
    status: str | None = None


class IssueMissingOut(BaseModel):
    issued: int
    detail: str


class ImportPreviewRowOut(BaseModel):
    row: int
    admission_no: str
    name: str
    class_level: str
    section: str
    email: str


class ImportErrorRowOut(BaseModel):
    row: int
    admission_no: str
    name: str
    errors: dict


class ImportJobOut(BaseModel):
    id: uuid.UUID
    status: str
    total: int
    done: int
    error: str
    file_name: str
    created_at: datetime
    credentials_available: bool
    created: int


class ImportPreviewOut(BaseModel):
    total: int
    valid: int
    invalid: int
    errors: list[ImportErrorRowOut]
    preview: list[ImportPreviewRowOut]
    job: ImportJobOut | None = None
    detail: str | None = None

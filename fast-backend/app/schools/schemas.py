"""Matches apps/schools/serializers.py's SchoolSerializer/SchoolProfileSerializer/
CreateSchoolAdminSerializer field sets and validators."""
import re
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import normalize_mobile, normalize_phone

PINCODE_MESSAGE = "Enter a valid 6-digit PIN code."


class SchoolOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    code: str
    email: str
    phone: str
    address: str
    city: str
    state: str
    pincode: str
    plan: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SchoolCreate(BaseModel):
    """Super Admin creates any school; an unassigned School Admin may create
    exactly the first one (see router's bootstrap check) — code/plan/is_active
    are open to both, matching SchoolSerializer (not the Profile variant)."""
    name: str = Field(max_length=200)
    code: str = Field(max_length=20)
    email: str = ""
    phone: str = ""
    address: str = ""
    city: str = Field(default="", max_length=100)
    state: str = Field(default="", max_length=100)
    pincode: str = Field(default="", max_length=10)
    plan: str = "standard"
    is_active: bool = True

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, value):
        return normalize_phone(value)

    @field_validator("pincode")
    @classmethod
    def _validate_pincode(cls, value):
        value = (value or "").strip()
        if value and not (value.isdigit() and len(value) == 6):
            raise ValueError(PINCODE_MESSAGE)
        return value


class SchoolUpdate(BaseModel):
    """Super Admin's PATCH — every field open, same as SchoolSerializer."""
    name: str | None = Field(default=None, max_length=200)
    code: str | None = Field(default=None, max_length=20)
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=10)
    plan: str | None = None
    is_active: bool | None = None

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, value):
        return normalize_phone(value) if value is not None else value

    @field_validator("pincode")
    @classmethod
    def _validate_pincode(cls, value):
        if value is None:
            return value
        value = value.strip()
        if value and not (value.isdigit() and len(value) == 6):
            raise ValueError(PINCODE_MESSAGE)
        return value


class SchoolProfileUpdate(BaseModel):
    """School Admin's own PATCH — code/plan/is_active are read-only, matching
    SchoolProfileSerializer's read_only_fields."""
    name: str | None = Field(default=None, max_length=200)
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, max_length=10)

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, value):
        return normalize_phone(value) if value is not None else value

    @field_validator("pincode")
    @classmethod
    def _validate_pincode(cls, value):
        if value is None:
            return value
        value = value.strip()
        if value and not (value.isdigit() and len(value) == 6):
            raise ValueError(PINCODE_MESSAGE)
        return value


class CreateSchoolStaffIn(BaseModel):
    """Shared body for create-admin / create-exam-controller / create-accountant —
    matches CreateSchoolAdminSerializer. profile_photo is a separate multipart
    field on the route, not part of this JSON-ish body."""
    email: str
    first_name: str
    last_name: str = ""
    phone: str = ""
    password: str

    @field_validator("email")
    @classmethod
    def _lower_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, value):
        return normalize_mobile(value)


class CreatedStaffOut(BaseModel):
    id: uuid.UUID
    email: str

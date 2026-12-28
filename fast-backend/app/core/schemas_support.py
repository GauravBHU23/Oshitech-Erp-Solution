"""Port of backend/apps/core/serializers_support.py."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.validators import normalize_phone

SupportCategory = Literal[
    "login", "bug", "account", "question", "admission", "contact", "fees", "demo", "project", "other",
]


class LiveChatStartIn(BaseModel):
    name: str = Field(max_length=150)
    email: str
    phone: str = ""
    message: str = Field(min_length=1, max_length=4000)
    captcha_id: str | None = None
    captcha: str | None = None
    turnstile_token: str | None = None

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, value):
        return normalize_phone(value)

    @field_validator("message")
    @classmethod
    def _strip_message(cls, value):
        return value.strip()


class SupportMessageCreateIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)

    @field_validator("body")
    @classmethod
    def _strip_body(cls, value):
        return value.strip()


class SupportMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    sender_type: str
    sender_name: str
    body: str
    created_at: datetime


class SupportRequestCreateIn(BaseModel):
    name: str = ""
    phone: str = ""
    school_code: str = ""
    email: str = ""
    category: SupportCategory
    subject: str = Field(max_length=160)
    message: str = Field(min_length=10, max_length=4000)
    captcha_id: str | None = None
    captcha: str | None = None
    turnstile_token: str | None = None

    @field_validator("phone")
    @classmethod
    def _normalize_phone(cls, value):
        return normalize_phone(value)


class SupportRequestCreateOut(BaseModel):
    id: str
    status: str
    tracking_token: str


class SupportRequestOut(BaseModel):
    id: str
    name: str
    phone: str
    email: str
    role: str
    school_name: str | None
    category: str
    subject: str
    message: str
    status: str
    created_at: datetime
    updated_at: datetime


class SupportRequestListOut(BaseModel):
    count: int
    next: str | None
    previous: str | None
    results: list[SupportRequestOut]
    open_count: int


class SupportRequestTrackOut(BaseModel):
    id: str
    category: str
    subject: str
    status: str
    created_at: datetime
    updated_at: datetime


class SupportRequestStatusIn(BaseModel):
    status: Literal["open", "in_progress", "resolved"]


class LiveChatStartOut(BaseModel):
    id: str
    access_token: str
    messages: list[dict]

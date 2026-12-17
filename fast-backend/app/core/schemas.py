"""Schemas for the CommunicationMessage/CommunicationRecipient and
ScheduledReport features — port of backend/apps/core/views.py's
CommunicationHubView/CommunicationReadView and ScheduledReportViewSet."""
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ReportType = Literal["attendance", "fees", "results"]
ReportFrequency = Literal["daily", "weekly", "monthly"]


class ScheduledReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    school: uuid.UUID = Field(validation_alias="school_id")
    report_type: str
    frequency: str
    recipient_email: str
    next_run_at: datetime
    last_run_at: datetime | None
    last_status: str
    last_error: str
    is_active: bool


class ScheduledReportCreate(BaseModel):
    report_type: ReportType
    frequency: ReportFrequency = "weekly"
    recipient_email: str = Field(max_length=254)
    next_run_at: datetime
    is_active: bool = True
    school: uuid.UUID | None = None


class ScheduledReportUpdate(BaseModel):
    report_type: ReportType | None = None
    frequency: ReportFrequency | None = None
    recipient_email: str | None = Field(default=None, max_length=254)
    next_run_at: datetime | None = None
    is_active: bool | None = None


class CommunicationMessageOut(BaseModel):
    id: str
    title: str
    body: str
    audience: str
    class_level: str
    publish_at: str
    sender_name: str
    send_email: bool
    is_read: bool
    delivered: bool


class CommunicationHubOut(BaseModel):
    items: list[CommunicationMessageOut]
    unread_count: int


class CommunicationCreateIn(BaseModel):
    title: str = Field(max_length=200)
    body: str = Field(max_length=5000)
    audience: Literal["parents", "teachers", "all"] = "parents"
    class_level: str = ""
    publish_at: datetime | None = None
    send_email: bool = True


class CommunicationReadOut(BaseModel):
    marked_read: bool

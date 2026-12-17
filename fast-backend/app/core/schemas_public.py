"""Port of backend/apps/core/views.py's SiteVisitorView/PublicSiteOverviewView/AdminEmailView schemas."""
from pydantic import BaseModel, EmailStr, Field


class SiteVisitorOut(BaseModel):
    total_visitors: int


class PublicOverviewOut(BaseModel):
    schools: int
    students: int
    teachers: int
    stre_registrations: int


class AdminEmailIn(BaseModel):
    recipient_email: EmailStr
    subject: str = Field(max_length=200)
    message: str


class AdminEmailOut(BaseModel):
    detail: str

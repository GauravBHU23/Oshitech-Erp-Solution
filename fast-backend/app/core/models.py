"""Maps onto Django's existing core_auditlog, core_supportrequest,
stre_strecaptcha, stre_streemailotp, and core_securityevent tables (StreCaptcha/
StreEmailOtp live in the stre_ app in Django but are reused by main-ERP login/
registration too — see backend/apps/accounts/views.py's LoginView and
RegistrationOtpSendView, which import apps.stre.security as captcha_security).
Column names/types verified against the live schema (psql \\d <table>)."""
import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, SmallInteger, String, Text
from sqlalchemy.dialects.postgresql import INET, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import BaseModel, TenantModel, _utcnow


class AuditLog(Base):
    __tablename__ = "core_auditlog"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    user_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id"), nullable=True)
    school_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("schools_school.id"), nullable=True)
    action: Mapped[str] = mapped_column(String(50))
    model: Mapped[str] = mapped_column(String(100))
    object_id: Mapped[str] = mapped_column(String(64))
    changes: Mapped[dict] = mapped_column(JSON, default=dict)
    ip_address: Mapped[str | None] = mapped_column(INET, nullable=True)


class SupportRequest(Base, BaseModel):
    __tablename__ = "core_supportrequest"

    reporter_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id"), nullable=True)
    school_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("schools_school.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(150), default="")
    phone: Mapped[str] = mapped_column(String(20), default="")
    email: Mapped[str] = mapped_column(String(254))
    role: Mapped[str] = mapped_column(String(20), default="")
    category: Mapped[str] = mapped_column(String(20))
    subject: Mapped[str] = mapped_column(String(160))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")
    chat_token_hash: Mapped[str] = mapped_column(String(64), default="")
    chat_closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tracking_token_hash: Mapped[str] = mapped_column(String(64), default="")


class SupportMessage(Base, BaseModel):
    __tablename__ = "core_supportmessage"

    conversation_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("core_supportrequest.id", ondelete="CASCADE"), nullable=False)
    sender_type: Mapped[str] = mapped_column(String(10))
    sender_name: Mapped[str] = mapped_column(String(150))
    sender_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id"), nullable=True)
    body: Mapped[str] = mapped_column(Text)


class StreCaptcha(Base):
    """Shared by both the STRE portal and the main ERP's /auth/login/ — table name
    keeps Django's original app-label prefix since it's the EXISTING shared table."""
    __tablename__ = "stre_strecaptcha"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    answer_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class StreEmailOtp(Base):
    __tablename__ = "stre_streemailotp"

    id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254))
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SecurityEvent(Base):
    __tablename__ = "core_securityevent"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    kind: Mapped[str] = mapped_column(String(32))
    email: Mapped[str] = mapped_column(String(254), default="")
    user_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)
    school_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("schools_school.id", ondelete="SET NULL"), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(INET, nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)


class SiteVisitor(Base):
    """Anonymous unique website visitors; only a one-way browser key hash is stored."""
    __tablename__ = "core_sitevisitor"

    id: Mapped[int] = mapped_column(primary_key=True)
    visitor_hash: Mapped[str] = mapped_column(String(64), unique=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SecurityAlertAcknowledgement(Base):
    __tablename__ = "core_securityalertacknowledgement"

    id: Mapped[int] = mapped_column(primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)
    acknowledged_by_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id"))
    acknowledged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
    note: Mapped[str] = mapped_column(String(500), default="")


class StudentParentNotification(Base):
    """A durable, school-scoped alert delivered in-app and by email. Email/mobile
    delivery itself (email_sent_at/mobile_attempted_at tracking) is a separate
    background-worker concern — out of scope here; this module only creates the
    rows the same way Django's notify_student_parent_group does."""
    __tablename__ = "core_studentparentnotification"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="CASCADE"))
    school_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("schools_school.id", ondelete="CASCADE"))
    event_key: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(500))
    href: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    email_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    email_attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    email_error: Mapped[str] = mapped_column(String(200), default="")
    mobile_attempted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mobile_status: Mapped[str] = mapped_column(String(20), default="")


class ScheduledReport(Base, TenantModel):
    __tablename__ = "core_scheduledreport"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    report_type: Mapped[str] = mapped_column(String(20))
    frequency: Mapped[str] = mapped_column(String(10), default="weekly")
    recipient_email: Mapped[str] = mapped_column(String(254))
    next_run_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[str] = mapped_column(String(20), default="")
    last_error: Mapped[str] = mapped_column(String(500), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class CommunicationMessage(Base, TenantModel):
    __tablename__ = "core_communicationmessage"

    school_id: Mapped[uuid.UUID] = TenantModel.school_id_column()
    sender_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="PROTECT"))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    audience: Mapped[str] = mapped_column(String(10), default="parents")
    class_level: Mapped[str] = mapped_column(String(2), default="")
    publish_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    send_email: Mapped[bool] = mapped_column(Boolean, default=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CommunicationRecipient(Base):
    __tablename__ = "core_communicationrecipient"

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("core_communicationmessage.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="CASCADE"))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Mentor(Base, BaseModel):
    """Mirrors Django's core.Mentor — About-page mentors managed by the Super Admin."""
    __tablename__ = "core_mentor"

    name: Mapped[str] = mapped_column(String(120))
    designation: Mapped[str] = mapped_column(String(150), default="")
    organization: Mapped[str] = mapped_column(String(150), default="")
    domain: Mapped[str] = mapped_column(String(150), default="")
    experience_years: Mapped[int] = mapped_column(SmallInteger, default=0)
    bio: Mapped[str] = mapped_column(Text, default="")
    photo: Mapped[str] = mapped_column(String(100), default="")
    linkedin_url: Mapped[str] = mapped_column(String(200), default="")
    display_order: Mapped[int] = mapped_column(SmallInteger, default=0)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)


class WebTeamMember(Base, BaseModel):
    """Mirrors Django's core.WebTeamMember — public Web Team page, managed by the Super Admin."""
    __tablename__ = "core_webteammember"

    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(120), default="")
    group: Mapped[str] = mapped_column(String(20), default="developer")
    organization: Mapped[str] = mapped_column(String(180), default="")
    skills: Mapped[str] = mapped_column(String(300), default="")
    photo: Mapped[str] = mapped_column(String(100), default="")
    email: Mapped[str] = mapped_column(String(254), default="")
    linkedin_url: Mapped[str] = mapped_column(String(200), default="")
    github_url: Mapped[str] = mapped_column(String(200), default="")
    portfolio_url: Mapped[str] = mapped_column(String(200), default="")
    display_order: Mapped[int] = mapped_column(SmallInteger, default=0)
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)


class WebsiteFeedback(Base, BaseModel):
    """Mirrors Django's core.WebsiteFeedback — public website feedback shown as testimonials."""
    __tablename__ = "core_websitefeedback"

    name: Mapped[str] = mapped_column(String(80))
    designation: Mapped[str] = mapped_column(String(100), default="")
    rating: Mapped[int] = mapped_column(SmallInteger)
    message: Mapped[str] = mapped_column(Text)
    photo: Mapped[str] = mapped_column(String(255), default="")
    is_published: Mapped[bool] = mapped_column(Boolean, default=True)

"""Maps onto Django's existing subscriptions_schoolsubscription /
subscriptions_subscriptioncheckout tables — column names/types verified against
the live schema (apps.subscriptions.models field introspection)."""
import uuid
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import BaseModel


class SubscriptionStatus:
    PENDING = "pending"
    ACTIVE = "active"
    GRACE = "grace"
    EXPIRED = "expired"
    FAILED = "failed"
    CANCELLED = "cancelled"


class SchoolSubscription(Base, BaseModel):
    __tablename__ = "subscriptions_schoolsubscription"

    school_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("schools_school.id", ondelete="CASCADE"), nullable=False)
    plan: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default=SubscriptionStatus.PENDING)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    starts_at = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at = mapped_column(DateTime(timezone=True), nullable=True)
    grace_until = mapped_column(DateTime(timezone=True), nullable=True)
    cashfree_subscription_id: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    cashfree_session_id: Mapped[str] = mapped_column(Text, default="")
    last_payment_id: Mapped[str] = mapped_column(String(100), default="")
    last_reminder_sent_on = mapped_column(Date, nullable=True)
    provider_payload: Mapped[dict] = mapped_column(JSONB, default=dict)

    def refresh_status(self, now=None):
        """Port of Django's SchoolSubscription.refresh_status — pure computation,
        does NOT write to the DB (callers decide whether/how to persist)."""
        from datetime import datetime, timezone as dt_timezone

        if self.status not in (SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE) or not self.expires_at:
            return self.status
        now = now or datetime.now(dt_timezone.utc)
        if now <= self.expires_at:
            return SubscriptionStatus.ACTIVE
        if self.grace_until and now <= self.grace_until:
            return SubscriptionStatus.GRACE
        return SubscriptionStatus.EXPIRED


class SubscriptionCheckout(Base, BaseModel):
    __tablename__ = "subscriptions_subscriptioncheckout"

    school_id: Mapped[uuid.UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("schools_school.id", ondelete="CASCADE"), nullable=False)
    requested_by_id: Mapped[uuid.UUID | None] = mapped_column(PGUUID(as_uuid=True), ForeignKey("accounts_user.id", ondelete="SET NULL"), nullable=True)
    plan: Mapped[str] = mapped_column(String(20))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(String(20), default=SubscriptionStatus.PENDING)
    cashfree_subscription_id: Mapped[str | None] = mapped_column(String(100), nullable=True, unique=True)
    cashfree_session_id: Mapped[str] = mapped_column(Text, default="")
    payment_id: Mapped[str] = mapped_column(String(100), default="")
    provider_payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    completed_at = mapped_column(DateTime(timezone=True), nullable=True)

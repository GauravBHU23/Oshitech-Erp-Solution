"""Port of backend/apps/subscriptions/tasks.py's send_subscription_expiry_reminders."""
import asyncio
import logging
import smtplib
from datetime import date, datetime, timedelta, timezone
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.config import get_settings
from app.db.base import async_session_maker
from app.schools.models import School
from app.subscriptions.models import SchoolSubscription, SubscriptionStatus

log = logging.getLogger(__name__)

EXPIRY_REMINDER_INTERVAL_SECONDS = 3600
# Matches Django's TIME_ZONE="Asia/Kolkata" — timezone.localdate() in the original
# task is IST-local, not UTC, so "7 days before expiry" lands on the same calendar
# day in both apps.
_IST = ZoneInfo("Asia/Kolkata")


def _send_plain_sync(to: list[str], subject: str, body: str) -> bool:
    settings = get_settings()
    message = MIMEText(body, "plain")
    message["Subject"] = subject
    message["From"] = settings.default_from_email
    message["To"] = ", ".join(to)

    if not settings.email_host_user:
        log.info("Email (no SMTP configured) to=%s subject=%s\n%s", to, subject, body)
        return True
    try:
        if settings.email_use_ssl:
            with smtplib.SMTP_SSL(settings.email_host, settings.email_port, timeout=15) as server:
                server.login(settings.email_host_user, settings.email_host_password)
                server.send_message(message)
        else:
            with smtplib.SMTP(settings.email_host, settings.email_port, timeout=15) as server:
                if settings.email_use_tls:
                    server.starttls()
                server.login(settings.email_host_user, settings.email_host_password)
                server.send_message(message)
        return True
    except Exception:
        log.exception("Subscription expiry reminder email delivery failed")
        return False


async def send_subscription_expiry_reminders(db: AsyncSession) -> None:
    settings = get_settings()
    today = datetime.now(_IST).date()
    target = today + timedelta(days=7)
    target_start = datetime.combine(target, datetime.min.time(), tzinfo=_IST)
    target_end = target_start + timedelta(days=1)

    rows = (
        await db.execute(
            select(SchoolSubscription, School)
            .join(School, School.id == SchoolSubscription.school_id)
            .where(
                SchoolSubscription.status == SubscriptionStatus.ACTIVE,
                SchoolSubscription.expires_at >= target_start,
                SchoolSubscription.expires_at < target_end,
                SchoolSubscription.last_reminder_sent_on.is_(None),
            )
        )
    ).all()
    for sub, school in rows:
        recipients = (
            await db.execute(select(User.email).where(User.school_id == school.id, User.role == "school_admin", User.is_active.is_(True)))
        ).scalars().all()
        if not recipients:
            continue
        body = (
            f"Hello,\n\nYour Oshitech ERP {sub.plan.title()} plan for {school.name} expires on {sub.expires_at:%d %b %Y}. "
            f"Renew before expiry to keep all modules available. A 3-day grace period is provided after expiry.\n\n{settings.site_url}"
        )
        delivered = await asyncio.to_thread(_send_plain_sync, list(recipients), f"Oshitech ERP plan expires in 7 days — {school.name}", body)
        if not delivered:
            log.error("Expiry reminder email was not accepted for %s", sub.school_id)
            continue
        sub.last_reminder_sent_on = today
    await db.commit()


async def run_subscription_expiry_reminder_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await send_subscription_expiry_reminders(db)
        except Exception:
            log.exception("Subscription expiry reminder delivery failed")
        await asyncio.sleep(EXPIRY_REMINDER_INTERVAL_SECONDS)

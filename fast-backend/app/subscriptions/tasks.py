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
        from app.core.emails import render, send_html_sync

        html = render(
            brand="erp", preheader=f"Your plan for {school.name} expires in 7 days", badge="Plan reminder", badge_color="#d97706",
            title="Your plan expires in 7 days", greeting="Hello,",
            intro=(f"Your Oshitech ERP {sub.plan.title()} plan for {school.name} expires on {sub.expires_at:%d %b %Y}. "
                   "Renew before expiry to keep all modules available. A 3-day grace period is provided after expiry."),
            rows=[("School", school.name), ("Plan", sub.plan.title()), ("Expires on", f"{sub.expires_at:%d %b %Y}")],
            cta=("Renew plan", f"{settings.site_url.rstrip('/')}/plans"),
        )
        delivered = await asyncio.to_thread(send_html_sync, list(recipients), f"Oshitech ERP plan expires in 7 days — {school.name}", body, html)
        if not delivered:
            log.error("Expiry reminder email was not accepted for %s", sub.school_id)
            continue
        sub.last_reminder_sent_on = today
    await db.commit()


async def renew_phonepe_subscriptions(db: AsyncSession) -> None:
    """Port of Django tasks.renew_phonepe_subscriptions: expiry se 2 din pehle PhonePe ko notify
    (PhonePe 24 ghante baad auto-debit), order COMPLETED par plan agle term tak. Ek cycle ka ek debit:
    notify se pehle order id row lock ke saath DB me likha jata hai."""
    import time

    from app.core import phonepe
    from app.subscriptions.payments import is_phonepe
    from app.subscriptions.plans import term_end

    if not phonepe.enabled():
        return
    now = datetime.now(timezone.utc)
    due = (await db.execute(select(SchoolSubscription).where(
        SchoolSubscription.status.in_((SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE)),
        SchoolSubscription.cashfree_subscription_id.startswith("OSHPP_"),
        SchoolSubscription.expires_at.is_not(None), SchoolSubscription.expires_at <= now + timedelta(days=2),
    ))).scalars().all()
    for sub in due:
        if not is_phonepe(sub.cashfree_subscription_id) or (sub.grace_until and now > sub.grace_until):
            continue
        renewal = dict((sub.provider_payload or {}).get("renewal") or {})
        cycle = sub.expires_at.isoformat()
        try:
            if renewal.get("cycle") == cycle and renewal.get("order_id") and not renewal.get("failed"):
                order = await phonepe.order_status(renewal["order_id"])
                paid = phonepe.completed_payment(order)
                fresh = (await db.execute(select(SchoolSubscription).where(SchoolSubscription.id == sub.id).with_for_update())).scalar_one()
                if fresh.expires_at.isoformat() != cycle:
                    await db.commit()
                    continue
                payload = dict(fresh.provider_payload or {})
                if paid and paid[1] == phonepe.paise(fresh.amount):
                    new_expiry = term_end(fresh.expires_at, fresh.plan)
                    payload["renewal"] = {"last_cycle": cycle, "last_order_id": renewal["order_id"]}
                    fresh.status = SubscriptionStatus.ACTIVE
                    fresh.starts_at = fresh.expires_at
                    fresh.expires_at = new_expiry
                    fresh.grace_until = new_expiry + timedelta(days=3)
                    fresh.last_payment_id = paid[0][:100]
                    fresh.last_reminder_sent_on = None
                    fresh.provider_payload = payload
                elif order is None or (isinstance(order, dict) and order.get("state") == "FAILED"):
                    renewal.update(failed=True, attempts=int(renewal.get("attempts") or 1))
                    payload["renewal"] = renewal
                    fresh.provider_payload = payload
                await db.commit()
                continue
            if int(renewal.get("attempts") or 0) >= 3 and renewal.get("cycle") == cycle:
                continue
            status = await phonepe.subscription_status(sub.cashfree_subscription_id)
            if str(status.get("state") or "").upper() != "ACTIVE":
                continue
            order_id = f"OSHPPR_{sub.id.hex[:20]}_{int(time.time())}"
            fresh = (await db.execute(select(SchoolSubscription).where(SchoolSubscription.id == sub.id).with_for_update())).scalar_one()
            current = dict((fresh.provider_payload or {}).get("renewal") or {})
            if fresh.expires_at.isoformat() != cycle or (current.get("cycle") == cycle and current.get("order_id") and not current.get("failed")):
                await db.commit()
                continue
            attempts = (int(current.get("attempts") or 0) if current.get("cycle") == cycle else 0) + 1
            payload = dict(fresh.provider_payload or {})
            payload["renewal"] = {"cycle": cycle, "order_id": order_id, "attempts": attempts, "notified_at": now.isoformat()}
            fresh.provider_payload = payload
            await db.commit()
            await phonepe.notify_redemption(order_id, sub.cashfree_subscription_id, phonepe.paise(sub.amount))
        except phonepe.PhonePeError:
            await db.rollback()
            continue


async def run_subscription_expiry_reminder_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await send_subscription_expiry_reminders(db)
        except Exception:
            log.exception("Subscription expiry reminder delivery failed")
        try:
            async with async_session_maker() as db:
                await renew_phonepe_subscriptions(db)
        except Exception:
            log.exception("PhonePe subscription renewal failed")
        await asyncio.sleep(EXPIRY_REMINDER_INTERVAL_SECONDS)

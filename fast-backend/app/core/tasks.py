"""Port of backend/apps/core/tasks.py:

  - purge_expired_website_chats
  - send_pending_student_parent_notification_emails
  - deliver_scheduled_communications
  - deliver_scheduled_reports
  - create_due_student_parent_notifications (as deliver_due_family_notifications)

The notice/homework/fee-invoice/result routers already call
notify_student_parent_group() synchronously at creation time (see
app/core/student_parent_alerts.py's callers), which covers same-day notices,
same-day-assigned homework and exam results. But three cases never get a
creation-time trigger and need this periodic scan, same as Django:
  - notices whose publish_on is in the future at creation time (skipped by
    _notify_notice's own `publish_on > today` guard, never revisited),
  - homework whose assigned_on is in the future at creation time (same guard,
    see campus/router.py's create_homework), and
  - fee due-date reminders, since "due date arrives" is never a write event —
    nothing creates or updates the invoice on its due date.
Reuses the same event_key as the creation-time notify calls for notices/
homework (notify_student_parent_events dedupes on (user_id, event_key) via
ON CONFLICT DO NOTHING), so re-scanning an already-notified same-day notice
or homework is a safe no-op, not a duplicate.
"""
import asyncio
import csv
import io
import logging
import smtplib
from datetime import date, datetime, timedelta, timezone
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.attendance.models import Attendance
from app.campus.models import FeeAdjustment, FeeInvoice, FeePayment, Homework, Notice
from app.config import get_settings
from app.core.communication import deliver_communication
from app.core.models import CommunicationMessage, ScheduledReport, StudentParentNotification, SupportRequest
from app.core.student_parent_alerts import notify_student_parent_events
from app.db.base import async_session_maker
from app.exams.models import Result
from app.schools.models import School
from app.students.models import Student

log = logging.getLogger(__name__)

CHAT_PURGE_INTERVAL_SECONDS = 300
NOTIFICATION_EMAIL_INTERVAL_SECONDS = 60
SCHEDULED_COMMUNICATION_INTERVAL_SECONDS = 60
SCHEDULED_REPORT_INTERVAL_SECONDS = 300
DUE_FAMILY_NOTIFICATION_INTERVAL_SECONDS = 300

_REPORT_LABELS = {"attendance": "Attendance", "fees": "Fees", "results": "Results"}
_FREQUENCY_STEP = {"daily": timedelta(days=1), "weekly": timedelta(days=7), "monthly": timedelta(days=30)}


async def purge_expired_website_chats(db: AsyncSession) -> None:
    """Delete website chat conversations five minutes after the visitor closes them."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=5)
    await db.execute(
        delete(SupportRequest).where(SupportRequest.chat_token_hash != "", SupportRequest.chat_closed_at <= cutoff)
    )
    await db.commit()


async def deliver_due_family_notifications(db: AsyncSession) -> None:
    """Queue scheduled notice, homework and fee reminder alerts — see module
    docstring for why this can't just be done at creation time."""
    today = date.today()
    start = today - timedelta(days=1)
    events: list[dict] = []

    notices = (await db.execute(
        select(Notice).where(
            Notice.publish_on >= start, Notice.publish_on <= today,
            Notice.audience.in_(["all", "students"]),
            (Notice.expires_on.is_(None)) | (Notice.expires_on >= today),
        )
    )).scalars().all()
    for notice in notices:
        student_ids = (await db.execute(
            select(Student.id).where(
                Student.school_id == notice.school_id, Student.is_active.is_(True),
                (Student.class_level == notice.class_level) if notice.class_level else True,
            )
        )).scalars().all()
        body = notice.body.strip() or f"A new {notice.category} has been published."
        events.append({
            "school_id": notice.school_id, "student_ids": list(student_ids), "event_key": f"notice:{notice.id}",
            "kind": "notice", "title": notice.title, "body": body,
        })

    homeworks = (await db.execute(
        select(Homework).where(Homework.assigned_on >= start, Homework.assigned_on <= today)
    )).scalars().all()
    for homework in homeworks:
        student_ids = (await db.execute(
            select(Student.id).where(
                Student.school_id == homework.school_id, Student.classroom_id == homework.classroom_id,
                Student.is_active.is_(True),
            )
        )).scalars().all()
        events.append({
            "school_id": homework.school_id, "student_ids": list(student_ids), "event_key": f"homework:{homework.id}",
            "kind": "homework", "title": "New homework assigned",
            "body": f"{homework.title} · due {homework.due_date:%d %b %Y}.",
        })

    paid_sq = (
        select(func.coalesce(func.sum(FeePayment.amount), 0)).where(FeePayment.invoice_id == FeeInvoice.id).scalar_subquery()
    )
    adjusted_sq = (
        select(func.coalesce(func.sum(FeeAdjustment.amount), 0)).select_from(FeeAdjustment)
        .join(FeePayment, FeePayment.id == FeeAdjustment.payment_id)
        .where(FeePayment.invoice_id == FeeInvoice.id).scalar_subquery()
    )
    rows = (await db.execute(
        select(FeeInvoice, paid_sq, adjusted_sq)
        .join(Student, Student.id == FeeInvoice.student_id)
        .join(User, User.id == Student.user_id)
        .join(School, School.id == FeeInvoice.school_id)
        .where(
            FeeInvoice.due_date.in_([today, today + timedelta(days=3)]),
            School.is_active.is_(True), Student.is_active.is_(True), User.is_active.is_(True),
        )
    )).all()
    for invoice, received, adjusted in rows:
        balance = (invoice.amount - invoice.discount + invoice.fine) - (received - adjusted)
        if balance <= 0:
            continue
        events.append({
            "school_id": invoice.school_id, "student_ids": [invoice.student_id],
            "event_key": f"fee-reminder:{invoice.id}:{today.isoformat()}", "kind": "fee",
            "title": "School fee reminder",
            "body": f"{invoice.invoice_no} is due {invoice.due_date:%d %b %Y}. Open the portal to see the current balance.",
            "include_students": False,
        })

    await notify_student_parent_events(db, events)


async def run_due_family_notification_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await deliver_due_family_notifications(db)
        except Exception:
            log.exception("Due family notification scan failed")
        await asyncio.sleep(DUE_FAMILY_NOTIFICATION_INTERVAL_SECONDS)


def _send_plain_sync(to: str, subject: str, body: str) -> bool:
    settings = get_settings()
    message = MIMEText(body, "plain")
    message["Subject"] = subject
    message["From"] = settings.default_from_email
    message["To"] = to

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
        log.exception("Student/parent notification email delivery failed")
        return False


async def send_pending_student_parent_notification_emails(db: AsyncSession) -> None:
    """Deliver queued family alerts without delaying attendance/marks requests."""
    settings = get_settings()
    rows = (
        await db.execute(
            select(StudentParentNotification, User)
            .join(User, User.id == StudentParentNotification.user_id)
            .where(
                StudentParentNotification.email_sent_at.is_(None),
                StudentParentNotification.email_attempts < 5,
                User.is_active.is_(True),
            )
            .order_by(StudentParentNotification.created_at)
            .limit(50)
        )
    ).all()
    for notification, user in rows:
        if not user.email:
            notification.email_attempts += 1
            notification.email_error = "Recipient email is missing."
            continue
        url = f"{settings.site_url.rstrip('/')}{notification.href}"
        body = (
            f"Hello {user.first_name or 'there'},\n\n"
            f"{notification.title}\n{notification.body}\n\n"
            f"Open your Oshitech portal: {url}\n"
        )
        from app.core.emails import render, send_html_sync

        html = render(
            brand="erp", preheader=notification.title, badge="Notification", badge_color="#4f46e5",
            title=notification.title, greeting=f"Hello {user.first_name or 'there'},",
            intro=notification.body or notification.title, cta=("Open your Oshitech portal", url),
        )
        sent = await asyncio.to_thread(send_html_sync, user.email, f"Oshitech: {notification.title}", body, html)
        if sent:
            notification.email_sent_at = datetime.now(timezone.utc)
            notification.email_error = ""
        else:
            notification.email_attempts += 1
            notification.email_error = "Email delivery failed."
    await db.commit()


async def run_chat_purge_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await purge_expired_website_chats(db)
        except Exception:
            log.exception("Website chat purge failed")
        await asyncio.sleep(CHAT_PURGE_INTERVAL_SECONDS)


async def run_notification_email_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await send_pending_student_parent_notification_emails(db)
        except Exception:
            log.exception("Student/parent notification email delivery failed")
        await asyncio.sleep(NOTIFICATION_EMAIL_INTERVAL_SECONDS)


async def deliver_scheduled_communications(db: AsyncSession) -> None:
    """Fan out scheduled parent/teacher announcements once they become due."""
    due = (
        await db.execute(
            select(CommunicationMessage)
            .join(School, School.id == CommunicationMessage.school_id)
            .where(CommunicationMessage.delivered_at.is_(None), CommunicationMessage.publish_at <= datetime.now(timezone.utc), School.is_active.is_(True))
            .limit(100)
        )
    ).scalars().all()
    for message in due:
        await deliver_communication(db, message)


async def run_scheduled_communication_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await deliver_scheduled_communications(db)
        except Exception:
            log.exception("Scheduled communication delivery failed")
        await asyncio.sleep(SCHEDULED_COMMUNICATION_INTERVAL_SECONDS)


def _send_csv_report_sync(to: str, subject: str, csv_text: str) -> bool:
    settings = get_settings()
    message = MIMEMultipart()
    message["Subject"] = subject
    message["From"] = settings.default_from_email
    message["To"] = to
    message.attach(MIMEText("Your scheduled Oshitech report is attached.", "plain"))
    attachment = MIMEApplication(csv_text.encode("utf-8"), Name="oshitech-report.csv")
    attachment["Content-Disposition"] = 'attachment; filename="oshitech-report.csv"'
    message.attach(attachment)

    if not settings.email_host_user:
        log.info("Email (no SMTP configured) to=%s subject=%s (CSV attachment omitted from log)", to, subject)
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
        log.exception("Scheduled report email delivery failed")
        return False


async def _run_one_scheduled_report(db: AsyncSession, report_id) -> None:
    """Own short transaction per report (fresh row lock, like Django's
    `with transaction.atomic(): select_for_update().get(pk=...)`) — so committing
    one report's result never releases another due report's lock early."""
    now = datetime.now(timezone.utc)
    try:
        locked = (
            await db.execute(select(ScheduledReport).where(ScheduledReport.id == report_id).with_for_update())
        ).scalar_one_or_none()
        if locked is None or not locked.is_active or locked.next_run_at > datetime.now(timezone.utc):
            await db.rollback()
            return

        if locked.report_type == "attendance":
            total = await db.scalar(select(func.count()).select_from(Attendance).where(Attendance.school_id == locked.school_id))
        elif locked.report_type == "fees":
            total = await db.scalar(select(func.count()).select_from(FeeInvoice).where(FeeInvoice.school_id == locked.school_id))
        else:
            total = await db.scalar(select(func.count()).select_from(Result).where(Result.school_id == locked.school_id))
        school = (await db.execute(select(School).where(School.id == locked.school_id))).scalar_one()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["school", "report", "generated_at", "records"])
        writer.writerow([school.name, _REPORT_LABELS[locked.report_type], now.isoformat(), total])

        from app.core.emails import render, send_html_sync

        label = _REPORT_LABELS[locked.report_type]
        html = render(
            brand="erp", preheader=f"Your scheduled {label} report for {school.name} is attached.", badge="Scheduled report", badge_color="#4f46e5",
            title=f"{label} report", greeting="Hello,",
            intro=f"Your scheduled {label.lower()} report for {school.name} is attached to this email as a CSV file.",
            rows=[("School", school.name), ("Report", label), ("Records", str(total)), ("Generated", f"{now:%d %b %Y, %H:%M} UTC")],
            note=["You receive this because a scheduled report was set up in Oshitech ERP. Change or stop it from the Reports page."],
        )
        sent = await asyncio.to_thread(
            send_html_sync, locked.recipient_email, f"Oshitech {label} report",
            f"Hello,\n\nYour scheduled {label.lower()} report for {school.name} is attached.\nRecords: {total}\n\n— Oshitech Education ERP",
            html, [("oshitech-report.csv", output.getvalue().encode("utf-8"), "text/csv")],
        )
        if not sent:
            raise RuntimeError("Email backend did not accept the message.")

        locked.last_run_at = now
        locked.last_status = "sent"
        locked.last_error = ""
        locked.next_run_at = locked.next_run_at + _FREQUENCY_STEP[locked.frequency]
        await db.commit()
    except Exception as exc:
        await db.rollback()
        await db.execute(ScheduledReport.__table__.update().where(ScheduledReport.id == report_id).values(last_status="failed", last_error=str(exc)[:500]))
        await db.commit()


async def deliver_scheduled_reports(db: AsyncSession) -> None:
    """Send due school report summaries as CSV attachments with bounded retries."""
    now = datetime.now(timezone.utc)
    due_ids = (
        await db.execute(select(ScheduledReport.id).where(ScheduledReport.is_active.is_(True), ScheduledReport.next_run_at <= now).limit(50))
    ).scalars().all()
    for report_id in due_ids:
        await _run_one_scheduled_report(db, report_id)


async def run_scheduled_report_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await deliver_scheduled_reports(db)
        except Exception:
            log.exception("Scheduled report delivery failed")
        await asyncio.sleep(SCHEDULED_REPORT_INTERVAL_SECONDS)

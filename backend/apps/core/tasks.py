from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db.models import F, Q
from django.utils import timezone

@shared_task(ignore_result=True, acks_late=True, reject_on_worker_lost=True)
def purge_expired_website_chats():
    """Delete website chat conversations five minutes after the visitor closes them."""
    from .models import SupportRequest

    cutoff = timezone.now() - timedelta(minutes=5)
    SupportRequest.objects.filter(
        chat_token_hash__gt="",
        chat_closed_at__lte=cutoff,
    ).delete()


@shared_task(ignore_result=True, acks_late=True, reject_on_worker_lost=True)
def send_pending_student_parent_notification_emails():
    """Deliver queued family alerts without delaying attendance/marks requests."""
    from .models import StudentParentNotification

    pending = StudentParentNotification.objects.filter(
        email_sent_at__isnull=True,
        email_attempts__lt=5,
        user__is_active=True,
    ).select_related("user").order_by("created_at")[:50]
    for notification in pending:
        if not notification.user.email:
            StudentParentNotification.objects.filter(pk=notification.pk).update(
                email_attempts=F("email_attempts") + 1,
                email_error="Recipient email is missing.",
            )
            continue
        url = f"{settings.SITE_URL.rstrip('/')}{notification.href}"
        message = (
            f"Hello {notification.user.first_name or 'there'},\n\n"
            f"{notification.title}\n{notification.body}\n\n"
            f"Open your Oshitech portal: {url}\n"
        )
        try:
            from apps.stre.emails import render as render_email

            html = render_email(
                brand="erp", preheader=notification.title, badge="Notification", badge_color="#4f46e5",
                title=notification.title, greeting=f"Hello {notification.user.first_name or 'there'},",
                intro=notification.body or notification.title, cta=("Open your Oshitech portal", url),
            )
            email = EmailMultiAlternatives(
                subject=f"Oshitech: {notification.title}",
                body=message,
                from_email=getattr(settings, "NOREPLY_FROM_EMAIL", None) or settings.DEFAULT_FROM_EMAIL,
                to=[notification.user.email],
                reply_to=[r for r in [getattr(settings, "NOREPLY_REPLY_TO", "")] if r],
            )
            email.attach_alternative(html, "text/html")
            sent = email.send(fail_silently=False)
            if sent != 1:
                raise RuntimeError("Email backend did not accept the message.")
        except Exception:  # noqa: BLE001 - retries are bounded and tracked per notification
            StudentParentNotification.objects.filter(pk=notification.pk).update(
                email_attempts=F("email_attempts") + 1,
                email_error="Email delivery failed.",
            )
        else:
            StudentParentNotification.objects.filter(pk=notification.pk).update(
                email_sent_at=timezone.now(),
                email_error="",
            )


@shared_task(ignore_result=True, acks_late=True, reject_on_worker_lost=True)
def create_due_student_parent_notifications():
    """Queue scheduled notice, homework and fee reminder alerts."""
    from apps.campus.models import FeeInvoice, Homework, Notice, with_fee_invoice_totals
    from apps.core.student_parent_alerts import notify_student_parent_events
    from apps.students.models import Student

    today = timezone.localdate()
    start = today - timedelta(days=1)
    events = []
    notices = Notice.objects.filter(
        publish_on__gte=start,
        publish_on__lte=today,
        audience__in=[Notice.Audience.ALL, Notice.Audience.STUDENTS],
    ).filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today))
    for notice in notices.iterator(chunk_size=100):
        students = Student.objects.filter(school_id=notice.school_id, is_active=True)
        if notice.class_level:
            students = students.filter(class_level=notice.class_level)
        events.append({
            "school_id": notice.school_id,
            "student_ids": list(students.values_list("pk", flat=True)),
            "event_key": f"notice:{notice.pk}",
            "kind": "notice",
            "title": notice.title,
            "body": notice.body.strip() or f"A new {notice.get_category_display().lower()} has been published.",
        })

    for homework in Homework.objects.filter(
        assigned_on__gte=start, assigned_on__lte=today,
    ).select_related("subject").iterator(chunk_size=100):
        student_ids = Student.objects.filter(
            school_id=homework.school_id,
            classroom_id=homework.classroom_id,
            is_active=True,
        ).values_list("pk", flat=True)
        events.append({
            "school_id": homework.school_id,
            "student_ids": list(student_ids),
            "event_key": f"homework:{homework.pk}",
            "kind": "homework",
            "title": "New homework assigned",
            "body": f"{homework.title} · {homework.subject.name} · due {homework.due_date:%d %b %Y}.",
        })
    invoices = with_fee_invoice_totals(FeeInvoice.objects.filter(
        due_date__in=(today, today + timedelta(days=3)), school__is_active=True,
        student__is_active=True, student__user__is_active=True,
    ))
    for invoice in invoices.iterator(chunk_size=500):
        if invoice.balance <= 0:
            continue
        events.append({
            "school_id": invoice.school_id, "student_ids": [invoice.student_id],
            "event_key": f"fee-reminder:{invoice.pk}:{today.isoformat()}", "kind": "fee",
            "title": "School fee reminder",
            "body": f"{invoice.invoice_no} is due {invoice.due_date:%d %b %Y}. Open the portal to see the current balance.",
            "include_students": False,
        })
    notify_student_parent_events(events)


@shared_task(ignore_result=True, acks_late=True, reject_on_worker_lost=True)
def deliver_scheduled_communications():
    """Fan out scheduled parent/teacher announcements once they become due."""
    from .communication import deliver_communication
    from .models import CommunicationMessage

    due = CommunicationMessage.objects.filter(
        delivered_at__isnull=True, publish_at__lte=timezone.now(), school__is_active=True,
    ).select_related("school")[:100]
    for message in due:
        deliver_communication(message)


@shared_task(ignore_result=True, acks_late=True, reject_on_worker_lost=True)
def deliver_scheduled_reports():
    """Send due school report summaries as CSV attachments with bounded retries."""
    import csv
    import io
    from django.db import transaction
    from apps.attendance.models import Attendance
    from apps.exams.models import Result
    from apps.campus.models import FeeInvoice
    from .models import ScheduledReport

    now = timezone.now()
    due = ScheduledReport.objects.filter(is_active=True, next_run_at__lte=now).select_related("school")[:50]
    for report in due:
        try:
            with transaction.atomic():
                locked = ScheduledReport.objects.select_for_update().get(pk=report.pk)
                if not locked.is_active or locked.next_run_at > timezone.now():
                    continue
                if locked.report_type == ScheduledReport.ReportType.ATTENDANCE:
                    total = Attendance.objects.filter(school_id=locked.school_id).count()
                elif locked.report_type == ScheduledReport.ReportType.FEES:
                    total = FeeInvoice.objects.filter(school_id=locked.school_id).count()
                else:
                    total = Result.objects.filter(exam__school_id=locked.school_id).count()
                output = io.StringIO()
                writer = csv.writer(output)
                writer.writerow(["school", "report", "generated_at", "records"])
                writer.writerow([locked.school.name, locked.get_report_type_display(), timezone.now().isoformat(), total])
                from django.core.mail import EmailMultiAlternatives

                from apps.stre.emails import render as render_email

                label = locked.get_report_type_display()
                generated = timezone.now()
                html = render_email(
                    brand="erp", preheader=f"Your scheduled {label} report for {locked.school.name} is attached.", badge="Scheduled report", badge_color="#4f46e5",
                    title=f"{label} report", greeting="Hello,",
                    intro=f"Your scheduled {label.lower()} report for {locked.school.name} is attached to this email as a CSV file.",
                    rows=[("School", locked.school.name), ("Report", label), ("Records", str(total)), ("Generated", f"{generated:%d %b %Y, %H:%M} UTC")],
                    note=["You receive this because a scheduled report was set up in Oshitech ERP. Change or stop it from the Reports page."],
                )
                message = EmailMultiAlternatives(
                    subject=f"Oshitech {label} report",
                    body=f"Hello,\n\nYour scheduled {label.lower()} report for {locked.school.name} is attached.\nRecords: {total}\n\n— Oshitech Education ERP",
                    from_email=getattr(settings, "NOREPLY_FROM_EMAIL", None) or settings.DEFAULT_FROM_EMAIL,
                    to=[locked.recipient_email],
                    reply_to=[r for r in [getattr(settings, "NOREPLY_REPLY_TO", "")] if r],
                )
                message.attach_alternative(html, "text/html")
                message.attach("oshitech-report.csv", output.getvalue(), "text/csv")
                message.send(fail_silently=False)
                locked.last_run_at = timezone.now()
                locked.last_status = "sent"
                locked.last_error = ""
                locked.next_run_at = locked.next_run_at + (timedelta(days=1) if locked.frequency == ScheduledReport.Frequency.DAILY else timedelta(days=7) if locked.frequency == ScheduledReport.Frequency.WEEKLY else timedelta(days=30))
                locked.save(update_fields=["last_run_at", "last_status", "last_error", "next_run_at", "updated_at"])
        except Exception as exc:  # noqa: BLE001 - persist failure for admin retry
            ScheduledReport.objects.filter(pk=report.pk).update(last_status="failed", last_error=str(exc)[:500])

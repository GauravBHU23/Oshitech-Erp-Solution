from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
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
            sent = send_mail(
                subject=f"Oshitech: {notification.title}",
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[notification.user.email],
                fail_silently=False,
            )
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
    """Publish scheduled notice/homework alerts on their assigned date."""
    from apps.campus.models import Homework, Notice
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
    notify_student_parent_events(events)

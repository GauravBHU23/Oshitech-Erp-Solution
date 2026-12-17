from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .models import SchoolSubscription, SubscriptionStatus


@shared_task(
    ignore_result=True,
    acks_late=True,
    reject_on_worker_lost=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_kwargs={"max_retries": 5},
)
def send_subscription_expiry_reminders():
    today = timezone.localdate()
    target = today + timedelta(days=7)
    for sub in SchoolSubscription.objects.filter(status=SubscriptionStatus.ACTIVE, expires_at__date=target, last_reminder_sent_on__isnull=True).select_related("school"):
        recipients = list(sub.school.users.filter(role="school_admin", is_active=True).values_list("email", flat=True))
        if not recipients:
            continue
        delivered = send_mail(
            subject=f"Oshitech ERP plan expires in 7 days — {sub.school.name}",
            message=(f"Hello,\n\nYour Oshitech ERP {sub.plan.title()} plan for {sub.school.name} expires on {sub.expires_at:%d %b %Y}. "
                     f"Renew before expiry to keep all modules available. A 3-day grace period is provided after expiry.\n\n{settings.SITE_URL}"),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=False,
        )
        if not delivered:
            raise RuntimeError(f"Expiry reminder email was not accepted for {sub.school_id}")
        SchoolSubscription.objects.filter(pk=sub.pk).update(last_reminder_sent_on=today, updated_at=timezone.now())

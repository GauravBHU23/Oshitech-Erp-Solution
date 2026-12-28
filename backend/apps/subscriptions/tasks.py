from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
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
        from apps.stre.emails import render as render_email

        html = render_email(
            brand="erp", preheader=f"Your plan for {sub.school.name} expires in 7 days", badge="Plan reminder", badge_color="#d97706",
            title="Your plan expires in 7 days", greeting="Hello,",
            intro=(f"Your Oshitech ERP {sub.plan.title()} plan for {sub.school.name} expires on {sub.expires_at:%d %b %Y}. "
                   "Renew before expiry to keep all modules available. A 3-day grace period is provided after expiry."),
            rows=[("School", sub.school.name), ("Plan", sub.plan.title()), ("Expires on", f"{sub.expires_at:%d %b %Y}")],
            cta=("Renew plan", f"{settings.SITE_URL.rstrip('/')}/plans"),
        )
        email = EmailMultiAlternatives(
            subject=f"Oshitech ERP plan expires in 7 days — {sub.school.name}",
            body=(f"Hello,\n\nYour Oshitech ERP {sub.plan.title()} plan for {sub.school.name} expires on {sub.expires_at:%d %b %Y}. "
                     f"Renew before expiry to keep all modules available. A 3-day grace period is provided after expiry.\n\n{settings.SITE_URL}"),
            from_email=getattr(settings, "NOREPLY_FROM_EMAIL", None) or settings.DEFAULT_FROM_EMAIL,
            to=recipients,
            reply_to=[r for r in [getattr(settings, "NOREPLY_REPLY_TO", "")] if r],
        )
        email.attach_alternative(html, "text/html")
        delivered = email.send(fail_silently=False)
        if not delivered:
            raise RuntimeError(f"Expiry reminder email was not accepted for {sub.school_id}")
        SchoolSubscription.objects.filter(pk=sub.pk).update(last_reminder_sent_on=today, updated_at=timezone.now())


@shared_task(ignore_result=True, acks_late=True, reject_on_worker_lost=True)
def renew_phonepe_subscriptions():
    """PhonePe Autopay renewal. Cashfree khud har cycle charge karta tha; PhonePe me merchant ko har cycle
    pehle "notify" bhejna padta hai (PhonePe 24 ghante baad auto-debit karta hai). Expiry se 2 din pehle notify,
    phir order COMPLETED hone par plan agle term tak badhao. Ek cycle ka sirf ek safal debit."""
    import time

    from django.db import transaction

    from apps.core import phonepe

    from .payments import is_phonepe
    from .plans import term_end

    if not phonepe.enabled():
        return
    now = timezone.now()
    due = SchoolSubscription.objects.filter(
        status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE], cashfree_subscription_id__startswith="OSHPP_",
        expires_at__isnull=False, expires_at__lte=now + timedelta(days=2),
    )
    for sub in due:
        if not is_phonepe(sub.cashfree_subscription_id) or (sub.grace_until and now > sub.grace_until):
            continue
        payload = dict(sub.provider_payload or {})
        renewal = dict(payload.get("renewal") or {})
        cycle = sub.expires_at.isoformat()
        try:
            if renewal.get("cycle") == cycle and renewal.get("order_id") and not renewal.get("failed"):
                order = phonepe.order_status(renewal["order_id"])
                paid = phonepe.completed_payment(order)
                if paid and paid[1] == phonepe.paise(sub.amount):
                    with transaction.atomic():
                        fresh = SchoolSubscription.objects.select_for_update().get(pk=sub.pk)
                        if fresh.expires_at.isoformat() != cycle:
                            continue  # kisi aur run ne pehle hi badha diya
                        new_expiry = term_end(fresh.expires_at, fresh.plan)
                        payload["renewal"] = {"last_cycle": cycle, "last_order_id": renewal["order_id"]}
                        SchoolSubscription.objects.filter(pk=sub.pk).update(
                            status=SubscriptionStatus.ACTIVE, starts_at=fresh.expires_at, expires_at=new_expiry,
                            grace_until=new_expiry + timedelta(days=3), last_payment_id=paid[0][:100],
                            last_reminder_sent_on=None, provider_payload=payload, updated_at=timezone.now(),
                        )
                elif order is None or (isinstance(order, dict) and order.get("state") == "FAILED"):
                    # None: notify PhonePe tak pahuncha hi nahi (network) -> dobara bhejna safe hai.
                    renewal.update(failed=True, attempts=int(renewal.get("attempts") or 1))
                    payload["renewal"] = renewal
                    SchoolSubscription.objects.filter(pk=sub.pk).update(provider_payload=payload, updated_at=timezone.now())
                continue
            if int(renewal.get("attempts") or 0) >= 3 and renewal.get("cycle") == cycle:
                continue  # 3 baar fail: admin ko khud renew karna hoga (grace period ke baad plan expire)
            status = phonepe.subscription_status(sub.cashfree_subscription_id)
            if str(status.get("state") or "").upper() != "ACTIVE":
                continue
            order_id = f"OSHPPR_{sub.pk.hex[:20]}_{int(time.time())}"
            # Pehle DB me (row lock ke saath) order likho, phir PhonePe ko notify: do worker / dono backend
            # ek saath chalein to bhi ek cycle ka ek hi debit.
            with transaction.atomic():
                fresh = SchoolSubscription.objects.select_for_update().get(pk=sub.pk)
                current = dict((fresh.provider_payload or {}).get("renewal") or {})
                if fresh.expires_at.isoformat() != cycle or (current.get("cycle") == cycle and current.get("order_id") and not current.get("failed")):
                    continue
                attempts = (int(current.get("attempts") or 0) if current.get("cycle") == cycle else 0) + 1
                payload = dict(fresh.provider_payload or {})
                payload["renewal"] = {"cycle": cycle, "order_id": order_id, "attempts": attempts, "notified_at": timezone.now().isoformat()}
                SchoolSubscription.objects.filter(pk=sub.pk).update(provider_payload=payload, updated_at=timezone.now())
            phonepe.notify_redemption(order_id, sub.cashfree_subscription_id, phonepe.paise(sub.amount))
        except phonepe.PhonePeError:
            continue  # agla run dobara koshish karega

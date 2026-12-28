import logging
import uuid

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from apps.stre.payments import PaymentError

from .fee_checkout import checkout_status, merchant_account
from .models import FeeCheckout

logger = logging.getLogger(__name__)


@shared_task(ignore_result=True)
def reconcile_school_fee_checkouts():
    if not settings.SCHOOL_FEE_CASHFREE_ACCOUNTS and not getattr(settings, "SCHOOL_FEE_PHONEPE_ACCOUNTS", None):
        return
    lock_key = "school-fee-checkout-reconciliation"
    token = uuid.uuid4().hex
    if not cache.add(lock_key, token, timeout=120):
        return
    try:
        checkouts = FeeCheckout.objects.filter(closed=False).select_related("invoice").order_by("updated_at", "pk")[:5]
        for checkout in checkouts:
            FeeCheckout.objects.filter(pk=checkout.pk, closed=False).update(updated_at=timezone.now())
            account = merchant_account(checkout.invoice.school_id)
            if account is None:
                continue
            try:
                checkout_status(checkout, account, None)
            except PaymentError as error:
                logger.warning("School fee checkout %s reconciliation failed (%s)", checkout.pk, error.status or "payment data")
    finally:
        if cache.get(lock_key) == token:
            cache.delete(lock_key)

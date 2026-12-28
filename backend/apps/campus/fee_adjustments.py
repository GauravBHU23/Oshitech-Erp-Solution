import logging
from datetime import datetime
from datetime import timezone as dt_timezone
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from apps.core import phonepe
from apps.core.audit import log_action
from apps.stre.payments import PaymentError, cashfree_request

from .fee_checkout import PaymentUnavailable, check_no_pending_checkout, merchant_account, merchant_key
from .models import FeeAdjustment, FeeCheckout, FeeInvoice, FeePayment

logger = logging.getLogger(__name__)


class CashfreeRefundInput(serializers.Serializer):
    refund_id = serializers.RegexField(r"\A[A-Za-z0-9_-]+\Z", max_length=100)
    reason = serializers.CharField(max_length=250)


class OfflineAdjustmentInput(serializers.Serializer):
    kind = serializers.ChoiceField(choices=[FeeAdjustment.Kind.OFFLINE_REFUND, FeeAdjustment.Kind.CORRECTION])
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    effective_date = serializers.DateField(default=timezone.localdate)
    reference = serializers.CharField(max_length=100)
    reason = serializers.CharField(max_length=250)


def verify_phonepe_refund(payment, checkout, refund_id, account):
    """PhonePe refund (school ne PhonePe dashboard se kiya) ko merchantRefundId se verify karo."""
    try:
        refund = phonepe.refund_status(refund_id, account=account)
    except phonepe.PhonePeError as error:
        if error.status in (400, 404):
            raise ValidationError("PhonePe could not find this refund for the receipt. Use the merchant refund ID.") from None
        logger.warning("PhonePe refund verification failed for payment %s (%s)", payment.pk, error.status)
        raise PaymentUnavailable() from error
    if not isinstance(refund, dict) or refund.get("originalMerchantOrderId") != checkout.order_id:
        raise ValidationError("The refund details do not match this receipt.")
    if refund.get("state") != "COMPLETED":
        raise ValidationError("PhonePe has not confirmed this refund as successful.")
    try:
        amount = (Decimal(int(refund.get("amount"))) / 100).quantize(Decimal("0.01"))
        if not Decimal("0") < amount <= payment.amount:
            raise ValueError
        effective_date = timezone.localdate(datetime.fromtimestamp(int(refund.get("timestamp")) / 1000, tz=dt_timezone.utc))
    except (InvalidOperation, TypeError, ValueError, OverflowError, OSError):
        raise ValidationError("PhonePe returned an invalid refund amount or date.") from None
    return {"kind": FeeAdjustment.Kind.CASHFREE_REFUND, "amount": amount, "effective_date": effective_date, "reference": refund_id}


def verify_cashfree_refund(payment, checkout, refund_id):
    """Online (gateway) refund verify: checkout jis gateway ka tha (PhonePe / Cashfree) usi se."""
    account = merchant_account(payment.school_id)
    if checkout.merchant_key.startswith("phonepe:"):
        if not account or checkout.merchant_key != merchant_key(account):
            raise ValidationError("The original PhonePe account must be configured to verify this refund.")
        return verify_phonepe_refund(payment, checkout, refund_id, account)
    if not account or checkout.merchant_key != merchant_key(account):
        raise ValidationError("The original Cashfree account must be configured to verify this refund.")
    try:
        refund = cashfree_request("GET", f"/orders/{checkout.order_id}/refunds/{refund_id}", account=account)
    except PaymentError as error:
        if error.status == 404:
            raise ValidationError("Cashfree could not find this refund for the receipt. Use the merchant refund ID.") from None
        logger.warning("Cashfree refund verification failed for payment %s (%s)", payment.pk, error.status)
        raise PaymentUnavailable() from error

    if (not isinstance(refund, dict) or refund.get("order_id") != checkout.order_id
            or refund.get("refund_id") != refund_id or str(refund.get("cf_payment_id")) != checkout.gateway_payment_id
            or refund.get("refund_currency") != "INR"):
        raise ValidationError("The refund details do not match this receipt.")
    if refund.get("refund_status") != "SUCCESS":
        raise ValidationError("Cashfree has not confirmed this refund as successful.")
    try:
        amount = Decimal(str(refund.get("refund_amount")))
        if not amount.is_finite() or not Decimal("0") < amount <= payment.amount or amount != amount.quantize(Decimal("0.01")):
            raise ValueError
        processed = parse_datetime(refund.get("processed_at") or "")
        if not processed or timezone.is_naive(processed):
            raise ValueError
        effective_date = timezone.localdate(processed)
    except (InvalidOperation, TypeError, ValueError, OverflowError):
        raise ValidationError("Cashfree returned an invalid refund amount or processing date.") from None
    return {"kind": FeeAdjustment.Kind.CASHFREE_REFUND, "amount": amount, "effective_date": effective_date, "reference": refund_id}


@transaction.atomic
def record_adjustment(payment, request, *, kind, amount, effective_date, reference, reason):
    invoice = get_object_or_404(FeeInvoice.objects.select_for_update(), pk=payment.invoice_id)
    payment = get_object_or_404(FeePayment, pk=payment.pk, invoice=invoice)
    existing = payment.adjustments.filter(reference=reference).first()
    if existing:
        if (existing.kind, existing.amount, existing.effective_date) != (kind, amount, effective_date):
            raise ValidationError("This reference is already used for a different adjustment on the receipt.")
        return existing, False

    check_no_pending_checkout(invoice)
    if kind != FeeAdjustment.Kind.CASHFREE_REFUND and FeeCheckout.objects.filter(payment=payment).exists():
        raise ValidationError("Refund this payment through the payment gateway (PhonePe / Cashfree) and verify the completed refund here.")
    if not payment.paid_on <= effective_date <= timezone.localdate():
        raise ValidationError({"effective_date": "Use a date from the payment date through today."})
    adjusted = payment.adjustments.aggregate(total=Sum("amount", default=Decimal("0")))["total"]
    if amount > payment.amount - adjusted:
        raise ValidationError({"amount": f"Only ₹{payment.amount - adjusted} remains on this receipt."})

    adjustment = payment.adjustments.create(
        kind=kind, amount=amount, effective_date=effective_date, reference=reference, reason=reason, recorded_by=request.user,
    )
    log_action(request, "fee_payment_adjusted", payment, {
        "adjustment_id": str(adjustment.pk), "kind": kind, "amount": str(amount), "reference": reference,
        "effective_date": effective_date.isoformat(), "reason": reason,
    })
    return adjustment, True

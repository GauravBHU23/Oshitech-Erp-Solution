"""Port of apps/campus/fee_adjustments.py — refund/correction recording against
a FeePayment (Cashfree-verified refund or an offline correction), idempotent on
(payment, reference)."""
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.campus.fee_checkout import PaymentUnavailable, check_no_pending_checkout, merchant_account, merchant_key
from app.campus.models import FeeAdjustment, FeeCheckout, FeeInvoice, FeePayment
from app.campus.payments import PaymentError, cashfree_request
from app.core.audit import log_action
from app.core.errors import ApiError


async def verify_phonepe_refund(payment: FeePayment, checkout: FeeCheckout, refund_id: str, account: dict) -> dict:
    from app.campus.fee_checkout import _order_id
    from app.core import phonepe

    try:
        refund = await phonepe.refund_status(refund_id, account=account)
    except phonepe.PhonePeError as error:
        if error.status in (400, 404):
            raise ApiError(400, "PhonePe could not find this refund for the receipt. Use the merchant refund ID.") from None
        raise PaymentUnavailable() from error
    if not isinstance(refund, dict) or refund.get("originalMerchantOrderId") != _order_id(checkout.id):
        raise ApiError(400, "The refund details do not match this receipt.")
    if refund.get("state") != "COMPLETED":
        raise ApiError(400, "PhonePe has not confirmed this refund as successful.")
    try:
        amount = (Decimal(int(refund.get("amount"))) / 100).quantize(Decimal("0.01"))
        if not Decimal("0") < amount <= payment.amount:
            raise ValueError
        effective_date = datetime.fromtimestamp(int(refund.get("timestamp")) / 1000, tz=timezone.utc).date()
    except (InvalidOperation, TypeError, ValueError, OverflowError, OSError):
        raise ApiError(400, "PhonePe returned an invalid refund amount or date.") from None
    return {"kind": "cashfree_refund", "amount": amount, "effective_date": effective_date, "reference": refund_id}


async def verify_cashfree_refund(payment: FeePayment, checkout: FeeCheckout, refund_id: str) -> dict:
    """Online (gateway) refund: checkout jis gateway ka tha (PhonePe / Cashfree) usi se verify."""
    account = merchant_account(payment.school_id)
    if checkout.merchant_key.startswith("phonepe:"):
        if not account or checkout.merchant_key != merchant_key(account):
            raise ApiError(400, "The original PhonePe account must be configured to verify this refund.")
        return await verify_phonepe_refund(payment, checkout, refund_id, account)
    if not account or checkout.merchant_key != merchant_key(account):
        raise ApiError(400, "The original Cashfree account must be configured to verify this refund.")
    from app.campus.fee_checkout import _order_id

    try:
        refund = await cashfree_request("GET", f"/orders/{_order_id(checkout.id)}/refunds/{refund_id}", account=account)
    except PaymentError as error:
        if error.status == 404:
            raise ApiError(400, "Cashfree could not find this refund for the receipt. Use the merchant refund ID.") from None
        raise PaymentUnavailable() from error

    if (
        not isinstance(refund, dict) or refund.get("order_id") != _order_id(checkout.id)
        or refund.get("refund_id") != refund_id or str(refund.get("cf_payment_id")) != checkout.gateway_payment_id
        or refund.get("refund_currency") != "INR"
    ):
        raise ApiError(400, "The refund details do not match this receipt.")
    if refund.get("refund_status") != "SUCCESS":
        raise ApiError(400, "Cashfree has not confirmed this refund as successful.")

    try:
        amount = Decimal(str(refund.get("refund_amount")))
        if not amount.is_finite() or not Decimal("0") < amount <= payment.amount or amount != amount.quantize(Decimal("0.01")):
            raise ValueError
        processed_raw = refund.get("processed_at") or ""
        processed = datetime.fromisoformat(processed_raw.replace("Z", "+00:00")) if processed_raw else None
        if not processed or processed.tzinfo is None:
            raise ValueError
        effective_date = processed.astimezone(timezone.utc).date()
    except (InvalidOperation, TypeError, ValueError, OverflowError):
        raise ApiError(400, "Cashfree returned an invalid refund amount or processing date.") from None
    return {"kind": "cashfree_refund", "amount": amount, "effective_date": effective_date, "reference": refund_id}


async def record_adjustment(
    db: AsyncSession, payment: FeePayment, request, *, kind: str, amount: Decimal, effective_date: date, reference: str, reason: str, recorded_by_id,
) -> tuple[FeeAdjustment, bool]:
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == payment.invoice_id).with_for_update())).scalar_one()
    payment = (await db.execute(select(FeePayment).where(FeePayment.id == payment.id, FeePayment.invoice_id == invoice.id))).scalar_one()

    existing = (await db.execute(select(FeeAdjustment).where(FeeAdjustment.payment_id == payment.id, FeeAdjustment.reference == reference))).scalar_one_or_none()
    if existing:
        if (existing.kind, existing.amount, existing.effective_date) != (kind, amount, effective_date):
            raise ApiError(400, "This reference is already used for a different adjustment on the receipt.")
        return existing, False

    await check_no_pending_checkout(db, invoice)
    if kind != "cashfree_refund" and await db.scalar(select(FeeCheckout.id).where(FeeCheckout.payment_id == payment.id)):
        raise ApiError(400, "Refund this payment through Cashfree and verify the completed refund here.")
    if not (payment.paid_on <= effective_date <= date.today()):
        raise ApiError(400, {"effective_date": ["Use a date from the payment date through today."]})

    adjusted = await db.scalar(select(func.coalesce(func.sum(FeeAdjustment.amount), 0)).where(FeeAdjustment.payment_id == payment.id)) or Decimal("0")
    if amount > payment.amount - adjusted:
        raise ApiError(400, {"amount": [f"Only ₹{payment.amount - adjusted} remains on this receipt."]})

    import uuid

    adjustment = FeeAdjustment(
        id=uuid.uuid4(), payment_id=payment.id, kind=kind, amount=amount, effective_date=effective_date,
        reference=reference, reason=reason, recorded_by_id=recorded_by_id,
    )
    db.add(adjustment)
    await db.flush()
    await log_action(
        db, request, "fee_payment_adjusted", user_id=recorded_by_id, model_name="FeePayment", object_id=payment.id, school_id=payment.school_id,
        changes={"adjustment_id": str(adjustment.id), "kind": kind, "amount": str(amount), "reference": reference, "effective_date": effective_date.isoformat(), "reason": reason},
    )
    return adjustment, True

from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import APIException, ValidationError

from apps.core.audit import log_action
from apps.core.models import AuditLog
from apps.core.validators import normalize_mobile
from apps.stre.payments import PaymentError, cashfree_request

from .models import FeeCheckout, FeeInvoice, FeePayment


class PaymentUnavailable(APIException):
    status_code = 502
    default_detail = "Could not verify with the payment provider. Please check the payment status again shortly."


def merchant_account(school_id):
    accounts = settings.SCHOOL_FEE_CASHFREE_ACCOUNTS
    account = accounts.get(str(school_id)) if isinstance(accounts, dict) else None
    if (
        isinstance(account, dict)
        and account.get("mode") in ("sandbox", "production")
        and account.get("app_id")
        and account.get("secret_key")
        and settings.SITE_URL.startswith("https://")
    ):
        return account
    return None


def check_no_pending_checkout(invoice):
    if invoice.online_checkouts.filter(closed=False).exists():
        raise ValidationError("An online payment is open for this invoice. Check its status before changing the invoice or recording another payment.")


def merchant_key(account):
    return f"{account['mode']}:{account['app_id']}"


@transaction.atomic
def reserve_checkout(invoice_id, user, account):
    invoice = FeeInvoice.objects.select_for_update().get(pk=invoice_id)
    checkout = invoice.online_checkouts.filter(closed=False).first()
    if checkout:
        return checkout
    balance = invoice.balance
    if balance < Decimal("1.00"):
        raise ValidationError("The balance must be at least ₹1 to pay online.")
    try:
        phone = normalize_mobile(user.phone)
    except ValidationError:
        phone = ""
    if not phone:
        raise ValidationError("Add a valid mobile number to your profile before paying online.")
    return invoice.online_checkouts.create(
        amount=balance, merchant_key=merchant_key(account), customer_phone=phone,
        expires_at=timezone.now() + timedelta(minutes=30),
    )


def _gateway_order(checkout, account):
    try:
        return cashfree_request("GET", f"/orders/{checkout.order_id}", account=account)
    except PaymentError as error:
        if error.status != 404:
            raise
        return None


def _create_gateway_order(checkout, account):
    site = settings.SITE_URL.rstrip("/")
    return cashfree_request("POST", "/orders", {
        "order_id": checkout.order_id,
        "order_amount": float(checkout.amount),
        "order_currency": "INR",
        "order_expiry_time": checkout.expires_at.isoformat(timespec="seconds"),
        "customer_details": {"customer_id": checkout.order_id, "customer_phone": checkout.customer_phone},
        "order_meta": {
            "return_url": f"{site}/parent-dashboard?fee_checkout={checkout.pk}",
            "notify_url": f"{site}/api/v1/fee-checkouts/cashfree-webhook/",
        },
    }, account=account, idempotency_key=checkout.pk)


def _matches_amount(value, expected):
    try:
        return Decimal(str(value)) == expected
    except InvalidOperation:
        return False


@transaction.atomic
def _settle_checkout(checkout, gateway_payment, request):
    invoice = FeeInvoice.objects.select_for_update().get(pk=checkout.invoice_id)
    checkout = FeeCheckout.objects.get(pk=checkout.pk)
    if checkout.payment_id:
        return checkout.payment
    payment_id = str(gateway_payment.get("cf_payment_id") or "")
    if not payment_id or len(payment_id) > 100 or checkout.amount > invoice.balance:
        raise PaymentError("The confirmed payment needs review by the school office.")
    paid_at = parse_datetime(gateway_payment.get("payment_completion_time") or "")
    paid_on = timezone.localdate(paid_at) if paid_at and timezone.is_aware(paid_at) else timezone.localdate()
    payment = FeePayment.objects.create(
        school_id=invoice.school_id, invoice=invoice, amount=checkout.amount, paid_on=paid_on,
        mode=FeePayment.Mode.ONLINE, reference=payment_id,
    )
    checkout.payment = payment
    checkout.gateway_payment_id = payment_id
    checkout.closed = True
    checkout.save(update_fields=["payment", "gateway_payment_id", "closed", "updated_at"])
    changes = {"order_id": checkout.order_id, "payment_id": payment_id}
    if request is None:
        AuditLog.objects.create(
            action="school_fee_payment_verified", school_id=payment.school_id,
            model="FeePayment", object_id=str(payment.pk), changes=changes,
        )
    else:
        log_action(request, "school_fee_payment_verified", payment, changes)
    return payment


def _close_checkout(checkout):
    FeeCheckout.objects.filter(pk=checkout.pk, payment__isnull=True).update(closed=True, updated_at=timezone.now())


def checkout_status(checkout, account, request, *, start=False):
    result = {"checkout_id": str(checkout.pk)}
    if checkout.payment_id:
        return {**result, "status": "paid", "payment_id": str(checkout.payment_id)}
    if checkout.merchant_key != merchant_key(account):
        raise PaymentError("The order belongs to a different merchant account.")
    if checkout.closed and start:
        return {**result, "status": "expired"}

    order = _gateway_order(checkout, account)
    if order is None:
        if checkout.expires_at <= timezone.now():
            _close_checkout(checkout)
            return {**result, "status": "expired"}
        if not start:
            return {**result, "status": "pending"}
        order = _create_gateway_order(checkout, account)

    if (
        not isinstance(order, dict) or order.get("order_id") != checkout.order_id or order.get("order_currency") != "INR"
        or not _matches_amount(order.get("order_amount"), checkout.amount)
    ):
        raise PaymentError("The order details do not match the invoice.")

    order_status = order.get("order_status")
    payments = cashfree_request("GET", f"/orders/{checkout.order_id}/payments", account=account)
    if not isinstance(payments, list) or any(not isinstance(payment, dict) for payment in payments):
        raise PaymentError("The payment provider returned an invalid payment list.")
    successful = [payment for payment in payments if payment.get("payment_status") == "SUCCESS"]
    if order_status == "PAID" or successful:
        if order_status != "PAID" or len(successful) != 1:
            return {**result, "status": "pending"}
        payment = successful[0]
        if payment.get("payment_currency") != "INR" or not _matches_amount(payment.get("payment_amount"), checkout.amount):
            raise PaymentError("The confirmed payment amount or currency does not match the invoice.")
        receipt = _settle_checkout(checkout, payment, request)
        return {**result, "status": "paid", "payment_id": str(receipt.pk)}

    final_payment_statuses = {"FAILED", "USER_DROPPED", "VOID", "CANCELLED"}
    attempts_pending = any(payment.get("payment_status") not in final_payment_statuses for payment in payments)
    if not attempts_pending and order_status in ("EXPIRED", "TERMINATED"):
        _close_checkout(checkout)
        return {**result, "status": "expired"}
    if start and not attempts_pending and order_status == "ACTIVE" and order.get("payment_session_id"):
        return {**result, "status": "ready", "payment_session_id": order["payment_session_id"], "mode": account["mode"]}
    return {**result, "status": "pending"}

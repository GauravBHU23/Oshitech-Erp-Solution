"""Port of apps/campus/fee_checkout.py — online fee-payment checkout flow
(reserve, poll/verify status against Cashfree, settle on confirmed payment).
This is the financial-correctness-critical path: amounts always come from
invoice.balance computed server-side (never trusted from the client), and
settlement is idempotent (checks checkout.payment_id before creating a new
FeePayment) — matching the Django version exactly."""
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.campus.models import FeeCheckout, FeeInvoice, FeePayment
from app.campus.payments import PaymentError, cashfree_request
from app.config import get_settings
from app.core import phonepe
from app.core.audit import log_action
from app.core.errors import ApiError
from app.core.validators import normalize_mobile


class PaymentUnavailable(Exception):
    """Mirrors Django's PaymentUnavailable APIException (status 502)."""


def merchant_account(school_id) -> dict | None:
    """School ka apna merchant: PhonePe (pehle) ya Cashfree (backup)."""
    settings = get_settings()
    if not settings.site_url.startswith("https://"):
        return None
    pp = settings.school_fee_phonepe_accounts_dict.get(str(school_id))
    if isinstance(pp, dict) and phonepe.valid_account({**pp, "mode": pp.get("mode", "production")}):
        return {**pp, "mode": pp.get("mode", "production"), "client_version": str(pp.get("client_version") or "1"), "provider": "phonepe"}
    accounts = settings.school_fee_cashfree_accounts_dict
    account = accounts.get(str(school_id)) if isinstance(accounts, dict) else None
    if (
        isinstance(account, dict)
        and account.get("mode") in ("sandbox", "production")
        and account.get("app_id")
        and account.get("secret_key")
    ):
        return account
    return None


def merchant_key(account: dict) -> str:
    if account.get("provider") == "phonepe":
        return f"phonepe:{account['mode']}:{account['client_id']}"
    return f"{account['mode']}:{account['app_id']}"


async def check_no_pending_checkout(db: AsyncSession, invoice: FeeInvoice) -> None:
    if await db.scalar(select(FeeCheckout.id).where(FeeCheckout.invoice_id == invoice.id, FeeCheckout.closed.is_(False))):
        raise ApiError(400, "An online payment is open for this invoice. Check its status before changing the invoice or recording another payment.")


def _order_id(checkout_id: uuid.UUID) -> str:
    return f"fee_{checkout_id.hex}"


async def reserve_checkout(db: AsyncSession, invoice_id: uuid.UUID, user, account: dict) -> FeeCheckout:
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == invoice_id).with_for_update())).scalar_one()
    existing = (await db.execute(select(FeeCheckout).where(FeeCheckout.invoice_id == invoice.id, FeeCheckout.closed.is_(False)))).scalar_one_or_none()
    if existing:
        return existing

    from app.campus.fees_router import _invoice_out

    invoice_row = await _invoice_out(db, invoice)
    balance = invoice_row["balance"]
    if balance < Decimal("1.00"):
        raise ApiError(400, "The balance must be at least ₹1 to pay online.")
    try:
        phone = normalize_mobile(user.phone)
    except ValueError:
        phone = ""
    if not phone:
        raise ApiError(400, "Add a valid mobile number to your profile before paying online.")

    checkout = FeeCheckout(
        id=uuid.uuid4(), invoice_id=invoice.id, amount=balance, merchant_key=merchant_key(account),
        customer_phone=phone, expires_at=datetime.now(timezone.utc) + timedelta(minutes=30), closed=False,
    )
    db.add(checkout)
    await db.flush()
    return checkout


async def _gateway_order(checkout: FeeCheckout, account: dict) -> dict | None:
    try:
        return await cashfree_request("GET", f"/orders/{_order_id(checkout.id)}", account=account)
    except PaymentError as error:
        if error.status != 404:
            raise
        return None


async def _create_gateway_order(checkout: FeeCheckout, account: dict) -> dict:
    settings = get_settings()
    site = settings.site_url.rstrip("/")
    order_id = _order_id(checkout.id)
    return await cashfree_request("POST", "/orders", {
        "order_id": order_id,
        "order_amount": float(checkout.amount),
        "order_currency": "INR",
        "order_expiry_time": checkout.expires_at.isoformat(timespec="seconds"),
        "customer_details": {"customer_id": order_id, "customer_phone": checkout.customer_phone},
        "order_meta": {
            "return_url": f"{site}/parent-dashboard?fee_checkout={checkout.id}",
            "notify_url": f"{site}/api/v1/fee-checkouts/cashfree-webhook/",
        },
    }, account=account, idempotency_key=checkout.id)


def _matches_amount(value, expected: Decimal) -> bool:
    try:
        return Decimal(str(value)) == expected
    except InvalidOperation:
        return False


async def _settle_checkout(db: AsyncSession, checkout: FeeCheckout, gateway_payment: dict, request) -> FeePayment:
    """gateway_payment: Cashfree payment dict, ya PhonePe ke liye {"cf_payment_id": txn, "payment_completion_time": iso}."""
    invoice = (await db.execute(select(FeeInvoice).where(FeeInvoice.id == checkout.invoice_id).with_for_update())).scalar_one()
    checkout = (await db.execute(select(FeeCheckout).where(FeeCheckout.id == checkout.id))).scalar_one()
    if checkout.payment_id:
        return (await db.execute(select(FeePayment).where(FeePayment.id == checkout.payment_id))).scalar_one()

    payment_id = str(gateway_payment.get("cf_payment_id") or "")
    if not payment_id or len(payment_id) > 100 or checkout.amount > invoice.amount - invoice.discount + invoice.fine:
        raise PaymentError("The confirmed payment needs review by the school office.")

    from datetime import date as date_type

    completion_time = gateway_payment.get("payment_completion_time") or ""
    paid_on = date_type.today()
    try:
        parsed = datetime.fromisoformat(completion_time.replace("Z", "+00:00")) if completion_time else None
        if parsed and parsed.tzinfo is not None:
            paid_on = parsed.date()
    except ValueError:
        pass

    def _new_receipt_no() -> str:
        return "RCT-" + secrets.token_hex(4).upper()

    payment = FeePayment(
        id=uuid.uuid4(), school_id=invoice.school_id, invoice_id=invoice.id, receipt_no=_new_receipt_no(),
        amount=checkout.amount, paid_on=paid_on, mode="online", reference=payment_id, received_by_id=None,
    )
    db.add(payment)
    await db.flush()
    checkout.payment_id = payment.id
    checkout.gateway_payment_id = payment_id
    checkout.closed = True
    await db.flush()

    changes = {"order_id": _order_id(checkout.id), "payment_id": payment_id}
    if request is None:
        from app.core.models import AuditLog

        db.add(AuditLog(
            user_id=None, school_id=payment.school_id, action="school_fee_payment_verified",
            model="FeePayment", object_id=str(payment.id), changes=changes,
        ))
        await db.commit()
    else:
        await log_action(db, request, "school_fee_payment_verified", user_id=None, model_name="FeePayment", object_id=payment.id, school_id=payment.school_id, changes=changes)
    return payment


async def _close_checkout(db: AsyncSession, checkout: FeeCheckout) -> None:
    if checkout.payment_id is None:
        checkout.closed = True
        await db.flush()


def _phonepe_url_key(checkout: FeeCheckout) -> str:
    return f"fee-phonepe-url:{checkout.id}"


async def _phonepe_status(db: AsyncSession, checkout: FeeCheckout, account: dict, request, result: dict, *, start: bool) -> dict:
    from app.core.security.sessions import get_redis

    now = datetime.now(timezone.utc)
    order_id = _order_id(checkout.id)
    try:
        order = await phonepe.order_status(order_id, account=account)
        if order is None:
            if checkout.expires_at <= now:
                await _close_checkout(db, checkout)
                return {**result, "status": "expired"}
            if not start:
                return {**result, "status": "pending"}
            seconds = int((checkout.expires_at - now).total_seconds())
            created = await phonepe.create_checkout(
                order_id, phonepe.paise(checkout.amount), f"{get_settings().site_url.rstrip('/')}/parent-dashboard?fee_checkout={checkout.id}",
                account=account, message="School fee", expire_after=max(300, min(seconds, 3600)),
            )
            await get_redis().set(_phonepe_url_key(checkout), created["redirectUrl"].encode(), ex=max(60, seconds))
            return {**result, "status": "ready", "provider": "phonepe", "redirect_url": created["redirectUrl"]}
    except phonepe.PhonePeError as error:
        raise PaymentError(str(error), status=error.status) from error
    if not isinstance(order, dict) or not _matches_amount(Decimal(int(order.get("amount") or 0)) / 100, checkout.amount):
        raise PaymentError("The order details do not match the invoice.")
    state = order.get("state")
    if state == "COMPLETED":
        paid = phonepe.completed_payment(order)
        if not paid or paid[1] != phonepe.paise(checkout.amount):
            raise PaymentError("The confirmed payment amount does not match the invoice.")
        completed = ""
        if paid[2]:
            try:
                completed = datetime.fromtimestamp(int(paid[2]) / 1000, tz=timezone.utc).isoformat()
            except (TypeError, ValueError, OverflowError):
                completed = ""
        receipt = await _settle_checkout(db, checkout, {"cf_payment_id": paid[0], "payment_completion_time": completed}, request)
        await get_redis().delete(_phonepe_url_key(checkout))
        return {**result, "status": "paid", "payment_id": str(receipt.id)}
    if state == "FAILED" or checkout.expires_at <= now - timedelta(minutes=10):
        await _close_checkout(db, checkout)
        return {**result, "status": "expired"}
    url = await get_redis().get(_phonepe_url_key(checkout)) if start else None
    if url:
        return {**result, "status": "ready", "provider": "phonepe", "redirect_url": url.decode() if isinstance(url, bytes) else str(url)}
    return {**result, "status": "pending"}


async def checkout_status(db: AsyncSession, checkout: FeeCheckout, account: dict, request, *, start: bool = False) -> dict:
    result = {"checkout_id": str(checkout.id)}
    if checkout.payment_id:
        return {**result, "status": "paid", "payment_id": str(checkout.payment_id)}
    if checkout.merchant_key != merchant_key(account):
        raise PaymentError("The order belongs to a different merchant account.")
    if checkout.closed and start:
        return {**result, "status": "expired"}
    if account.get("provider") == "phonepe":
        return await _phonepe_status(db, checkout, account, request, result, start=start)

    order = await _gateway_order(checkout, account)
    if order is None:
        if checkout.expires_at <= datetime.now(timezone.utc):
            await _close_checkout(db, checkout)
            return {**result, "status": "expired"}
        if not start:
            return {**result, "status": "pending"}
        order = await _create_gateway_order(checkout, account)

    if (
        not isinstance(order, dict) or order.get("order_id") != _order_id(checkout.id) or order.get("order_currency") != "INR"
        or not _matches_amount(order.get("order_amount"), checkout.amount)
    ):
        raise PaymentError("The order details do not match the invoice.")

    order_status = order.get("order_status")
    payments = await cashfree_request("GET", f"/orders/{_order_id(checkout.id)}/payments", account=account)
    if not isinstance(payments, list) or any(not isinstance(payment, dict) for payment in payments):
        raise PaymentError("The payment provider returned an invalid payment list.")
    successful = [payment for payment in payments if payment.get("payment_status") == "SUCCESS"]
    if order_status == "PAID" or successful:
        if order_status != "PAID" or len(successful) != 1:
            return {**result, "status": "pending"}
        payment = successful[0]
        if payment.get("payment_currency") != "INR" or not _matches_amount(payment.get("payment_amount"), checkout.amount):
            raise PaymentError("The confirmed payment amount or currency does not match the invoice.")
        receipt = await _settle_checkout(db, checkout, payment, request)
        return {**result, "status": "paid", "payment_id": str(receipt.id)}

    final_payment_statuses = {"FAILED", "USER_DROPPED", "VOID", "CANCELLED"}
    attempts_pending = any(payment.get("payment_status") not in final_payment_statuses for payment in payments)
    if not attempts_pending and order_status in ("EXPIRED", "TERMINATED"):
        await _close_checkout(db, checkout)
        return {**result, "status": "expired"}
    if start and not attempts_pending and order_status == "ACTIVE" and order.get("payment_session_id"):
        return {**result, "status": "ready", "payment_session_id": order["payment_session_id"], "mode": account["mode"]}
    return {**result, "status": "pending"}

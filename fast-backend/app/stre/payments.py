"""Port of backend/apps/stre/payments.py — STRE's single global payment account
(unlike campus fee checkout's per-school accounts): Cashfree first, then Razorpay,
then manual UPI + payment-link fallback. Reuses app/campus/payments.py's async
cashfree_request()/verify_cashfree_webhook() (same HMAC/httpx plumbing) by
building the {mode, app_id, secret_key} dict this module's global settings imply."""
import base64
import hashlib
import hmac
import re
import time

import httpx

from app.campus.payments import PaymentError, cashfree_request, verify_cashfree_webhook as _verify_cashfree_webhook
from app.config import get_settings
from app.core import phonepe

__all__ =["PaymentError", "phonepe_enabled", "gateway_enabled", "gateway_label", "GATEWAY_METHODS",
           "create_phonepe_order", "fetch_phonepe_payment", "fetch_gateway_payment", "cashfree_enabled", "razorpay_enabled", "provider", "cashfree_mode",
           "create_cashfree_order", "fetch_cashfree_payment", "verify_cashfree_webhook",
           "check_cashfree_credentials", "create_order", "verify_signature"]


def cashfree_enabled() -> bool:
    settings = get_settings()
    return bool(settings.cashfree_app_id and settings.cashfree_secret_key)


def razorpay_enabled() -> bool:
    settings = get_settings()
    return bool(settings.razorpay_key_id and settings.razorpay_key_secret)


def phonepe_enabled() -> bool:
    return phonepe.enabled()


# Online gateways jinka order hum khud bana kar gateway se status poochte hain.
GATEWAY_METHODS = ("phonepe", "cashfree")


def gateway_enabled(method: str | None = None) -> bool:
    if method == "phonepe":
        return phonepe_enabled()
    if method == "cashfree":
        return cashfree_enabled()
    return phonepe_enabled() or cashfree_enabled()


def gateway_label(method: str) -> str:
    return {"phonepe": "PhonePe", "cashfree": "Cashfree", "razorpay": "Razorpay"}.get(method, "the payment gateway")


def provider() -> str | None:
    if phonepe_enabled():
        return "phonepe"
    if cashfree_enabled():
        return "cashfree"
    if razorpay_enabled():
        return "razorpay"
    return None


def cashfree_mode() -> str:
    settings = get_settings()
    env = (settings.cashfree_env or "").lower()
    if env in ("production", "sandbox"):
        return env
    return "production" if "_prod_" in settings.cashfree_secret_key else "sandbox"


def _account() -> dict:
    settings = get_settings()
    return {"mode": cashfree_mode(), "app_id": settings.cashfree_app_id, "secret_key": settings.cashfree_secret_key}


# ---------------------------------------------------------------- PhonePe


async def create_phonepe_order(registration, exam, return_url: str) -> tuple[str, str]:
    """Naya PhonePe order (har attempt ka alag merchantOrderId). Returns (order_id, redirect_url).
    return_url me "{order_id}" ho to asli order id se badal diya jata hai."""
    order_id = f"STRE_{re.sub(r'[^A-Za-z0-9]', '', registration.registration_no)}_{int(time.time())}"[:60]
    try:
        data = await phonepe.create_checkout(
            order_id, phonepe.paise(registration.amount), return_url.replace("{order_id}", order_id),
            message=f"{exam.title} fee - {registration.registration_no}",
            udf={"udf1": registration.registration_no, "udf2": "stre"},
        )
    except phonepe.PhonePeError as exc:
        raise PaymentError(str(exc), status=exc.status) from exc
    return order_id, data["redirectUrl"]


async def fetch_phonepe_payment(order_id: str) -> tuple[str, str, float]:
    """Cashfree jaisa jawab: ('PAID' | 'ACTIVE' | 'FAILED', transaction_id, amount_rupees)."""
    try:
        order = await phonepe.order_status(order_id)
    except phonepe.PhonePeError as exc:
        raise PaymentError(str(exc), status=exc.status) from exc
    if order is None:
        return "ACTIVE", "", 0.0
    state = order.get("state", "")
    paid = phonepe.completed_payment(order)
    if paid:
        txn, amount_paise, _ = paid
        return "PAID", txn, amount_paise / 100
    return ("ACTIVE" if state == "PENDING" else state or "FAILED"), "", (order.get("amount") or 0) / 100


async def fetch_gateway_payment(method: str, order_id: str) -> tuple[str, str, float]:
    if method == "phonepe":
        return await fetch_phonepe_payment(order_id)
    return await fetch_cashfree_payment(order_id)


# ---------------------------------------------------------------- Cashfree


async def create_cashfree_order(registration, exam, return_url: str | None = None) -> tuple[str, str]:
    """Naya Cashfree order (har payment attempt ka alag order_id). Returns (order_id, payment_session_id)."""
    order_id = f"{re.sub(r'[^A-Za-z0-9]', '', registration.registration_no)}_{int(time.time())}"[:45]
    payload = {
        "order_id": order_id,
        "order_amount": float(registration.amount),
        "order_currency": "INR",
        "customer_details": {
            "customer_id": f"stre_{re.sub(r'[^A-Za-z0-9]', '', registration.registration_no)}",
            "customer_name": registration.full_name[:100],
            "customer_email": registration.email,
            "customer_phone": registration.mobile,
        },
        "order_note": f"{exam.title} - {registration.registration_no}"[:200],
        "order_tags": {"registration_no": registration.registration_no},
    }
    meta = {}
    if return_url and return_url.startswith("https://"):
        meta["return_url"] = return_url  # Cashfree production me sirf HTTPS return URL
    notify = get_settings().cashfree_notify_url
    if notify.startswith("https://"):
        meta["notify_url"] = notify
    if meta:
        payload["order_meta"] = meta
    data = await cashfree_request("POST", "/orders", payload, account=_account())
    if not data.get("payment_session_id"):
        raise PaymentError("The payment gateway did not return a payment session.")
    return data.get("order_id", order_id), data["payment_session_id"]


async def fetch_cashfree_payment(order_id: str) -> tuple[str, str, float]:
    """Order ka haal: ('PAID', cf_payment_id, amount) / ('ACTIVE', '', amount) waghera."""
    order = await cashfree_request("GET", f"/orders/{order_id}", account=_account())
    status = order.get("order_status", "")
    payment_id = ""
    if status == "PAID":
        payments = await cashfree_request("GET", f"/orders/{order_id}/payments", account=_account())
        for payment in payments if isinstance(payments, list) else []:
            if payment.get("payment_status") == "SUCCESS":
                payment_id = str(payment.get("cf_payment_id", ""))
                break
    return status, payment_id, float(order.get("order_amount") or 0)


def verify_cashfree_webhook(raw_body: bytes, timestamp: str, signature: str) -> bool:
    return _verify_cashfree_webhook(raw_body, timestamp, signature, secret_key=get_settings().cashfree_secret_key)


async def check_cashfree_credentials() -> tuple[bool, str]:
    """Read-only check: koi order nahi banta. Galat keys par 401 aata hai, sahi keys par 'order not found'."""
    try:
        await cashfree_request("GET", "/orders/credential_check_does_not_exist", account=_account())
    except PaymentError as exc:
        text = str(exc).lower()
        if "not found" in text or ("order" in text and "exist" in text):
            return True, "Keys are valid."
        return False, str(exc)
    return True, "Keys are valid."


# ---------------------------------------------------------------- Razorpay (optional)


async def create_order(registration) -> str:
    """Razorpay order banao; amount paise me."""
    settings = get_settings()
    payload = {
        "amount": int(registration.amount * 100), "currency": "INR", "receipt": registration.registration_no,
        "notes": {"registration_no": registration.registration_no, "email": registration.email},
    }
    auth = base64.b64encode(f"{settings.razorpay_key_id}:{settings.razorpay_key_secret}".encode()).decode()
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(
                "https://api.razorpay.com/v1/orders", json=payload,
                headers={"Content-Type": "application/json", "Authorization": f"Basic {auth}"},
            )
            response.raise_for_status()
            data = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise PaymentError("Could not start the online payment. Please try again in a moment.") from exc
    return data["id"]


def verify_signature(order_id: str, payment_id: str, signature: str) -> bool:
    secret = get_settings().razorpay_key_secret
    expected = hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature or "")

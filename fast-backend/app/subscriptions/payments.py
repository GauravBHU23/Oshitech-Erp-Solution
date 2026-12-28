"""Port of backend/apps/subscriptions/payments.py — subscription billing uses
the same global Cashfree account as STRE (app.stre.payments._account()), just
against the /subscriptions endpoint instead of /orders."""
import re
import time
from decimal import Decimal

from app.campus.payments import PaymentError, cashfree_request
from app.config import get_settings
from app.core import phonepe
from app.stre.payments import _account, cashfree_mode, verify_cashfree_webhook as _verify_cashfree_webhook

__all__ = ["PaymentError", "checkout_provider", "is_phonepe", "create_phonepe_subscription", "fetch_phonepe_subscription",
           "fetch_for_checkout", "PHONEPE_PREFIX", "subscription_enabled", "create_cashfree_subscription", "fetch_subscription", "webhook_is_valid", "cashfree_mode"]

SUBSCRIPTION_API_VERSION = "2025-01-01"


def subscription_enabled() -> bool:
    settings = get_settings()
    return bool(settings.cashfree_app_id and settings.cashfree_secret_key)


async def create_cashfree_subscription(checkout, plan: dict, customer: dict, *, return_url: str) -> tuple[str, str, dict]:
    reference = f"OSH_{re.sub(r'[^A-Za-z0-9]', '', str(checkout.id))}_{int(time.time())}"[:45]
    settings = get_settings()
    notify_url = settings.cashfree_subscription_notify_url
    payload = {
        "subscription_id": reference,
        "customer_details": {
            "customer_name": customer["name"][:100],
            "customer_email": customer["email"],
            "customer_phone": customer["phone"],
        },
        "plan_details": {
            "plan_name": f"oshitech_{checkout.plan}",
            "plan_type": "PERIODIC",
            "plan_currency": "INR",
            "plan_amount": float(checkout.amount),
            "plan_max_amount": float(checkout.amount),
            "plan_max_cycles": 0,
            "plan_interval": plan["interval"],
            "plan_interval_type": plan["interval_type"],
            "plan_note": f"Oshitech ERP {plan['name']} plan ({plan['term_label']})"[:200],
        },
        "subscription_note": "Oshitech ERP school software subscription",
        "subscription_tags": {"school_id": str(checkout.school_id), "plan": checkout.plan},
    }
    if return_url.startswith("https://"):
        payload["return_url"] = return_url
    if notify_url.startswith("https://"):
        payload["notification_url"] = notify_url
    data = await cashfree_request("POST", "/subscriptions", payload, account=_account(), idempotency_key=checkout.id)
    subscription_id = data.get("subscription_id") or reference
    session_id = data.get("subscription_session_id") or data.get("subs_session_id") or ""
    if not session_id:
        raise PaymentError("The payment gateway did not return a subscription session.")
    return subscription_id, session_id, data


async def fetch_subscription(subscription_id: str) -> dict:
    return await cashfree_request("GET", f"/subscriptions/{subscription_id}", account=_account())


def webhook_is_valid(raw_body: bytes, timestamp: str, signature: str) -> bool:
    return _verify_cashfree_webhook(raw_body, timestamp, signature)


# ---------------------------------------------------------------- PhonePe Autopay (port of Django payments.py)
# merchantSubscriptionId "OSHPP_" se shuru = PhonePe; existing cashfree_subscription_id column hi id rakhta hai.

PHONEPE_PREFIX = "OSHPP_"
PHONEPE_FREQUENCY = {(1, "MONTH"): "MONTHLY", (3, "MONTH"): "QUARTERLY", (6, "MONTH"): "HALFYEARLY", (1, "YEAR"): "YEARLY"}
PHONEPE_STATE = {
    "ACTIVE": "ACTIVE", "FAILED": "FAILED", "EXPIRED": "EXPIRED", "PAUSED": "PAUSED",
    "CANCELLED": "CANCELLED", "CANCEL_IN_PROGRESS": "CANCELLED", "REVOKED": "REVOKED", "REVOKE_IN_PROGRESS": "REVOKED",
}


def checkout_provider() -> str | None:
    """PhonePe sirf jab keys + PhonePe ne Autopay chalu kiya ho (PHONEPE_AUTOPAY_ENABLED); warna Cashfree."""
    if phonepe.enabled() and get_settings().phonepe_autopay_enabled:
        return "phonepe"
    if subscription_enabled():
        return "cashfree"
    return None


def is_phonepe(subscription_id) -> bool:
    return str(subscription_id or "").startswith(PHONEPE_PREFIX)


async def create_phonepe_subscription(checkout, plan: dict, *, return_url: str) -> tuple[str, str, dict]:
    frequency = PHONEPE_FREQUENCY.get((plan["interval"], plan["interval_type"]))
    if not frequency:
        raise PaymentError("This plan's billing cycle is not supported by PhonePe Autopay.")
    stamp = f"{checkout.id.hex[:24]}_{int(time.time())}"
    subscription_id, order_id = f"{PHONEPE_PREFIX}{stamp}", f"OSHPPS_{stamp}"
    amount = phonepe.paise(checkout.amount)
    try:
        data = await phonepe.setup_subscription(order_id, subscription_id, amount, amount, frequency,
                                                return_url.replace("{subscription_id}", subscription_id))
    except phonepe.PhonePeError as exc:
        raise PaymentError(str(exc), status=exc.status) from exc
    return subscription_id, data["redirectUrl"], {"provider": "phonepe", "setup_order_id": order_id, "frequency": frequency, "response": data}


async def fetch_phonepe_subscription(subscription_id: str, setup_order_id: str) -> dict:
    try:
        status = await phonepe.subscription_status(subscription_id)
        order = await phonepe.order_status(setup_order_id) if setup_order_id else None
    except phonepe.PhonePeError as exc:
        raise PaymentError(str(exc), status=exc.status) from exc
    state = PHONEPE_STATE.get(str(status.get("state") or "").upper(), "PENDING")
    paid = phonepe.completed_payment(order)
    if state == "ACTIVE" and not paid:
        state = "PENDING"
    if state == "PENDING" and isinstance(order, dict) and order.get("state") == "FAILED":
        state = "FAILED"
    data = {"provider": "phonepe", "subscription_status": state, "setup_order_id": setup_order_id, "phonepe": status}
    if status.get("maxAmount") is not None:
        data["plan_details"] = {"plan_amount": str(Decimal(int(status["maxAmount"])) / 100)}
    if paid:
        data["payment_id"] = paid[0]
    return data


async def fetch_for_checkout(checkout) -> dict:
    subscription_id = checkout.cashfree_subscription_id
    if is_phonepe(subscription_id):
        return await fetch_phonepe_subscription(subscription_id, (checkout.provider_payload or {}).get("setup_order_id", ""))
    return await fetch_subscription(subscription_id)

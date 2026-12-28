import re
import time
from decimal import Decimal

from django.conf import settings

from apps.core import phonepe
from apps.stre.payments import PaymentError, cashfree_mode, cashfree_request, verify_cashfree_webhook


SUBSCRIPTION_API_VERSION = "2025-01-01"


def subscription_enabled():
    return bool(getattr(settings, "CASHFREE_APP_ID", "") and getattr(settings, "CASHFREE_SECRET_KEY", ""))


def create_cashfree_subscription(checkout, plan, customer, *, return_url):
    reference = f"OSH_{re.sub(r'[^A-Za-z0-9]', '', str(checkout.pk))}_{int(time.time())}"[:45]
    notify_url = getattr(settings, "CASHFREE_SUBSCRIPTION_NOTIFY_URL", "")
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
    data = cashfree_request("POST", "/subscriptions", payload, idempotency_key=checkout.pk, api_version=SUBSCRIPTION_API_VERSION)
    subscription_id = data.get("subscription_id") or reference
    session_id = data.get("subscription_session_id") or data.get("subs_session_id") or ""
    if not session_id:
        raise PaymentError("The payment gateway did not return a subscription session.")
    return subscription_id, session_id, data


def fetch_subscription(subscription_id):
    return cashfree_request("GET", f"/subscriptions/{subscription_id}", api_version=SUBSCRIPTION_API_VERSION)


def webhook_is_valid(raw_body, timestamp, signature):
    return verify_cashfree_webhook(raw_body, timestamp, signature)


# ---------------------------------------------------------------- PhonePe Autopay
# Naye checkouts PhonePe par (keys set hon to). merchantSubscriptionId "OSHPP_" se shuru hota hai,
# isi se pata chalta hai ki subscription PhonePe ka hai (purane Cashfree wale waise hi chalte rahenge).
# Existing cashfree_subscription_id column hi id rakhta hai, taaki naya migration na lage.

PHONEPE_PREFIX = "OSHPP_"
PHONEPE_FREQUENCY = {(1, "MONTH"): "MONTHLY", (3, "MONTH"): "QUARTERLY", (6, "MONTH"): "HALFYEARLY", (1, "YEAR"): "YEARLY"}
# PhonePe subscription state -> Cashfree jaisa status jise _activate_from_provider samajhta hai.
PHONEPE_STATE = {
    "ACTIVE": "ACTIVE", "FAILED": "FAILED", "EXPIRED": "EXPIRED", "PAUSED": "PAUSED",
    "CANCELLED": "CANCELLED", "CANCEL_IN_PROGRESS": "CANCELLED", "REVOKED": "REVOKED", "REVOKE_IN_PROGRESS": "REVOKED",
}


def phonepe_subscription_enabled():
    """PhonePe keys + PhonePe ne Autopay chalu kiya ho (PHONEPE_AUTOPAY_ENABLED)."""
    return phonepe.enabled() and bool(getattr(settings, "PHONEPE_AUTOPAY_ENABLED", False))


def checkout_provider():
    """Naya checkout kis gateway par: PhonePe pehle, Cashfree backup."""
    if phonepe_subscription_enabled():
        return "phonepe"
    if subscription_enabled():
        return "cashfree"
    return None


def is_phonepe(subscription_id):
    return str(subscription_id or "").startswith(PHONEPE_PREFIX)


def create_phonepe_subscription(checkout, plan, *, return_url):
    """Autopay mandate + pehla payment (authWorkflowType TRANSACTION). Returns (subscription_id, redirect_url, payload).
    return_url me "{subscription_id}" ho to asli id se badal diya jata hai."""
    frequency = PHONEPE_FREQUENCY.get((plan["interval"], plan["interval_type"]))
    if not frequency:
        raise PaymentError("This plan's billing cycle is not supported by PhonePe Autopay.")
    stamp = f"{checkout.pk.hex[:24]}_{int(time.time())}"
    subscription_id, order_id = f"{PHONEPE_PREFIX}{stamp}", f"OSHPPS_{stamp}"
    amount = phonepe.paise(checkout.amount)
    try:
        data = phonepe.setup_subscription(order_id, subscription_id, amount, amount, frequency,
                                          return_url.replace("{subscription_id}", subscription_id))
    except phonepe.PhonePeError as exc:
        raise PaymentError(str(exc), status=exc.status) from exc
    return subscription_id, data["redirectUrl"], {"provider": "phonepe", "setup_order_id": order_id, "frequency": frequency, "response": data}


def fetch_phonepe_subscription(subscription_id, setup_order_id):
    """PhonePe subscription + pehle payment ka haal, Cashfree jaise shape me."""
    try:
        status = phonepe.subscription_status(subscription_id)
        order = phonepe.order_status(setup_order_id) if setup_order_id else None
    except phonepe.PhonePeError as exc:
        raise PaymentError(str(exc), status=exc.status) from exc
    state = PHONEPE_STATE.get(str(status.get("state") or "").upper(), "PENDING")
    paid = phonepe.completed_payment(order)
    if state == "ACTIVE" and not paid:
        state = "PENDING"  # mandate bana par pehla payment abhi confirm nahi
    if state == "PENDING" and isinstance(order, dict) and order.get("state") == "FAILED":
        state = "FAILED"
    data = {"provider": "phonepe", "subscription_status": state, "setup_order_id": setup_order_id, "phonepe": status}
    if status.get("maxAmount") is not None:
        data["plan_details"] = {"plan_amount": str(Decimal(int(status["maxAmount"])) / 100)}
    if paid:
        data["payment_id"] = paid[0]
    return data


def fetch_for_checkout(checkout):
    subscription_id = checkout.cashfree_subscription_id
    if is_phonepe(subscription_id):
        return fetch_phonepe_subscription(subscription_id, (checkout.provider_payload or {}).get("setup_order_id", ""))
    return fetch_subscription(subscription_id)

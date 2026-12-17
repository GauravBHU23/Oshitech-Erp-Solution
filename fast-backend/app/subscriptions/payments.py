"""Port of backend/apps/subscriptions/payments.py — subscription billing uses
the same global Cashfree account as STRE (app.stre.payments._account()), just
against the /subscriptions endpoint instead of /orders."""
import re
import time

from app.campus.payments import PaymentError, cashfree_request
from app.config import get_settings
from app.stre.payments import _account, cashfree_mode, verify_cashfree_webhook as _verify_cashfree_webhook

__all__ = ["PaymentError", "subscription_enabled", "create_cashfree_subscription", "fetch_subscription", "webhook_is_valid", "cashfree_mode"]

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

import re
import time

from django.conf import settings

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

"""Port of backend/apps/stre/payments.py's cashfree_request/PaymentError and
verify_cashfree_webhook — the parts apps/campus/fee_checkout.py needs. Async
(httpx) instead of Django's sync urllib, since this runs inside FastAPI's
event loop."""
import base64
import hashlib
import hmac

import httpx

from app.config import get_settings

CASHFREE_API_VERSION = "2023-08-01"


class PaymentError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def _cashfree_base(mode: str) -> str:
    return "https://api.cashfree.com/pg" if mode == "production" else "https://sandbox.cashfree.com/pg"


async def cashfree_request(
    method: str, path: str, payload: dict | None = None, *, account: dict, idempotency_key=None,
) -> dict:
    """account: {"mode": "sandbox"|"production", "app_id": ..., "secret_key": ...}
    — always required here (unlike Django's helper, which has a global fallback
    for STRE; school-fee checkouts always pass a per-school account)."""
    base = _cashfree_base(account["mode"])
    headers = {
        "x-client-id": account["app_id"],
        "x-client-secret": account["secret_key"],
        "x-api-version": "2025-01-01",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if idempotency_key is not None:
        headers["x-idempotency-key"] = str(idempotency_key)
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            response = await client.request(method, base + path, json=payload, headers=headers)
    except (httpx.HTTPError, TimeoutError) as exc:
        raise PaymentError("Could not reach the payment gateway. Please try again in a moment.") from exc

    if response.status_code >= 400:
        try:
            body = response.json()
        except ValueError:
            body = {}
        message = body.get("message") if isinstance(body, dict) else None
        raise PaymentError(message or f"Payment gateway error ({response.status_code}).", status=response.status_code)
    try:
        return response.json()
    except ValueError:
        return {}


def verify_cashfree_webhook(raw_body: bytes, timestamp: str, signature: str, *, secret_key: str) -> bool:
    expected = base64.b64encode(
        hmac.new(secret_key.encode(), (timestamp or "").encode() + raw_body, hashlib.sha256).digest()
    ).decode()
    return hmac.compare_digest(expected, signature or "")

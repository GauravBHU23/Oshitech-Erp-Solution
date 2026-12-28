"""PhonePe Business payment gateway (Standard Checkout v2 + Autopay v2) — async port of
backend/apps/core/phonepe.py. Amounts are in paise. A merchant "account" is a dict:
client_id, client_secret, client_version, mode (production/sandbox), webhook_username, webhook_password.
"""
import hashlib
import hmac
import sys
import time
import urllib.parse
from decimal import ROUND_HALF_UP, Decimal

import httpx

from app.config import get_settings

HOSTS = {
    "production": {"token": "https://api.phonepe.com/apis/identity-manager/v1/oauth/token", "api": "https://api.phonepe.com/apis/pg"},
    "sandbox": {"token": "https://api-preprod.phonepe.com/apis/pg-sandbox/v1/oauth/token", "api": "https://api-preprod.phonepe.com/apis/pg-sandbox"},
}

_tokens: dict[str, tuple[str, float]] = {}


class PhonePeError(Exception):
    def __init__(self, message: str, status: int | None = None, code: str = ""):
        super().__init__(message)
        self.status = status
        self.code = code


def _block_network_in_tests() -> None:
    if "pytest" in sys.modules:
        raise PhonePeError("Real payment gateway calls are disabled while running tests.")


def default_account() -> dict | None:
    s = get_settings()
    if not (s.phonepe_client_id and s.phonepe_client_secret):
        return None
    mode = (s.phonepe_env or "production").strip().lower()
    return {
        "client_id": s.phonepe_client_id, "client_secret": s.phonepe_client_secret,
        "client_version": str(s.phonepe_client_version or "1"),
        "mode": mode if mode in HOSTS else "production",
        "webhook_username": s.phonepe_webhook_username, "webhook_password": s.phonepe_webhook_password,
    }


def enabled() -> bool:
    return default_account() is not None


def valid_account(account) -> bool:
    return isinstance(account, dict) and account.get("mode") in HOSTS and bool(account.get("client_id")) and bool(account.get("client_secret"))


def _key(account: dict) -> str:
    return f"{account['mode']}:{account['client_id']}"


def _error(response: httpx.Response) -> tuple[str, str]:
    try:
        body = response.json()
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    return body.get("message") or "", str(body.get("code") or "")


async def _token(account: dict) -> str:
    cached = _tokens.get(_key(account))
    if cached and cached[1] > time.time():
        return cached[0]
    _block_network_in_tests()
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(HOSTS[account["mode"]]["token"], data={
                "client_id": account["client_id"], "client_version": str(account.get("client_version") or "1"),
                "client_secret": account["client_secret"], "grant_type": "client_credentials",
            }, headers={"Accept": "application/json"})
    except httpx.HTTPError as exc:
        raise PhonePeError("Could not reach PhonePe. Please try again in a moment.") from exc
    if response.status_code >= 400:
        message, code = _error(response)
        raise PhonePeError("PhonePe rejected the merchant keys." if response.status_code in (400, 401, 403) else (message or f"PhonePe error ({response.status_code})."), status=response.status_code, code=code)
    body = response.json()
    token = body.get("access_token")
    if not token:
        raise PhonePeError("PhonePe did not return an access token.")
    try:
        expires_at = int(body.get("expires_at"))
        if expires_at > 10**12:
            expires_at //= 1000
        ttl = expires_at - time.time() - 120
    except (TypeError, ValueError):
        ttl = 600
    _tokens[_key(account)] = (token, time.time() + max(60, min(ttl, 3600)))
    return token


async def request(method: str, path: str, payload: dict | None = None, *, account: dict | None = None, timeout: float = 20):
    account = account or default_account()
    if not valid_account(account):
        raise PhonePeError("PhonePe is not configured.")
    token = await _token(account)
    _block_network_in_tests()
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(method, HOSTS[account["mode"]]["api"] + path, json=payload, headers={
                "Content-Type": "application/json", "Accept": "application/json", "Authorization": f"O-Bearer {token}",
            })
    except httpx.HTTPError as exc:
        raise PhonePeError("Could not reach PhonePe. Please try again in a moment.") from exc
    if response.status_code >= 400:
        message, code = _error(response)
        if response.status_code == 401:
            _tokens.pop(_key(account), None)
        raise PhonePeError(message or f"PhonePe error ({response.status_code}).", status=response.status_code, code=code)
    return response.json() if response.content else {}


def paise(amount) -> int:
    return int((Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


async def create_checkout(merchant_order_id: str, amount_paise: int, redirect_url: str, *, account=None, message: str = "", udf: dict | None = None, expire_after: int = 1800) -> dict:
    payload = {
        "merchantOrderId": merchant_order_id, "amount": int(amount_paise),
        "expireAfter": max(300, min(int(expire_after), 3600)),
        "paymentFlow": {"type": "PG_CHECKOUT", "merchantUrls": {"redirectUrl": redirect_url}},
    }
    if message:
        payload["paymentFlow"]["message"] = message[:100]
    if udf:
        payload["metaInfo"] = {k: str(v)[:256] for k, v in udf.items()}
    data = await request("POST", "/checkout/v2/pay", payload, account=account)
    if not data.get("redirectUrl"):
        raise PhonePeError("PhonePe did not return a payment page.")
    return data


async def order_status(merchant_order_id: str, *, account=None) -> dict | None:
    try:
        return await request("GET", f"/checkout/v2/order/{urllib.parse.quote(merchant_order_id, safe='')}/status?details=false", account=account)
    except PhonePeError as exc:
        if exc.code == "INVALID_MERCHANT_ORDER_ID" or exc.status == 404:
            return None
        raise


def completed_payment(order) -> tuple[str, int, int | None] | None:
    if not isinstance(order, dict) or order.get("state") != "COMPLETED":
        return None
    for attempt in order.get("paymentDetails") or []:
        if isinstance(attempt, dict) and attempt.get("state") == "COMPLETED":
            return str(attempt.get("transactionId") or ""), int(attempt.get("amount") or 0), attempt.get("timestamp")
    return str(order.get("orderId") or ""), int(order.get("amount") or 0), None


async def refund_status(merchant_refund_id: str, *, account=None) -> dict:
    return await request("GET", f"/payments/v2/refund/{urllib.parse.quote(merchant_refund_id, safe='')}/status", account=account)


def verify_webhook(authorization: str, *, account=None) -> bool:
    account = account or default_account()
    if not account or not account.get("webhook_username") or not account.get("webhook_password"):
        return False
    expected = hashlib.sha256(f"{account['webhook_username']}:{account['webhook_password']}".encode()).hexdigest()
    got = (authorization or "").strip()
    if got.lower().startswith("sha256 "):
        got = got[7:].strip()
    return hmac.compare_digest(expected, got.lower())


async def check_credentials(account=None) -> tuple[bool, str]:
    account = account or default_account()
    if not valid_account(account):
        return False, "PhonePe keys are not set."
    try:
        await _token(account)
    except PhonePeError as exc:
        return False, str(exc)
    return True, "Keys are valid."


# ---------------------------------------------------------------- Autopay (subscriptions)


async def setup_subscription(merchant_order_id, merchant_subscription_id, amount_paise, max_amount_paise, frequency, redirect_url, *, account=None, expire_at_ms=None) -> dict:
    details = {
        "subscriptionType": "RECURRING", "merchantSubscriptionId": merchant_subscription_id,
        "authWorkflowType": "TRANSACTION", "amountType": "FIXED",
        "maxAmount": int(max_amount_paise), "frequency": frequency,
    }
    if expire_at_ms:
        details["expireAt"] = int(expire_at_ms)
    data = await request("POST", "/checkout/v2/pay", {
        "merchantOrderId": merchant_order_id, "amount": int(amount_paise), "expireAfter": 1800,
        "paymentFlow": {"type": "SUBSCRIPTION_CHECKOUT_SETUP", "merchantUrls": {"redirectUrl": redirect_url}, "subscriptionDetails": details},
    }, account=account)
    if not data.get("redirectUrl"):
        raise PhonePeError("PhonePe did not return a mandate setup page.")
    return data


async def subscription_status(merchant_subscription_id: str, *, account=None) -> dict:
    return await request("GET", f"/checkout/v2/subscriptions/{urllib.parse.quote(merchant_subscription_id, safe='')}/status", account=account)


async def notify_redemption(merchant_order_id: str, merchant_subscription_id: str, amount_paise: int, *, account=None) -> dict:
    return await request("POST", "/checkout/v2/subscriptions/notify", {
        "merchantOrderId": merchant_order_id, "amount": int(amount_paise),
        "paymentFlow": {"type": "SUBSCRIPTION_CHECKOUT_REDEMPTION", "merchantSubscriptionId": merchant_subscription_id,
                        "redemptionRetryStrategy": "STANDARD", "autoDebit": True},
    }, account=account)


async def cancel_subscription(merchant_subscription_id: str, *, account=None) -> dict:
    return await request("POST", f"/checkout/v2/subscriptions/{urllib.parse.quote(merchant_subscription_id, safe='')}/cancel", account=account)

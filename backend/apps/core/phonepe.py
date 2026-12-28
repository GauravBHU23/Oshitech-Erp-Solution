"""PhonePe Business payment gateway (Standard Checkout v2 + Autopay v2), raw HTTP.

Docs: developer.phonepe.com/payment-gateway (OAuth token -> "O-Bearer" header).
One client for STRE exam fee, school fee and ERP subscriptions. Amounts are in paise.
A merchant "account" is a dict: client_id, client_secret, client_version, mode (production/sandbox),
webhook_username, webhook_password. ``default_account()`` is Oshitech's own merchant from settings.
"""
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.cache import cache

HOSTS = {
    "production": {"token": "https://api.phonepe.com/apis/identity-manager/v1/oauth/token", "api": "https://api.phonepe.com/apis/pg"},
    "sandbox": {"token": "https://api-preprod.phonepe.com/apis/pg-sandbox/v1/oauth/token", "api": "https://api-preprod.phonepe.com/apis/pg-sandbox"},
}
FINAL_ORDER_STATES = {"COMPLETED", "FAILED"}


class PhonePeError(Exception):
    def __init__(self, message, status=None, code=""):
        super().__init__(message)
        self.status = status
        self.code = code


def _block_network_in_tests():
    import sys

    if "test" in sys.argv[1:2] or "pytest" in sys.modules:
        raise PhonePeError("Real payment gateway calls are disabled while running tests.")


def default_account():
    """Oshitech ka apna PhonePe merchant (STRE fee + subscriptions). None agar keys set nahi."""
    client_id = getattr(settings, "PHONEPE_CLIENT_ID", "")
    secret = getattr(settings, "PHONEPE_CLIENT_SECRET", "")
    if not (client_id and secret):
        return None
    mode = getattr(settings, "PHONEPE_ENV", "production") or "production"
    return {
        "client_id": client_id, "client_secret": secret,
        "client_version": str(getattr(settings, "PHONEPE_CLIENT_VERSION", "1") or "1"),
        "mode": mode if mode in HOSTS else "production",
        "webhook_username": getattr(settings, "PHONEPE_WEBHOOK_USERNAME", ""),
        "webhook_password": getattr(settings, "PHONEPE_WEBHOOK_PASSWORD", ""),
    }


def enabled():
    return default_account() is not None


def valid_account(account):
    return (
        isinstance(account, dict) and account.get("mode") in HOSTS
        and bool(account.get("client_id")) and bool(account.get("client_secret"))
    )


def _read_error(exc):
    try:
        body = json.loads(exc.read() or b"{}")
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    return body.get("message") or "", str(body.get("code") or "")


def _token(account):
    key = "phonepe-token:" + hashlib.sha256(f"{account['mode']}:{account['client_id']}".encode()).hexdigest()[:32]
    cached = cache.get(key)
    if cached:
        return cached
    _block_network_in_tests()
    data = urllib.parse.urlencode({
        "client_id": account["client_id"], "client_version": str(account.get("client_version") or "1"),
        "client_secret": account["client_secret"], "grant_type": "client_credentials",
    }).encode()
    request = urllib.request.Request(HOSTS[account["mode"]]["token"], data=data, method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            body = json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        message, code = _read_error(exc)
        raise PhonePeError("PhonePe rejected the merchant keys." if exc.code in (400, 401, 403) else (message or f"PhonePe error ({exc.code})."), status=exc.code, code=code) from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise PhonePeError("Could not reach PhonePe. Please try again in a moment.") from exc
    token = body.get("access_token")
    if not token:
        raise PhonePeError("PhonePe did not return an access token.")
    expires_at = body.get("expires_at")
    try:
        expires_at = int(expires_at)
        if expires_at > 10**12:  # milliseconds
            expires_at //= 1000
        ttl = expires_at - int(time.time()) - 120
    except (TypeError, ValueError):
        ttl = 600
    cache.set(key, token, max(60, min(ttl, 3600)))
    return token


def request(method, path, payload=None, *, account=None, timeout=20):
    account = account or default_account()
    if not valid_account(account):
        raise PhonePeError("PhonePe is not configured.")
    token = _token(account)
    _block_network_in_tests()
    req = urllib.request.Request(
        HOSTS[account["mode"]]["api"] + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        method=method,
        headers={"Content-Type": "application/json", "Accept": "application/json", "Authorization": f"O-Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        message, code = _read_error(exc)
        if exc.code == 401:
            cache.delete("phonepe-token:" + hashlib.sha256(f"{account['mode']}:{account['client_id']}".encode()).hexdigest()[:32])
        raise PhonePeError(message or f"PhonePe error ({exc.code}).", status=exc.code, code=code) from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise PhonePeError("Could not reach PhonePe. Please try again in a moment.") from exc


def paise(amount):
    from decimal import ROUND_HALF_UP, Decimal

    return int((Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def create_checkout(merchant_order_id, amount_paise, redirect_url, *, account=None, message="", udf=None, expire_after=1800):
    """Standard Checkout order. Returns PhonePe response: orderId, state, expireAt, redirectUrl."""
    payload = {
        "merchantOrderId": merchant_order_id,
        "amount": int(amount_paise),
        "expireAfter": max(300, min(int(expire_after), 3600)),
        "paymentFlow": {"type": "PG_CHECKOUT", "merchantUrls": {"redirectUrl": redirect_url}},
    }
    if message:
        payload["paymentFlow"]["message"] = message[:100]
    if udf:
        payload["metaInfo"] = {k: str(v)[:256] for k, v in udf.items()}
    data = request("POST", "/checkout/v2/pay", payload, account=account)
    if not data.get("redirectUrl"):
        raise PhonePeError("PhonePe did not return a payment page.")
    return data


def order_status(merchant_order_id, *, account=None):
    """Returns the order dict, or None when PhonePe has no such order."""
    try:
        return request("GET", f"/checkout/v2/order/{urllib.parse.quote(merchant_order_id, safe='')}/status?details=false", account=account)
    except PhonePeError as exc:
        if exc.code == "INVALID_MERCHANT_ORDER_ID" or exc.status == 404:
            return None
        raise


def completed_payment(order):
    """(transaction_id, amount_paise, timestamp_ms) of the completed attempt, else None."""
    if not isinstance(order, dict) or order.get("state") != "COMPLETED":
        return None
    for attempt in order.get("paymentDetails") or []:
        if isinstance(attempt, dict) and attempt.get("state") == "COMPLETED":
            return str(attempt.get("transactionId") or ""), int(attempt.get("amount") or 0), attempt.get("timestamp")
    return str(order.get("orderId") or ""), int(order.get("amount") or 0), None


def refund_status(merchant_refund_id, *, account=None):
    return request("GET", f"/payments/v2/refund/{urllib.parse.quote(merchant_refund_id, safe='')}/status", account=account)


def verify_webhook(authorization, *, account=None):
    """PhonePe webhook: Authorization header = SHA256(username:password) (hex)."""
    account = account or default_account()
    if not account or not account.get("webhook_username") or not account.get("webhook_password"):
        return False
    expected = hashlib.sha256(f"{account['webhook_username']}:{account['webhook_password']}".encode()).hexdigest()
    got = (authorization or "").strip()
    if got.lower().startswith("sha256 "):
        got = got[7:].strip()
    return hmac.compare_digest(expected, got.lower())


def check_credentials(account=None):
    """Sirf token lekar keys jaancho (koi order nahi banta)."""
    account = account or default_account()
    if not valid_account(account):
        return False, "PhonePe keys are not set."
    try:
        _token(account)
    except PhonePeError as exc:
        return False, str(exc)
    return True, "Keys are valid."


# ---------------------------------------------------------------- Autopay (subscriptions)


def setup_subscription(merchant_order_id, merchant_subscription_id, amount_paise, max_amount_paise, frequency, redirect_url, *, account=None, expire_at_ms=None):
    details = {
        "subscriptionType": "RECURRING", "merchantSubscriptionId": merchant_subscription_id,
        "authWorkflowType": "TRANSACTION", "amountType": "FIXED",
        "maxAmount": int(max_amount_paise), "frequency": frequency,
    }
    if expire_at_ms:
        details["expireAt"] = int(expire_at_ms)
    payload = {
        "merchantOrderId": merchant_order_id, "amount": int(amount_paise), "expireAfter": 1800,
        "paymentFlow": {"type": "SUBSCRIPTION_CHECKOUT_SETUP", "merchantUrls": {"redirectUrl": redirect_url}, "subscriptionDetails": details},
    }
    data = request("POST", "/checkout/v2/pay", payload, account=account)
    if not data.get("redirectUrl"):
        raise PhonePeError("PhonePe did not return a mandate setup page.")
    return data


def subscription_status(merchant_subscription_id, *, account=None):
    return request("GET", f"/checkout/v2/subscriptions/{urllib.parse.quote(merchant_subscription_id, safe='')}/status", account=account)


def notify_redemption(merchant_order_id, merchant_subscription_id, amount_paise, *, account=None):
    return request("POST", "/checkout/v2/subscriptions/notify", {
        "merchantOrderId": merchant_order_id, "amount": int(amount_paise),
        "paymentFlow": {"type": "SUBSCRIPTION_CHECKOUT_REDEMPTION", "merchantSubscriptionId": merchant_subscription_id,
                        "redemptionRetryStrategy": "STANDARD", "autoDebit": True},
    }, account=account)


def cancel_subscription(merchant_subscription_id, *, account=None):
    return request("POST", f"/checkout/v2/subscriptions/{urllib.parse.quote(merchant_subscription_id, safe='')}/cancel", account=account)

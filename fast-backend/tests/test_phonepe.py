import asyncio
import hashlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import phonepe
from app.stre import payments, public_router


def _settings(**kw):
    base = dict(phonepe_client_id="pp_client", phonepe_client_secret="pp_secret", phonepe_client_version="1",
                phonepe_env="sandbox", phonepe_webhook_username="hook_user", phonepe_webhook_password="hook_pass")
    base.update(kw)
    return SimpleNamespace(**base)


def test_default_account_and_provider_prefers_phonepe():
    with patch.object(phonepe, "get_settings", return_value=_settings()):
        account = phonepe.default_account()
        assert account["mode"] == "sandbox" and account["client_version"] == "1"
        assert payments.provider() == "phonepe"
    with patch.object(phonepe, "get_settings", return_value=_settings(phonepe_client_id="")):
        assert phonepe.default_account() is None


def test_webhook_authorization_is_sha256_of_username_password():
    good = hashlib.sha256(b"hook_user:hook_pass").hexdigest()
    with patch.object(phonepe, "get_settings", return_value=_settings()):
        assert phonepe.verify_webhook(good)
        assert phonepe.verify_webhook(good.upper())
        assert not phonepe.verify_webhook("nope")
    with patch.object(phonepe, "get_settings", return_value=_settings(phonepe_webhook_password="")):
        assert not phonepe.verify_webhook(good)


def test_paise_rounding():
    assert phonepe.paise("200") == 20000
    assert phonepe.paise("199.995") == 20000


@pytest.mark.parametrize("order,expected", [
    ({"state": "COMPLETED", "amount": 20000, "paymentDetails": [{"state": "FAILED"}, {"state": "COMPLETED", "transactionId": "OM1", "amount": 20000}]}, ("PAID", "OM1", 200.0)),
    ({"state": "PENDING", "amount": 20000}, ("ACTIVE", "", 200.0)),
    ({"state": "FAILED", "amount": 20000}, ("FAILED", "", 200.0)),
    (None, ("ACTIVE", "", 0.0)),
])
def test_fetch_phonepe_payment_maps_states(order, expected):
    with patch.object(phonepe, "order_status", AsyncMock(return_value=order)):
        assert asyncio.run(payments.fetch_phonepe_payment("o")) == expected


def test_real_gateway_calls_blocked_in_tests():
    with pytest.raises(phonepe.PhonePeError):
        asyncio.run(phonepe._token({"mode": "sandbox", "client_id": "x", "client_secret": "y"}))


def test_create_order_puts_order_id_in_return_url():
    reg = SimpleNamespace(registration_no="STRE2026-000001", amount=200)
    exam = SimpleNamespace(title="STRE 2026")
    create = AsyncMock(return_value={"redirectUrl": "https://mercury.phonepe.com/x"})
    with patch.object(phonepe, "create_checkout", create):
        order_id, url = asyncio.run(payments.create_phonepe_order(reg, exam, "https://oshitech.in/stre/status?order={order_id}#token=t"))
    assert order_id.startswith("STRE_STRE2026000001_") and url == "https://mercury.phonepe.com/x"
    args = create.await_args.args
    assert args[1] == 20000 and args[2] == f"https://oshitech.in/stre/status?order={order_id}#token=t"


def _webhook_client(db):
    app = FastAPI()
    app.post("/hook")(public_router.phonepe_webhook)
    app.dependency_overrides[public_router.get_db_session] = lambda: db
    return TestClient(app)


def test_webhook_rejects_bad_authorization():
    db = MagicMock()
    with patch.object(phonepe, "get_settings", return_value=_settings()):
        response = _webhook_client(db).post("/hook", json={"payload": {"merchantOrderId": "X"}}, headers={"Authorization": "bad"})
    assert response.status_code == 400
    db.execute.assert_not_called()


def test_webhook_confirms_via_status_api():
    reg = SimpleNamespace(is_paid=False)
    result = MagicMock()
    result.scalar_one_or_none.return_value = reg
    db = MagicMock()
    db.execute = AsyncMock(return_value=result)
    confirm = AsyncMock()
    auth = hashlib.sha256(b"hook_user:hook_pass").hexdigest()
    with patch.object(phonepe, "get_settings", return_value=_settings()), \
         patch.object(public_router, "_exam_and_slot", AsyncMock(return_value=("exam", None))), \
         patch.object(public_router, "_confirm_cashfree", confirm):
        response = _webhook_client(db).post("/hook", json={"event": "checkout.order.completed", "payload": {"merchantOrderId": "STRE_A_1"}}, headers={"Authorization": auth})
    assert response.status_code == 200
    confirm.assert_awaited_once_with(db, reg, "exam", "STRE_A_1")


# ---------------------------------------------------------------- subscriptions (Autopay)
from app.subscriptions import payments as sub_payments  # noqa: E402


def test_subscription_checkout_provider_needs_autopay_flag():
    with patch.object(phonepe, "get_settings", return_value=_settings()), \
         patch.object(sub_payments, "get_settings", return_value=SimpleNamespace(phonepe_autopay_enabled=True)):
        assert sub_payments.checkout_provider() == "phonepe"
    with patch.object(phonepe, "get_settings", return_value=_settings()), \
         patch.object(sub_payments, "get_settings", return_value=SimpleNamespace(phonepe_autopay_enabled=False, cashfree_app_id="cf", cashfree_secret_key="k")):
        assert sub_payments.checkout_provider() == "cashfree"


def test_create_phonepe_subscription_uses_plan_frequency():
    import uuid
    from decimal import Decimal

    checkout = SimpleNamespace(id=uuid.uuid4(), amount=Decimal("999.00"))
    plan = {"interval": 3, "interval_type": "MONTH"}
    setup = AsyncMock(return_value={"redirectUrl": "https://mercury.phonepe.com/m"})
    with patch.object(phonepe, "setup_subscription", setup):
        sub_id, url, payload = asyncio.run(sub_payments.create_phonepe_subscription(checkout, plan, return_url="https://x/subscription?subscription_id={subscription_id}"))
    order_id, called_sub, amount, max_amount, frequency, return_url = setup.await_args.args
    assert sub_id.startswith("OSHPP_") and order_id.startswith("OSHPPS_") and url == "https://mercury.phonepe.com/m"
    assert (called_sub, amount, max_amount, frequency) == (sub_id, 99900, 99900, "QUARTERLY")
    assert return_url.endswith(sub_id) and payload["setup_order_id"] == order_id


@pytest.mark.parametrize("state,order_state,expected", [
    ("ACTIVE", "COMPLETED", "ACTIVE"), ("ACTIVE", "PENDING", "PENDING"), ("ACTIVATION_IN_PROGRESS", "FAILED", "FAILED"),
    ("REVOKED", "COMPLETED", "REVOKED"), ("CANCEL_IN_PROGRESS", "COMPLETED", "CANCELLED"),
])
def test_fetch_phonepe_subscription_states(state, order_state, expected):
    order = {"state": order_state, "amount": 99900, "paymentDetails": [{"state": order_state, "transactionId": "TX", "amount": 99900}]}
    with patch.object(phonepe, "subscription_status", AsyncMock(return_value={"state": state, "maxAmount": 99900})), \
         patch.object(phonepe, "order_status", AsyncMock(return_value=order)):
        data = asyncio.run(sub_payments.fetch_phonepe_subscription("OSHPP_x", "OSHPPS_x"))
    assert data["subscription_status"] == expected
    assert data["plan_details"]["plan_amount"] == "999"


# ---------------------------------------------------------------- school fee (per-school PhonePe merchant)
from app.campus import fee_checkout  # noqa: E402


def _fee_settings(accounts):
    import json

    s = SimpleNamespace(site_url="https://school.example", school_fee_phonepe_accounts=json.dumps(accounts), school_fee_cashfree_accounts_dict={"s1": {"app_id": "cf", "secret_key": "k", "mode": "sandbox"}})
    s.school_fee_phonepe_accounts_dict = accounts
    return s


def test_school_merchant_prefers_valid_phonepe_account():
    good = {"s1": {"client_id": "c", "client_secret": "s", "mode": "sandbox"}}
    with patch.object(fee_checkout, "get_settings", return_value=_fee_settings(good)):
        account = fee_checkout.merchant_account("s1")
        assert account["provider"] == "phonepe" and fee_checkout.merchant_key(account) == "phonepe:sandbox:c"
    with patch.object(fee_checkout, "get_settings", return_value=_fee_settings({"s1": {"client_id": "c"}})):
        assert fee_checkout.merchant_account("s1")["app_id"] == "cf"


def test_school_fee_phonepe_paid_settles_once():
    import uuid
    from datetime import datetime, timedelta, timezone
    from decimal import Decimal

    checkout = SimpleNamespace(id=uuid.uuid4(), amount=Decimal("975.00"), payment_id=None, closed=False,
                               merchant_key="phonepe:sandbox:c", expires_at=datetime.now(timezone.utc) + timedelta(minutes=20))
    account = {"provider": "phonepe", "mode": "sandbox", "client_id": "c", "client_secret": "s"}
    order = {"state": "COMPLETED", "amount": 97500, "paymentDetails": [{"state": "COMPLETED", "transactionId": "T9", "amount": 97500, "timestamp": 1767000000000}]}
    settle = AsyncMock(return_value=SimpleNamespace(id="receipt-1"))
    redis = MagicMock(delete=AsyncMock())
    with patch.object(phonepe, "order_status", AsyncMock(return_value=order)), patch.object(fee_checkout, "_settle_checkout", settle), \
         patch("app.core.security.sessions.get_redis", return_value=redis):
        result = asyncio.run(fee_checkout.checkout_status(MagicMock(), checkout, account, None))
    assert result == {"checkout_id": str(checkout.id), "status": "paid", "payment_id": "receipt-1"}
    assert settle.await_args.args[2]["cf_payment_id"] == "T9"
    bad = {**order, "paymentDetails": [{"state": "COMPLETED", "transactionId": "T9", "amount": 100}]}
    with patch.object(phonepe, "order_status", AsyncMock(return_value=bad)), pytest.raises(fee_checkout.PaymentError):
        asyncio.run(fee_checkout.checkout_status(MagicMock(), checkout, account, None))

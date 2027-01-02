import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from app.stre import public_router
from app.stre.public_router import _pydantic_errors_to_dict, manual_payment_enabled, online_checkout_enabled, payment_mode


class RegistrationDeliveryTests(unittest.IsolatedAsyncioTestCase):
    async def test_confirmation_uses_queued_entry_and_new_session(self):
        entry = MagicMock(status="queued", kind="registration")
        reg, exam = MagicMock(), MagicMock()
        db = AsyncMock()
        db.get.side_effect = [entry, reg, exam]
        with patch.object(public_router, "async_session_maker") as sessions, patch.object(public_router, "deliver") as send:
            sessions.return_value.__aenter__.return_value = db
            await public_router._deliver_registration(entry.id)
            send.assert_awaited_once_with(db, reg, exam, "registration", log_entry=entry)

    async def test_completed_confirmation_is_not_sent_again(self):
        db = AsyncMock()
        db.get.return_value = MagicMock(status="sent")
        with patch.object(public_router, "async_session_maker") as sessions, patch.object(public_router, "deliver") as send:
            sessions.return_value.__aenter__.return_value = db
            await public_router._deliver_registration(MagicMock())
            send.assert_not_awaited()


class StatusDataTests(unittest.IsolatedAsyncioTestCase):
    async def test_status_includes_candidate_name_and_date_of_birth(self):
        registration = SimpleNamespace(
            status="payment_pending", status_label=lambda: "Payment pending", access_token="token",
            registration_no="STRE2027-000123", roll_no="", full_name="Riya Verma", date_of_birth=date(2010, 8, 15),
            amount=200, payment_method="", payment_reference="", gateway_payment_id="", razorpay_payment_id="",
            paid_at=None, payment_attempts=0, last_payment_status="",
            last_payment_error="", exam_mode="offline",
        )
        exam = SimpleNamespace(results_published=False)

        data = await public_router._status_data(AsyncMock(), registration, exam)

        self.assertEqual(data["full_name"], "Riya Verma")
        self.assertEqual(data["date_of_birth"], "2010-08-15")


def _settings(**overrides):
    settings = MagicMock()
    settings.stre_payment_mode = overrides.get("stre_payment_mode", "")
    settings.stre_payment_form_url = overrides.get("stre_payment_form_url", "")
    settings.stre_upi_id = overrides.get("stre_upi_id", "")
    return settings


class PaymentModeTests(unittest.TestCase):
    """Matches Django views.py's payment_mode()/online_checkout_enabled()/
    manual_payment_enabled() decision table exactly."""

    def test_no_provider_forces_link_mode(self):
        with patch.object(public_router, "get_settings", return_value=_settings()), \
             patch.object(public_router.payments, "provider", return_value=None):
            self.assertEqual(payment_mode(), "link")

    def test_defaults_to_online_when_provider_and_no_link_configured(self):
        with patch.object(public_router, "get_settings", return_value=_settings()), \
             patch.object(public_router.payments, "provider", return_value="cashfree"):
            self.assertEqual(payment_mode(), "online")

    def test_defaults_to_link_when_form_url_configured_but_mode_unset(self):
        with patch.object(public_router, "get_settings", return_value=_settings(stre_payment_form_url="https://pay.example.com")), \
             patch.object(public_router.payments, "provider", return_value="cashfree"):
            self.assertEqual(payment_mode(), "link")

    def test_explicit_both_mode_with_upi_configured(self):
        with patch.object(public_router, "get_settings", return_value=_settings(stre_payment_mode="both", stre_upi_id="exam@upi")), \
             patch.object(public_router.payments, "provider", return_value="cashfree"):
            self.assertEqual(payment_mode(), "both")

    def test_link_mode_falls_back_to_online_without_form_url_or_upi(self):
        with patch.object(public_router, "get_settings", return_value=_settings(stre_payment_mode="link")), \
             patch.object(public_router.payments, "provider", return_value="cashfree"):
            self.assertEqual(payment_mode(), "online")

    def test_online_checkout_enabled_requires_provider(self):
        with patch.object(public_router, "get_settings", return_value=_settings(stre_payment_mode="online")), \
             patch.object(public_router.payments, "provider", return_value=None):
            self.assertFalse(online_checkout_enabled())

    def test_online_checkout_enabled_true_for_online_mode(self):
        with patch.object(public_router, "get_settings", return_value=_settings(stre_payment_mode="online")), \
             patch.object(public_router.payments, "provider", return_value="cashfree"):
            self.assertTrue(online_checkout_enabled())

    def test_manual_payment_enabled_true_for_link_and_both(self):
        with patch.object(public_router, "get_settings", return_value=_settings(stre_payment_mode="both", stre_upi_id="x")), \
             patch.object(public_router.payments, "provider", return_value="cashfree"):
            self.assertTrue(manual_payment_enabled())

    def test_manual_payment_enabled_false_for_online_only(self):
        with patch.object(public_router, "get_settings", return_value=_settings(stre_payment_mode="online")), \
             patch.object(public_router.payments, "provider", return_value="cashfree"):
            self.assertFalse(manual_payment_enabled())


class SafeFormUrlTests(unittest.TestCase):
    def test_rejects_non_https_url(self):
        with patch.object(public_router, "get_settings", return_value=_settings(stre_payment_form_url="http://insecure.example.com")):
            self.assertEqual(public_router._safe_form_url(), "")

    def test_accepts_https_url(self):
        with patch.object(public_router, "get_settings", return_value=_settings(stre_payment_form_url="https://pay.example.com")):
            self.assertEqual(public_router._safe_form_url(), "https://pay.example.com")


class PydanticErrorsToDictTests(unittest.TestCase):
    def test_converts_validation_error_to_field_dict(self):
        from pydantic import BaseModel, ValidationError

        class Model(BaseModel):
            email: str
            age: int

        try:
            Model(email="x", age="not-a-number")
        except ValidationError as exc:
            errors = _pydantic_errors_to_dict(exc)
            self.assertIn("age", errors)
            self.assertIsInstance(errors["age"], list)


class RouteRegistrationTests(unittest.TestCase):
    """Sanity check that every public candidate endpoint from Django's urls.py
    (excluding the admin/results sub-paths, which are Phase 3 scope) is wired."""

    def test_expected_paths_are_registered(self):
        from app.stre.public_router import router

        paths = {r.path for r in router.routes}
        expected = {
            "/public/", "/register/", "/status/", "/pay/order/", "/pay/verify/", "/pay/failed/",
            "/pay/manual/", "/pay/cashfree-webhook/", "/pay/phonepe-webhook/", "/admit-card/", "/admit-card/download/",
            "/registration/download/", "/receipt/download/", "/question-paper/download/", "/files/{token}/{kind}/", "/verify/{roll_no}/", "/otp/send/",
            "/otp/verify/", "/captcha/", "/notices/", "/notice-files/{notice_id}/", "/support/",
        }
        self.assertEqual(paths, expected)

    def test_mounted_under_stre_prefix_in_app(self):
        from app.main import app
        from app.stre.public_router import router as stre_router

        from tests.route_paths import route_paths
        paths = set(route_paths(app))
        self.assertIn("/api/v1/stre/register/", paths)
        self.assertIn("/api/v1/stre/public/", paths)


if __name__ == "__main__":
    unittest.main()

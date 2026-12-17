import unittest
import uuid
from decimal import Decimal

from app.campus.fee_checkout import _matches_amount, _order_id
from app.campus.payments import verify_cashfree_webhook
from app.campus.schemas import CashfreeRefundIn, CollectionDatesIn, OfflineAdjustmentIn


class OrderIdTests(unittest.TestCase):
    def test_order_id_matches_the_webhook_regex(self):
        import re

        checkout_id = uuid.uuid4()
        order_id = _order_id(checkout_id)
        self.assertTrue(re.fullmatch(r"fee_[0-9a-f]{32}", order_id))
        self.assertEqual(order_id, f"fee_{checkout_id.hex}")


class MatchesAmountTests(unittest.TestCase):
    def test_matches_equal_string_amount(self):
        self.assertTrue(_matches_amount("100.00", Decimal("100.00")))

    def test_matches_equal_float_amount(self):
        self.assertTrue(_matches_amount(100.0, Decimal("100.00")))

    def test_rejects_mismatched_amount(self):
        self.assertFalse(_matches_amount("99.99", Decimal("100.00")))

    def test_rejects_invalid_value(self):
        self.assertFalse(_matches_amount("not-a-number", Decimal("100.00")))

    def test_rejects_none(self):
        self.assertFalse(_matches_amount(None, Decimal("100.00")))


class VerifyCashfreeWebhookTests(unittest.TestCase):
    def test_valid_signature_matches(self):
        import base64
        import hashlib
        import hmac

        secret = "topsecret"
        timestamp = "1700000000"
        body = b'{"type":"PAYMENT_SUCCESS_WEBHOOK"}'
        expected = base64.b64encode(hmac.new(secret.encode(), timestamp.encode() + body, hashlib.sha256).digest()).decode()
        self.assertTrue(verify_cashfree_webhook(body, timestamp, expected, secret_key=secret))

    def test_invalid_signature_rejected(self):
        self.assertFalse(verify_cashfree_webhook(b"{}", "1700000000", "bogus-signature", secret_key="topsecret"))

    def test_wrong_secret_rejected(self):
        import base64
        import hashlib
        import hmac

        timestamp = "1700000000"
        body = b"{}"
        signature = base64.b64encode(hmac.new(b"right-secret", timestamp.encode() + body, hashlib.sha256).digest()).decode()
        self.assertFalse(verify_cashfree_webhook(body, timestamp, signature, secret_key="wrong-secret"))

    def test_missing_signature_rejected(self):
        self.assertFalse(verify_cashfree_webhook(b"{}", "1700000000", "", secret_key="topsecret"))


class CashfreeRefundInSchemaTests(unittest.TestCase):
    def test_accepts_valid_refund_id(self):
        refund = CashfreeRefundIn(refund_id="refund_123-ABC", reason="Parent requested refund")
        self.assertEqual(refund.refund_id, "refund_123-ABC")

    def test_rejects_refund_id_with_invalid_characters(self):
        with self.assertRaises(Exception):
            CashfreeRefundIn(refund_id="refund 123!", reason="x")


class OfflineAdjustmentInSchemaTests(unittest.TestCase):
    def test_accepts_offline_refund_kind(self):
        adjustment = OfflineAdjustmentIn(kind="offline_refund", amount=Decimal("50"), reference="REF-1", reason="Overpaid")
        self.assertEqual(adjustment.kind, "offline_refund")

    def test_accepts_correction_kind(self):
        adjustment = OfflineAdjustmentIn(kind="correction", amount=Decimal("10"), reference="REF-2", reason="Clerical error")
        self.assertEqual(adjustment.kind, "correction")

    def test_rejects_unknown_kind(self):
        with self.assertRaises(Exception):
            OfflineAdjustmentIn(kind="bogus", amount=Decimal("10"), reference="REF-3", reason="x")

    def test_rejects_zero_amount(self):
        with self.assertRaises(Exception):
            OfflineAdjustmentIn(kind="correction", amount=Decimal("0"), reference="REF-4", reason="x")

    def test_rejects_negative_amount(self):
        with self.assertRaises(Exception):
            OfflineAdjustmentIn(kind="correction", amount=Decimal("-5"), reference="REF-5", reason="x")


class CollectionDatesInSchemaTests(unittest.TestCase):
    def test_accepts_start_before_end(self):
        from datetime import date

        dates = CollectionDatesIn(start=date(2026, 1, 1), end=date(2026, 1, 31))
        self.assertEqual(dates.start, date(2026, 1, 1))

    def test_accepts_equal_start_and_end(self):
        from datetime import date

        dates = CollectionDatesIn(start=date(2026, 1, 1), end=date(2026, 1, 1))
        self.assertEqual(dates.start, dates.end)

    def test_rejects_start_after_end(self):
        from datetime import date

        with self.assertRaises(Exception):
            CollectionDatesIn(start=date(2026, 2, 1), end=date(2026, 1, 1))


class RouteOrderingTests(unittest.TestCase):
    """checkout_router's literal fee-invoices/fee-payments paths must be
    registered (via main.py's include_router order) before fees_router's
    parameterized /{invoice_id}/ and /{payment_id}/ routes, or they would
    422 against the path param instead of reaching the intended handler."""

    def test_checkout_router_mounted_before_invoice_and_payment_detail_routers(self):
        from app.main import app

        wrapper_routers = [w.original_router for w in app.routes if getattr(w, "original_router", None) is not None]
        from app.campus.fee_checkout_router import checkout_router
        from app.campus.fees_router import invoice_router, payment_router

        checkout_index = wrapper_routers.index(checkout_router)
        invoice_index = wrapper_routers.index(invoice_router)
        payment_index = wrapper_routers.index(payment_router)
        self.assertLess(checkout_index, invoice_index)
        self.assertLess(checkout_index, payment_index)


if __name__ == "__main__":
    unittest.main()

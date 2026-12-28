import hashlib
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.core import phonepe
from apps.core.roles import Role
from apps.core.tests import User, make_school
from apps.students.models import ParentStudentLink
from apps.students.tests import make_student

from .models import FeeAdjustment, FeeCheckout, FeeInvoice, FeePayment


class SchoolFeePhonePeTests(APITestCase):
    """School ka apna PhonePe merchant: fee ka paisa seedha school ko; Cashfree account ho tab bhi PhonePe pehle."""

    merchant = {"client_id": "school-pp", "client_secret": "school-secret", "client_version": "1", "mode": "sandbox",
                "webhook_username": "school_hook", "webhook_password": "school_pass"}

    @classmethod
    def setUpTestData(cls):
        data = make_school("a")
        cls.school, cls.admin = data["school"], data["admin"]
        cls.student = make_student(data, 1)
        cls.parent = User.objects.create(email="parent@pp.example", role=Role.PARENT, school=cls.school, phone="9876543210")
        ParentStudentLink.objects.create(parent=cls.parent, student=cls.student, school=cls.school)
        cls.invoice = FeeInvoice.objects.create(school=cls.school, student=cls.student, title="Tuition", amount=Decimal("1000.00"),
                                                discount=Decimal("25.00"), due_date=timezone.localdate())

    def setUp(self):
        cache.clear()
        config = override_settings(
            SITE_URL="https://school.example",
            SCHOOL_FEE_PHONEPE_ACCOUNTS={str(self.school.pk): self.merchant},
            SCHOOL_FEE_CASHFREE_ACCOUNTS={str(self.school.pk): {"app_id": "cf", "secret_key": "cfs", "mode": "sandbox"}},
        )
        config.enable()
        self.addCleanup(config.disable)
        self.orders = {}
        for name, fn in (("order_status", self.order_status), ("create_checkout", self.create_checkout), ("refund_status", self.refund_status)):
            p = patch(f"apps.core.phonepe.{name}", side_effect=fn)
            p.start()
            self.addCleanup(p.stop)
        self.client.force_authenticate(self.parent)

    def order_status(self, order_id, account=None):
        self.assertEqual(account["client_id"], "school-pp")
        return self.orders.get(order_id)

    def create_checkout(self, order_id, amount, redirect_url, account=None, **kw):
        self.assertEqual(account["client_id"], "school-pp")
        self.orders[order_id] = {"state": "PENDING", "amount": amount}
        self.redirect = redirect_url
        return {"orderId": "OMO", "state": "PENDING", "redirectUrl": "https://mercury.phonepe.com/fee"}

    def refund_status(self, refund_id, account=None):
        return self.refund

    def start(self):
        return self.client.post(f"/api/v1/fee-invoices/{self.invoice.pk}/checkout/", {}, format="json")

    def paid(self, checkout, amount=97500):
        self.orders[checkout.order_id] = {"state": "COMPLETED", "amount": 97500,
                                          "paymentDetails": [{"state": "COMPLETED", "transactionId": "T900", "amount": amount, "timestamp": 1767000000000}]}

    def test_start_returns_phonepe_page_and_reuses_it(self):
        first = self.start()
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual((first.data["status"], first.data["provider"], first.data["redirect_url"]), ("ready", "phonepe", "https://mercury.phonepe.com/fee"))
        checkout = FeeCheckout.objects.get()
        self.assertEqual(self.orders[checkout.order_id]["amount"], 97500)
        self.assertIn(f"fee_checkout={checkout.pk}", self.redirect)
        self.assertTrue(checkout.merchant_key.startswith("phonepe:sandbox:"))
        self.assertEqual(self.start().data, first.data)

    def test_completed_payment_creates_one_receipt(self):
        self.start()
        checkout = FeeCheckout.objects.get()
        self.paid(checkout)
        result = self.client.post(f"/api/v1/fee-checkouts/{checkout.pk}/verify/").data
        self.assertEqual(result["status"], "paid")
        payment = FeePayment.objects.get()
        self.assertEqual((payment.amount, payment.reference, str(payment.pk)), (Decimal("975.00"), "T900", result["payment_id"]))
        self.client.post(f"/api/v1/fee-checkouts/{checkout.pk}/verify/")
        self.assertEqual(FeePayment.objects.count(), 1)

    def test_amount_mismatch_or_failed_order(self):
        self.start()
        checkout = FeeCheckout.objects.get()
        self.paid(checkout, amount=100)
        self.assertEqual(self.client.post(f"/api/v1/fee-checkouts/{checkout.pk}/verify/").status_code, 502)
        self.orders[checkout.order_id] = {"state": "FAILED", "amount": 97500}
        self.assertEqual(self.client.post(f"/api/v1/fee-checkouts/{checkout.pk}/verify/").data["status"], "expired")
        self.assertFalse(FeePayment.objects.exists())

    def test_webhook_uses_school_account_password(self):
        self.start()
        checkout = FeeCheckout.objects.get()
        self.paid(checkout)
        body = {"event": "checkout.order.completed", "payload": {"merchantOrderId": checkout.order_id}}
        self.client.force_authenticate(None)
        bad = self.client.post("/api/v1/fee-checkouts/phonepe-webhook/", body, format="json", HTTP_AUTHORIZATION=hashlib.sha256(b"x:y").hexdigest())
        self.assertEqual(bad.status_code, 403)
        ok = self.client.post("/api/v1/fee-checkouts/phonepe-webhook/", body, format="json", HTTP_AUTHORIZATION=hashlib.sha256(b"school_hook:school_pass").hexdigest())
        self.assertEqual(ok.status_code, 200, ok.data)
        self.assertTrue(FeePayment.objects.exists())

    def test_refund_verified_with_phonepe(self):
        self.start()
        checkout = FeeCheckout.objects.get()
        self.paid(checkout)
        payment_id = self.client.post(f"/api/v1/fee-checkouts/{checkout.pk}/verify/").data["payment_id"]
        self.client.force_authenticate(self.admin)
        url = f"/api/v1/fee-payments/{payment_id}/record-adjustment/"
        self.refund = {"originalMerchantOrderId": "fee_other", "state": "COMPLETED", "amount": 10000, "timestamp": 1767000000000}
        self.assertEqual(self.client.post(url, {"refund_id": "R1", "reason": "Excess"}, format="json").status_code, 400)
        self.refund = {"originalMerchantOrderId": checkout.order_id, "state": "COMPLETED", "amount": 10000, "timestamp": 1767000000000}
        response = self.client.post(url, {"refund_id": "R1", "reason": "Excess"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        entry = FeeAdjustment.objects.get()
        self.assertEqual((entry.amount, entry.reference), (Decimal("100.00"), "R1"))

    def test_invalid_account_falls_back_to_cashfree(self):
        from .fee_checkout import merchant_account

        with override_settings(SCHOOL_FEE_PHONEPE_ACCOUNTS={str(self.school.pk): {"client_id": "x"}}):
            self.assertEqual(merchant_account(self.school.pk)["app_id"], "cf")
        self.assertEqual(merchant_account(self.school.pk)["provider"], "phonepe")
        self.assertTrue(phonepe.valid_account(self.merchant))

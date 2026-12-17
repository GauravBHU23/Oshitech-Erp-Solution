import base64
import hashlib
import hmac
import json
from decimal import Decimal
from unittest.mock import patch

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.core.roles import Role
from apps.core.tests import User, make_school
from apps.stre.payments import PaymentError
from apps.students.models import ParentStudentLink
from apps.students.tests import make_student

from .models import FeeCheckout, FeeInvoice, FeePayment
from .tasks import reconcile_school_fee_checkouts


class SchoolFeeCheckoutTests(APITestCase):
    merchant = {"app_id": "test-app", "secret_key": "test-webhook-secret", "mode": "sandbox"}

    @classmethod
    def setUpTestData(cls):
        school_data = make_school("a")
        cls.school = school_data["school"]
        cls.admin = school_data["admin"]
        cls.student = make_student(school_data, 1)
        cls.parent = User.objects.create(email="parent@a.example", role=Role.PARENT, school=cls.school, phone="9876543210")
        cls.link = ParentStudentLink.objects.create(parent=cls.parent, student=cls.student, school=cls.school)
        cls.invoice = FeeInvoice.objects.create(
            school=cls.school, student=cls.student, title="Tuition", amount=Decimal("1000.00"),
            discount=Decimal("25.00"), due_date=timezone.localdate(),
        )

    def setUp(self):
        cache.clear()
        config = override_settings(SITE_URL="https://school.example", SCHOOL_FEE_CASHFREE_ACCOUNTS={str(self.school.pk): self.merchant})
        config.enable()
        self.addCleanup(config.disable)
        gateway_patch = patch("apps.campus.fee_checkout.cashfree_request", side_effect=self.cashfree)
        self.gateway = gateway_patch.start()
        self.addCleanup(gateway_patch.stop)
        self.orders = {}
        self.transactions = []
        self.client.force_authenticate(self.parent)

    def cashfree(self, method, path, payload=None, **kwargs):
        self.assertEqual(kwargs["account"], self.merchant)
        if method == "POST":
            key = payload["order_id"]
            self.assertEqual(kwargs["idempotency_key"].hex, key.removeprefix("fee_"))
            self.orders[key] = {**payload, "order_status": "ACTIVE", "payment_session_id": "test-session"}
            return self.orders[key]
        key = path.split("/")[2]
        if key not in self.orders:
            raise PaymentError("Order not found", status=404)
        return self.transactions if path.endswith("/payments") else self.orders[key]

    def start(self):
        return self.client.post(f"/api/v1/fee-invoices/{self.invoice.pk}/checkout/", {"amount": "1.00"}, format="json")

    def verify(self, checkout):
        return self.client.post(f"/api/v1/fee-checkouts/{checkout.pk}/verify/")

    def mark_paid(self, checkout, amount="975.00", currency="INR"):
        self.orders[checkout.order_id]["order_status"] = "PAID"
        self.transactions = [{
            "cf_payment_id": "1234567890", "payment_status": "SUCCESS", "payment_currency": currency,
            "payment_amount": amount, "payment_completion_time": "2026-01-12T13:50:00+05:30",
        }]

    def test_order_uses_server_balance_and_reuses_the_same_order(self):
        first = self.start()
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(first.data["status"], "ready")
        second = self.start()
        self.assertEqual(first.data, second.data)
        checkout = FeeCheckout.objects.get()
        order = self.orders[checkout.order_id]
        self.assertEqual(order["order_amount"], 975.0)
        self.assertEqual(order["order_meta"]["notify_url"], "https://school.example/api/v1/fee-checkouts/cashfree-webhook/")
        self.assertIn(str(checkout.pk), order["order_meta"]["return_url"])
        self.assertFalse(FeePayment.objects.exists())

    def test_checkout_and_receipt_require_active_parent_link(self):
        self.assertEqual(self.start().status_code, 200)
        checkout = FeeCheckout.objects.get()
        self.mark_paid(checkout)
        payment_id = self.verify(checkout).data["payment_id"]
        receipt_url = f"/api/v1/fee-payments/{payment_id}/"
        receipt = self.client.get(receipt_url)
        self.assertEqual(receipt.data["school_details"]["name"], self.school.name)
        self.link.is_active = False
        self.link.save(update_fields=["is_active"])
        self.assertEqual(self.start().status_code, 404)
        self.assertEqual(self.verify(checkout).status_code, 404)
        self.assertEqual(self.client.get(receipt_url).status_code, 404)
        self.client.force_authenticate(self.student.user)
        self.assertEqual(self.start().status_code, 403)

    def test_retry_reuses_the_order_after_the_create_response_times_out(self):
        def lose_create_response(method, path, payload=None, **kwargs):
            response = self.cashfree(method, path, payload, **kwargs)
            if method == "POST":
                raise PaymentError("Timed out after Cashfree created the order")
            return response

        self.gateway.side_effect = lose_create_response
        self.assertEqual(self.start().status_code, 502)
        response = self.start()
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "ready")
        self.assertEqual(FeeCheckout.objects.count(), 1)
        self.assertEqual(len(self.orders), 1)

    def test_pending_order_blocks_manual_payment_until_gateway_confirms_expiry(self):
        self.assertEqual(self.start().status_code, 200)
        checkout = FeeCheckout.objects.get()
        self.orders[checkout.order_id]["order_status"] = "EXPIRED"
        self.transactions = [{"payment_status": "PENDING"}]
        self.assertEqual(self.verify(checkout).data["status"], "pending")
        self.client.force_authenticate(self.admin)
        invoice_url = f"/api/v1/fee-invoices/{self.invoice.pk}/"
        self.assertEqual(self.client.get(invoice_url).data["pending_checkout_id"], str(checkout.pk))
        payment = {"invoice": str(self.invoice.pk), "amount": "100.00", "mode": "cash"}
        self.assertEqual(self.client.post("/api/v1/fee-payments/", payment, format="json").status_code, 400)
        self.transactions = [{"payment_status": "FAILED"}]
        reconcile_school_fee_checkouts()
        checkout.refresh_from_db()
        self.assertTrue(checkout.closed)
        self.assertIsNone(self.client.get(invoice_url).data["pending_checkout_id"])
        self.assertEqual(self.client.post("/api/v1/fee-payments/", payment, format="json").status_code, 201)

    def test_gateway_amount_or_currency_mismatch_does_not_create_receipt(self):
        self.assertEqual(self.start().status_code, 200)
        checkout = FeeCheckout.objects.get()
        for amount, currency in [("1.00", "INR"), ("975.00", "USD")]:
            self.mark_paid(checkout, amount=amount, currency=currency)
            self.assertEqual(self.verify(checkout).status_code, 502)
            self.assertFalse(FeePayment.objects.exists())

    def test_changing_merchant_does_not_replace_an_unresolved_checkout(self):
        self.assertEqual(self.start().status_code, 200)
        checkout = FeeCheckout.objects.get()
        other_merchant = {**self.merchant, "app_id": "different-merchant"}
        with override_settings(SCHOOL_FEE_CASHFREE_ACCOUNTS={str(self.school.pk): other_merchant}):
            self.assertEqual(self.start().status_code, 502)
        checkout.refresh_from_db()
        self.assertFalse(checkout.closed)
        self.assertEqual(FeeCheckout.objects.count(), 1)

    def test_signed_webhook_and_repeat_verification_create_one_receipt(self):
        self.assertEqual(self.start().status_code, 200)
        checkout = FeeCheckout.objects.get()
        self.mark_paid(checkout)
        body = json.dumps({"type": "PAYMENT_SUCCESS_WEBHOOK", "data": {"order": {"order_id": checkout.order_id}}}).encode()
        timestamp = "123456789"
        signature = base64.b64encode(hmac.new(self.merchant["secret_key"].encode(), timestamp.encode() + body, hashlib.sha256).digest()).decode()
        url = "/api/v1/fee-checkouts/cashfree-webhook/"
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(url, body, content_type="application/json").status_code, 403)
        for _ in range(2):
            response = self.client.post(url, body, content_type="application/json", HTTP_X_WEBHOOK_TIMESTAMP=timestamp, HTTP_X_WEBHOOK_SIGNATURE=signature)
            self.assertEqual(response.status_code, 200, response.data)
        payment = FeePayment.objects.get()
        self.assertEqual(payment.reference, "1234567890")
        self.assertEqual(payment.mode, FeePayment.Mode.ONLINE)
        self.assertEqual(self.invoice.balance, Decimal("0.00"))
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.verify(checkout).data["payment_id"], str(payment.pk))
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(f"/api/v1/fee-payments/{payment.pk}/").status_code, 400)

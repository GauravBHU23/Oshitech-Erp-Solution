import csv
from datetime import timedelta
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.core.roles import Role
from apps.core.tests import User, make_school
from apps.students.models import ParentStudentLink
from apps.students.tests import make_student

from .models import FeeAdjustment, FeeCheckout, FeeInvoice, FeePayment


class FeeAdjustmentTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        school_data = make_school("a")
        cls.admin = school_data["admin"]
        cls.school = school_data["school"]
        cls.student = make_student(school_data, 1)
        cls.parent = User.objects.create(email="refund-parent@example.com", role=Role.PARENT, school=cls.school)
        ParentStudentLink.objects.create(parent=cls.parent, student=cls.student, school=cls.school)
        cls.other = make_school("b")
        cls.day = timezone.localdate()
        cls.invoice = FeeInvoice.objects.create(
            school=cls.school, student=cls.student, amount=Decimal("900.00"), due_date=cls.day, title="Tuition",
        )
        cls.payment = FeePayment.objects.create(
            school=cls.school, invoice=cls.invoice, amount=cls.invoice.amount, paid_on=cls.day - timedelta(days=1),
            reference="=2+3",
        )

    def setUp(self):
        cache.clear()
        self.client.force_authenticate(self.admin)
        self.url = f"/api/v1/fee-payments/{self.payment.pk}/record-adjustment/"

    def adjustment(self, **fields):
        return self.client.post(self.url, {
            "kind": "correction", "amount": "250.00", "effective_date": self.day.isoformat(),
            "reference": "audit-123", "reason": "Duplicate office entry", **fields,
        }, format="json")

    def test_correction_is_idempotent_and_reopens_balance_across_views(self):
        first = self.adjustment()
        self.assertEqual(first.status_code, 201, first.data)
        second = self.adjustment()
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(second.data["id"], first.data["id"])
        self.assertEqual(self.adjustment(amount="260.00").status_code, 400)
        self.assertEqual(self.adjustment(amount="700.00", reference="exceeds-balance").status_code, 400)
        self.assertEqual(FeeAdjustment.objects.count(), 1)
        self.assertEqual(self.invoice.balance, Decimal("250.00"))
        self.assertEqual(FeePayment.objects.get(pk=self.payment.pk).amount, Decimal("900.00"))
        self.assertEqual(self.client.delete(f"/api/v1/fee-payments/{self.payment.pk}/").status_code, 400)
        invoice = self.client.get(f"/api/v1/fee-invoices/{self.invoice.pk}/")
        self.assertEqual(invoice.data["balance"], "250.00")
        self.assertEqual(Decimal(str(self.client.get("/api/v1/fee-payments/collection/").data["today"])), Decimal("-250.00"))
        self.client.force_authenticate(self.parent)
        fees = self.client.get("/api/v1/parent-portal/").data["children"][0]["fees"]
        self.assertEqual(Decimal(fees["balance"]), Decimal("250.00"))
        self.assertEqual(fees["invoices"][0]["payments"][0]["adjustment_total"], "250.00")

    def test_csv_is_school_scoped_uses_adjustment_dates_and_escapes_cell_text(self):
        self.assertEqual(self.adjustment().status_code, 201)
        other_student = make_student(self.other, 1)
        other_invoice = FeeInvoice.objects.create(school=self.other["school"], student=other_student, title="Other tuition", amount=300, due_date=self.day)
        FeePayment.objects.create(school=self.other["school"], invoice=other_invoice, amount=300, paid_on=self.day, reference="other-school")

        def rows(start):
            response = self.client.get("/api/v1/fee-payments/collection-csv/", {"start": start, "end": self.day})
            self.assertEqual(response.status_code, 200)
            self.assertIn("attachment", response["Content-Disposition"])
            return list(csv.DictReader(StringIO(b"".join(response.streaming_content).decode("utf-8-sig"))))

        all_rows = rows(self.day - timedelta(days=1))
        self.assertEqual([row["Net amount (INR)"] for row in all_rows], ["900.00", "-250.00"])
        self.assertEqual(all_rows[0]["Reference"], "'=2+3")
        self.assertEqual([row["Entry"] for row in rows(self.day)], ["Payment correction"])
        self.client.force_authenticate(self.other["admin"])
        self.assertEqual(self.adjustment().status_code, 404)
        self.client.force_authenticate(self.student.user)
        self.assertEqual(self.adjustment().status_code, 403)
        self.assertEqual(self.client.get("/api/v1/fee-payments/collection-csv/", {"start": self.day, "end": self.day}).status_code, 403)

    def test_online_adjustment_requires_successful_matching_cashfree_refund(self):
        checkout = FeeCheckout.objects.create(
            invoice=self.invoice, amount=self.payment.amount, merchant_key="sandbox:school-app",
            customer_phone="9876543210", expires_at=timezone.now(), closed=True,
            payment=self.payment, gateway_payment_id="987654",
        )
        merchant = {"app_id": "school-app", "mode": "sandbox", "secret_key": "mock-secret"}
        data = {"refund_id": "REFUND_1", "reason": "Overpayment"}
        matching_refund = {
            "order_id": checkout.order_id, "refund_id": "REFUND_1", "cf_payment_id": "987654",
            "refund_currency": "INR", "refund_amount": "100.00", "refund_status": "SUCCESS",
            "processed_at": timezone.localtime().isoformat(),
        }
        self.assertEqual(self.adjustment().status_code, 400)
        with override_settings(SITE_URL="https://school.example", SCHOOL_FEE_CASHFREE_ACCOUNTS={str(self.school.pk): merchant}):
            with patch("apps.campus.fee_adjustments.cashfree_request") as gateway:
                for mismatch in ({"refund_status": "PENDING"}, {"cf_payment_id": "different"}, {"refund_currency": "USD"}):
                    gateway.return_value = {**matching_refund, **mismatch}
                    self.assertEqual(self.client.post(self.url, data, format="json").status_code, 400)
                self.assertFalse(FeeAdjustment.objects.exists())
                gateway.return_value = matching_refund
                self.assertEqual(self.client.post(self.url, data, format="json").status_code, 201)
                self.assertEqual(self.client.post(self.url, data, format="json").status_code, 200)
                gateway.assert_called_with("GET", f"/orders/{checkout.order_id}/refunds/REFUND_1", account=merchant)
        self.assertEqual(FeeAdjustment.objects.get().amount, Decimal("100.00"))
        self.assertEqual(self.invoice.balance, Decimal("100.00"))

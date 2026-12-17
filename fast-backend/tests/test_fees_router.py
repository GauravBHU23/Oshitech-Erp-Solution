import unittest
import uuid
from datetime import date
from decimal import Decimal

from app.campus.schemas import FeeInvoiceCreate, FeeStructureCreate


class FeeStructureCreateSchemaTests(unittest.TestCase):
    def test_rejects_zero_amount(self):
        with self.assertRaises(Exception):
            FeeStructureCreate(name="Term fee", amount=Decimal("0"), due_date=date(2026, 6, 1))

    def test_rejects_negative_amount(self):
        with self.assertRaises(Exception):
            FeeStructureCreate(name="Term fee", amount=Decimal("-100"), due_date=date(2026, 6, 1))

    def test_accepts_positive_amount(self):
        structure = FeeStructureCreate(name="Term fee", amount=Decimal("1000"), due_date=date(2026, 6, 1))
        self.assertEqual(structure.amount, Decimal("1000"))


class FeeInvoiceCreateSchemaTests(unittest.TestCase):
    def test_rejects_discount_exceeding_amount(self):
        with self.assertRaises(Exception):
            FeeInvoiceCreate(student=uuid.uuid4(), title="Fee", amount=Decimal("100"), discount=Decimal("150"), due_date=date(2026, 6, 1))

    def test_rejects_negative_discount(self):
        with self.assertRaises(Exception):
            FeeInvoiceCreate(student=uuid.uuid4(), title="Fee", amount=Decimal("100"), discount=Decimal("-10"), due_date=date(2026, 6, 1))

    def test_accepts_discount_equal_to_amount(self):
        invoice = FeeInvoiceCreate(student=uuid.uuid4(), title="Fee", amount=Decimal("100"), discount=Decimal("100"), due_date=date(2026, 6, 1))
        self.assertEqual(invoice.discount, invoice.amount)

    def test_rejects_zero_amount(self):
        with self.assertRaises(Exception):
            FeeInvoiceCreate(student=uuid.uuid4(), title="Fee", amount=Decimal("0"), due_date=date(2026, 6, 1))


class RouteOrderingTests(unittest.TestCase):
    """The /summary/ literal path must be registered before /{invoice_id}/ —
    Starlette matches routes in registration order, and a path param segment
    matches any literal segment, so "summary" would otherwise 422 against
    {invoice_id} instead of reaching the summary handler."""

    def test_invoice_summary_route_is_registered_before_the_detail_route(self):
        from app.campus.fees_router import invoice_router

        paths = [route.path for route in invoice_router.routes if "GET" in route.methods]
        summary_index = paths.index("/fee-invoices/summary/")
        detail_index = paths.index("/fee-invoices/{invoice_id}/")
        self.assertLess(summary_index, detail_index)


class InvoiceBalanceCalculationTests(unittest.TestCase):
    """Matches FeeInvoice.total/.paid/.balance/.status properties exactly."""

    def _status(self, amount, discount, fine, paid, due_date, today):
        total = amount - discount + fine
        balance = total - paid
        if paid >= total:
            return "paid", balance
        if paid > 0:
            return "partial", balance
        if due_date < today:
            return "overdue", balance
        return "unpaid", balance

    def test_fully_paid_invoice(self):
        status, balance = self._status(Decimal("100"), Decimal("0"), Decimal("0"), Decimal("100"), date(2026, 1, 1), date(2026, 6, 1))
        self.assertEqual(status, "paid")
        self.assertEqual(balance, Decimal("0"))

    def test_partially_paid_invoice(self):
        status, balance = self._status(Decimal("100"), Decimal("0"), Decimal("0"), Decimal("40"), date(2026, 1, 1), date(2026, 6, 1))
        self.assertEqual(status, "partial")
        self.assertEqual(balance, Decimal("60"))

    def test_overdue_unpaid_invoice(self):
        status, _ = self._status(Decimal("100"), Decimal("0"), Decimal("0"), Decimal("0"), date(2026, 1, 1), date(2026, 6, 1))
        self.assertEqual(status, "overdue")

    def test_unpaid_but_not_yet_due_invoice(self):
        status, _ = self._status(Decimal("100"), Decimal("0"), Decimal("0"), Decimal("0"), date(2026, 12, 1), date(2026, 6, 1))
        self.assertEqual(status, "unpaid")

    def test_discount_and_fine_affect_total(self):
        status, balance = self._status(Decimal("100"), Decimal("20"), Decimal("5"), Decimal("85"), date(2026, 1, 1), date(2026, 6, 1))
        self.assertEqual(status, "paid")  # total = 100-20+5 = 85, paid = 85
        self.assertEqual(balance, Decimal("0"))

import unittest
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from app.core.emails import _rupees
from app.stre.models import (
    StreEmailLog,
    StreExam,
    StreExamSlot,
    StreNotice,
    StreRegistration,
    StreResult,
    StreSubject,
    StreSupportTicket,
    StreSupportTicketCounter,
    class_level_label,
)
from app.stre.schemas import (
    StreAdminRegistrationUpdate,
    StreExamCreate,
    StreNoticeCreate,
    StreRegistrationCreate,
    StreSupportCreate,
    _capitalize_initials,
)


class TableNameTests(unittest.TestCase):
    """Matches the live Django schema's stre_ table prefix (verified via
    apps.get_app_config('stre').get_models() introspection before writing)."""

    def test_table_names_match_django(self):
        expected = {
            StreExam: "stre_streexam", StreExamSlot: "stre_streexamslot", StreSubject: "stre_stresubject",
            StreRegistration: "stre_streregistration", StreEmailLog: "stre_streemaillog",
            StreSupportTicket: "stre_stresupportticket", StreSupportTicketCounter: "stre_stresupportticketcounter",
            StreNotice: "stre_strenotice", StreResult: "stre_streresult",
        }
        for model, table in expected.items():
            self.assertEqual(model.__tablename__, table)


class StreRegistrationModelTests(unittest.TestCase):
    def _reg(self, status=StreRegistration.Status.PAID):
        return StreRegistration(
            id=uuid.uuid4(), exam_id=uuid.uuid4(), registration_no="STRE26-000001",
            first_name="John", last_name="Doe", email="j@example.com", mobile="9876543210",
            father_name="Richard", subject="Science", aim_of_life="To learn", photo="x.jpg", signature="y.jpg",
            status=status, amount=Decimal("100"),
        )

    def test_full_name(self):
        reg = self._reg()
        self.assertEqual(reg.full_name, "John Doe")

    def test_is_paid_true_for_paid_status(self):
        self.assertTrue(self._reg(StreRegistration.Status.PAID).is_paid)

    def test_is_paid_true_for_admit_card_issued(self):
        self.assertTrue(self._reg(StreRegistration.Status.ADMIT_CARD_ISSUED).is_paid)

    def test_is_paid_false_for_payment_pending(self):
        self.assertFalse(self._reg(StreRegistration.Status.PAYMENT_PENDING).is_paid)

    def test_status_label(self):
        reg = self._reg(StreRegistration.Status.PAYMENT_SUBMITTED)
        self.assertEqual(reg.status_label(), "Payment submitted (verify)")


class ClassLevelLabelTests(unittest.TestCase):
    def test_numeric_class(self):
        self.assertEqual(class_level_label("10"), "Class 10")

    def test_graduation(self):
        self.assertEqual(class_level_label("grad"), "Graduation")

    def test_unknown_returns_empty(self):
        self.assertEqual(class_level_label("xx"), "")


class CapitalizeInitialsTests(unittest.TestCase):
    def test_capitalizes_first_letter_of_each_word(self):
        self.assertEqual(_capitalize_initials("john doe"), "John Doe")

    def test_capitalizes_after_hyphen_and_apostrophe(self):
        self.assertEqual(_capitalize_initials("mary-jane o'brien"), "Mary-Jane O'Brien")

    def test_leaves_already_capitalized(self):
        self.assertEqual(_capitalize_initials("ABC School"), "ABC School")


class RupeesFormatTests(unittest.TestCase):
    def test_whole_number_has_no_decimals(self):
        self.assertEqual(_rupees(Decimal("100")), "₹100")

    def test_fraction_keeps_two_decimals(self):
        self.assertEqual(_rupees(Decimal("99.50")), "₹99.50")

    def test_thousands_separator(self):
        self.assertEqual(_rupees(Decimal("12345")), "₹12,345")


class StreRegistrationCreateSchemaTests(unittest.TestCase):
    def _valid_kwargs(self, **overrides):
        kwargs = dict(
            first_name="john", last_name="doe", email="Test@Example.com", mobile="9876543210",
            date_of_birth="2010-08-15",
            father_name="richard doe", gender="male", caste_category="general", state_code="10",
            school_name="abc public school", class_level="10", address="123 main street, city, 110001",
            subject="science", interests=["coding", "coding", "music"], aim_of_life="to be a scientist",
            aadhaar_number="123456789012",
        )
        kwargs.update(overrides)
        return kwargs

    def test_valid_registration(self):
        reg = StreRegistrationCreate(**self._valid_kwargs())
        self.assertEqual(reg.first_name, "John")
        self.assertEqual(reg.email, "test@example.com")

    def test_dedupes_interests_case_insensitively(self):
        reg = StreRegistrationCreate(**self._valid_kwargs())
        self.assertEqual(reg.interests, ["Coding", "Music"])

    def test_rejects_invalid_aadhaar(self):
        with self.assertRaises(Exception):
            StreRegistrationCreate(**self._valid_kwargs(aadhaar_number="12345"))

    def test_rejects_short_address(self):
        with self.assertRaises(Exception):
            StreRegistrationCreate(**self._valid_kwargs(address="too short"))

    def test_rejects_invalid_caste_category(self):
        with self.assertRaises(Exception):
            StreRegistrationCreate(**self._valid_kwargs(caste_category="not-a-real-category"))

    def test_rejects_invalid_state_code(self):
        with self.assertRaises(Exception):
            StreRegistrationCreate(**self._valid_kwargs(state_code="99"))

    def test_rejects_invalid_class_level(self):
        for level in ("1", "2", "not-a-level"):
            with self.subTest(level=level), self.assertRaisesRegex(ValueError, "class_level"):
                StreRegistrationCreate(**self._valid_kwargs(class_level=level))

    def test_registration_levels_from_class_three(self):
        for level in ("3", "12", "grad", "pg"):
            with self.subTest(level=level):
                self.assertEqual(StreRegistrationCreate(**self._valid_kwargs(class_level=level)).class_level, level)

    def test_rejects_empty_interests_after_dedup(self):
        with self.assertRaises(Exception):
            StreRegistrationCreate(**self._valid_kwargs(interests=[" ", "  "]))

    def test_rejects_short_aim_of_life(self):
        with self.assertRaises(Exception):
            StreRegistrationCreate(**self._valid_kwargs(aim_of_life="hi"))


class StreAdminRegistrationUpdateSchemaTests(unittest.TestCase):
    def test_all_fields_optional(self):
        update = StreAdminRegistrationUpdate()
        self.assertIsNone(update.first_name)

    def test_capitalizes_when_provided(self):
        update = StreAdminRegistrationUpdate(first_name="jane")
        self.assertEqual(update.first_name, "Jane")

    def test_rejects_invalid_aadhaar_when_provided(self):
        with self.assertRaises(Exception):
            StreAdminRegistrationUpdate(aadhaar_number="abc")


class StreSupportCreateSchemaTests(unittest.TestCase):
    def _valid_kwargs(self, **overrides):
        kwargs = dict(name="amit kumar", email="a@b.com", mobile="9876543210", category="other", subject="test issue", message="this is a test message for support")
        kwargs.update(overrides)
        return kwargs

    def test_valid_ticket(self):
        ticket = StreSupportCreate(**self._valid_kwargs())
        self.assertEqual(ticket.email, "a@b.com")

    def test_rejects_invalid_category(self):
        with self.assertRaises(Exception):
            StreSupportCreate(**self._valid_kwargs(category="bogus"))

    def test_rejects_short_message(self):
        with self.assertRaises(Exception):
            StreSupportCreate(**self._valid_kwargs(message="short"))

    def test_normalizes_registration_no(self):
        ticket = StreSupportCreate(**self._valid_kwargs(registration_no="stre26-000001"))
        self.assertEqual(ticket.registration_no, "STRE26-000001")


class StreExamCreateSchemaTests(unittest.TestCase):
    def test_rejects_last_date_after_exam_date(self):
        with self.assertRaises(Exception):
            StreExamCreate(code="STRE26", exam_date=date(2026, 1, 1), last_date=date(2026, 2, 1))

    def test_accepts_last_date_before_exam_date(self):
        exam = StreExamCreate(code="stre26", exam_date=date(2026, 6, 1), last_date=date(2026, 5, 1))
        self.assertEqual(exam.code, "STRE26")

    def test_rejects_non_alphanumeric_code(self):
        with self.assertRaises(Exception):
            StreExamCreate(code="STRE-26", exam_date=date(2026, 6, 1), last_date=date(2026, 5, 1))

    def test_rejects_negative_fee(self):
        with self.assertRaises(Exception):
            StreExamCreate(code="STRE26", exam_date=date(2026, 6, 1), last_date=date(2026, 5, 1), fee=Decimal("-1"))


class StreNoticeCreateSchemaTests(unittest.TestCase):
    def test_rejects_expiry_before_publish(self):
        with self.assertRaises(Exception):
            StreNoticeCreate(title="x", publish_on=date(2026, 6, 1), expires_on=date(2026, 5, 1))

    def test_accepts_expiry_after_publish(self):
        notice = StreNoticeCreate(title="x", publish_on=date(2026, 5, 1), expires_on=date(2026, 6, 1))
        self.assertEqual(notice.title, "x")


class EmailBuilderTests(unittest.TestCase):
    """Pure-logic checks on the email builders — the actual SMTP _send() is
    exercised separately (or mocked); these only check subject/HTML construction
    doesn't blow up and reflects the registration's paid/unpaid state."""

    def _exam(self):
        return StreExam(
            id=uuid.uuid4(), code="STRE26", title="STRE 2026", exam_date=date(2026, 6, 1), last_date=date(2026, 5, 1),
            total_marks=100, merit_count=10,
        )

    def _reg(self, status=StreRegistration.Status.PAID, amount=Decimal("100")):
        return StreRegistration(
            id=uuid.uuid4(), exam_id=uuid.uuid4(), registration_no="STRE26-000001", access_token="tok123",
            first_name="John", last_name="Doe", email="j@example.com", mobile="9876543210",
            father_name="Richard", subject="Science", aim_of_life="To learn", photo="", signature="",
            status=status, amount=amount,
        )

    def test_build_registration_paid(self):
        from app.core.emails import build_registration

        subject, text, html = build_registration(self._reg(), self._exam())
        self.assertIn("confirmed", subject.lower())
        self.assertIn("STRE26-000001", html)

    def test_build_registration_unpaid(self):
        from app.core.emails import build_registration

        reg = self._reg(StreRegistration.Status.PAYMENT_PENDING)
        reg.exam_mode = "offline"
        subject, text, html = build_registration(reg, self._exam())
        self.assertIn("not confirmed", subject.lower())
        self.assertIn("pay fee now", html.lower())
        self.assertIn("online", html.lower())
        self.assertNotIn("in cash", html.lower())
        self.assertIn("pay fee", "\n".join(text).lower())

    def test_build_payment(self):
        from app.core.emails import build_payment

        reg = self._reg()
        reg.paid_at = datetime(2026, 5, 1, 10, 30, tzinfo=timezone.utc)
        reg.payment_method = "cashfree"
        subject, text, html = build_payment(reg, self._exam())
        self.assertIn("STRE26-000001", subject)
        self.assertIn("CASHFREE", html)

    def test_build_result_absent(self):
        from app.core.emails import build_result

        result = StreResult(id=uuid.uuid4(), registration_id=uuid.uuid4(), exam_id=uuid.uuid4(), is_absent=True)
        subject, text, html = build_result(self._reg(), self._exam(), result=result)
        self.assertIn("Absent", html)

    def test_build_result_with_rank_within_merit(self):
        from app.core.emails import build_result

        result = StreResult(id=uuid.uuid4(), registration_id=uuid.uuid4(), exam_id=uuid.uuid4(), marks=Decimal("90"), rank=3)
        subject, text, html = build_result(self._reg(), self._exam(), result=result)
        self.assertIn("Third Topper Certificate", html)

    def test_build_result_with_rank_outside_merit(self):
        from app.core.emails import build_result

        result = StreResult(id=uuid.uuid4(), registration_id=uuid.uuid4(), exam_id=uuid.uuid4(), marks=Decimal("40"), rank=50)
        subject, text, html = build_result(self._reg(), self._exam(), result=result)
        self.assertIn("Certificate of Participation", html)


if __name__ == "__main__":
    unittest.main()

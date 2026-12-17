import unittest
import uuid
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.students.router import _is_card_valid
from app.students.schemas import StudentCreate
from app.students.service import _new_card_code, issue_id_card


def _card(**overrides):
    defaults = dict(is_revoked=False, valid_until=date.today() + timedelta(days=30))
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


class IsCardValidTests(unittest.TestCase):
    def test_valid_when_not_revoked_holder_exists_and_not_expired(self):
        self.assertTrue(_is_card_valid(_card(), holder_exists=True))

    def test_invalid_when_revoked(self):
        self.assertFalse(_is_card_valid(_card(is_revoked=True), holder_exists=True))

    def test_invalid_when_holder_does_not_exist(self):
        self.assertFalse(_is_card_valid(_card(), holder_exists=False))

    def test_invalid_when_expired(self):
        self.assertFalse(_is_card_valid(_card(valid_until=date.today() - timedelta(days=1)), holder_exists=True))

    def test_valid_on_expiry_day_itself(self):
        self.assertTrue(_is_card_valid(_card(valid_until=date.today()), holder_exists=True))


class NewCardCodeTests(unittest.TestCase):
    def test_code_is_twelve_uppercase_hex_chars(self):
        code = _new_card_code()
        self.assertEqual(len(code), 12)
        self.assertEqual(code, code.upper())
        int(code, 16)


class IssueIdCardTests(unittest.IsolatedAsyncioTestCase):
    async def test_idempotent_returns_existing_card_without_creating_a_new_one(self):
        existing_card = MagicMock()
        db = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = existing_card
        db.execute.return_value = result

        returned = await issue_id_card(db, school_id=uuid.uuid4(), student_id=uuid.uuid4())

        self.assertIs(returned, existing_card)
        db.add.assert_not_called()

    async def test_creates_a_new_card_when_none_exists(self):
        db = AsyncMock()
        db.add = MagicMock()  # synchronous on the real AsyncSession; avoid an un-awaited coroutine warning
        lookup_result = MagicMock()
        lookup_result.scalar_one_or_none.return_value = None
        year_result = MagicMock()
        year_result.scalars.return_value.first.return_value = None  # no current academic year -> fallback window
        db.execute.side_effect = [lookup_result, year_result]

        school_id = uuid.uuid4()
        student_id = uuid.uuid4()
        card = await issue_id_card(db, school_id=school_id, student_id=student_id)

        db.add.assert_called_once()
        added = db.add.call_args.args[0]
        self.assertEqual(added.holder_type, "student")
        self.assertEqual(added.student_id, student_id)
        self.assertEqual(added.school_id, school_id)
        self.assertFalse(added.is_revoked)


class StudentCreateSchemaTests(unittest.TestCase):
    def _base_kwargs(self, **overrides):
        kwargs = dict(
            email="a@example.com", first_name="A", password="x", admission_no="A1",
            father_name="Ramesh Kumar", mother_name="Sita Devi", guardian_phone="9876543210",
        )
        kwargs.update(overrides)
        return kwargs

    def test_requires_father_name(self):
        with self.assertRaises(Exception):
            StudentCreate(**self._base_kwargs(father_name=""))

    def test_requires_mother_name(self):
        with self.assertRaises(Exception):
            StudentCreate(**self._base_kwargs(mother_name="  "))

    def test_normalizes_guardian_phone(self):
        student = StudentCreate(**self._base_kwargs(guardian_phone="+91 98765-43210"))
        self.assertEqual(student.guardian_phone, "9876543210")

    def test_accepts_valid_student(self):
        student = StudentCreate(**self._base_kwargs())
        self.assertEqual(student.admission_no, "A1")

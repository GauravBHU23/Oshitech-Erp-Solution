import unittest
import uuid
from datetime import date, time

from app.exams.schemas import ExamCreate, ExamScheduleCreate
from app.core.errors import ApiError


class ExamCreateSchemaTests(unittest.TestCase):
    def test_rejects_end_date_before_start_date(self):
        with self.assertRaises(Exception):
            ExamCreate(
                name="Midterm", course=uuid.uuid4(), academic_year=uuid.uuid4(),
                start_date=date(2026, 6, 10), end_date=date(2026, 6, 1),
            )

    def test_accepts_equal_start_and_end_date(self):
        exam = ExamCreate(
            name="Midterm", course=uuid.uuid4(), academic_year=uuid.uuid4(),
            start_date=date(2026, 6, 10), end_date=date(2026, 6, 10),
        )
        self.assertEqual(exam.start_date, exam.end_date)


class ExamScheduleCreateSchemaTests(unittest.TestCase):
    def _base_kwargs(self, **overrides):
        kwargs = dict(
            exam=uuid.uuid4(), subject=uuid.uuid4(), date=date(2026, 6, 10),
            start_time=time(9, 0), end_time=time(11, 0), max_marks=100, pass_marks=33,
        )
        kwargs.update(overrides)
        return kwargs

    def test_rejects_pass_marks_above_max_marks(self):
        with self.assertRaises(Exception):
            ExamScheduleCreate(**self._base_kwargs(max_marks=50, pass_marks=60))

    def test_rejects_end_time_not_after_start_time(self):
        with self.assertRaises(Exception):
            ExamScheduleCreate(**self._base_kwargs(start_time=time(11, 0), end_time=time(11, 0)))

    def test_accepts_valid_schedule(self):
        schedule = ExamScheduleCreate(**self._base_kwargs())
        self.assertEqual(schedule.max_marks, 100)


class ExamCodeGenerationTests(unittest.TestCase):
    def test_new_code_is_twelve_uppercase_hex_chars(self):
        from app.exams.models import _new_code

        code = _new_code()
        self.assertEqual(len(code), 12)
        self.assertEqual(code, code.upper())
        int(code, 16)  # must be valid hex


class ApiErrorShapeTests(unittest.TestCase):
    """Sanity check that exams/router.py's ApiError calls carry the DRF-shaped
    payload the frontend's error handling expects (see core/errors.py)."""

    def test_field_error_is_a_list_under_the_field_name(self):
        error = ApiError(400, {"marks_obtained": ["Enter the marks or mark the student as absent."]})
        self.assertEqual(error.status_code, 400)
        self.assertIn("marks_obtained", error.errors)
        self.assertIsInstance(error.errors["marks_obtained"], list)

    def test_plain_string_error_is_wrapped_in_detail(self):
        error = ApiError(400, "Results are locked.")
        self.assertEqual(error.errors, {"detail": "Results are locked."})

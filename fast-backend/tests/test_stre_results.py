"""Tests for app/stre/results.py (pure logic) and app/stre/results_router.py
(route registration) — Phase 4: STRE results."""
import unittest
from decimal import Decimal


class ParseMarksTests(unittest.TestCase):
    def test_empty_string_is_not_entered(self):
        from app.stre.results import _parse_marks

        marks, absent, error = _parse_marks("", 100)
        self.assertIsNone(marks)
        self.assertFalse(absent)
        self.assertIsNone(error)

    def test_none_is_not_entered(self):
        from app.stre.results import _parse_marks

        marks, absent, error = _parse_marks(None, 100)
        self.assertIsNone(marks)
        self.assertFalse(absent)
        self.assertIsNone(error)

    def test_absent_words_are_recognized(self):
        from app.stre.results import _parse_marks

        for word in ("AB", "ab", "Absent", "A", "abs"):
            marks, absent, error = _parse_marks(word, 100)
            self.assertIsNone(marks, word)
            self.assertTrue(absent, word)
            self.assertIsNone(error, word)

    def test_valid_marks_are_quantized_to_two_decimals(self):
        from app.stre.results import _parse_marks

        marks, absent, error = _parse_marks("78.5", 100)
        self.assertEqual(marks, Decimal("78.50"))
        self.assertFalse(absent)
        self.assertIsNone(error)

    def test_negative_marks_are_rejected(self):
        from app.stre.results import _parse_marks

        marks, absent, error = _parse_marks("-5", 100)
        self.assertIsNone(marks)
        self.assertFalse(absent)
        self.assertIn("between 0 and 100", error)

    def test_marks_over_total_are_rejected(self):
        from app.stre.results import _parse_marks

        marks, absent, error = _parse_marks("150", 100)
        self.assertIsNone(marks)
        self.assertIsNotNone(error)

    def test_non_numeric_text_is_rejected(self):
        from app.stre.results import _parse_marks

        marks, absent, error = _parse_marks("not-a-number", 100)
        self.assertIsNone(marks)
        self.assertFalse(absent)
        self.assertIn("number", error)

    def test_marks_at_exact_total_are_accepted(self):
        from app.stre.results import _parse_marks

        marks, absent, error = _parse_marks("100", 100)
        self.assertEqual(marks, Decimal("100.00"))
        self.assertIsNone(error)


class NormalizeHeaderTests(unittest.TestCase):
    def test_strips_non_alpha_and_lowercases(self):
        from app.stre.results import normalize_header

        self.assertEqual(normalize_header("Roll No."), "rollno")
        self.assertEqual(normalize_header("ROLL_NUMBER"), "rollnumber")
        self.assertEqual(normalize_header("Marks (out of 100)"), "marksoutof")
        self.assertEqual(normalize_header(None), "")
        self.assertEqual(normalize_header(123), "")


class ResultModelMethodTests(unittest.TestCase):
    """StreResult.percentage()/award() take `exam` as a parameter (no ORM
    relationship on this model, matching every other model in this codebase)."""

    def _exam(self, total_marks=100, merit_count=10):
        from app.stre.models import StreExam

        return StreExam(total_marks=total_marks, merit_count=merit_count)

    def test_percentage_none_when_marks_missing(self):
        from app.stre.models import StreResult

        result = StreResult(marks=None, is_absent=False)
        self.assertIsNone(result.percentage(self._exam()))

    def test_percentage_rounds_to_two_decimals(self):
        from app.stre.models import StreResult

        result = StreResult(marks=Decimal("78.00"), is_absent=False)
        self.assertEqual(result.percentage(self._exam(total_marks=100)), 78.0)
        result2 = StreResult(marks=Decimal("33.00"), is_absent=False)
        self.assertEqual(result2.percentage(self._exam(total_marks=70)), round(33 * 100 / 70, 2))

    def test_award_empty_when_absent(self):
        from app.stre.models import StreResult

        result = StreResult(marks=None, is_absent=True, rank=1)
        self.assertEqual(result.award(self._exam()), "")

    def test_award_empty_when_marks_missing(self):
        from app.stre.models import StreResult

        result = StreResult(marks=None, is_absent=False, rank=None)
        self.assertEqual(result.award(self._exam()), "")

    def test_award_merit_within_merit_count(self):
        from app.stre.models import StreResult

        result = StreResult(marks=Decimal("95.00"), is_absent=False, rank=5)
        self.assertEqual(result.award(self._exam(merit_count=10)), "Certificate of Merit")

    def test_award_participation_outside_merit_count(self):
        from app.stre.models import StreResult

        result = StreResult(marks=Decimal("40.00"), is_absent=False, rank=50)
        self.assertEqual(result.award(self._exam(merit_count=10)), "Certificate of Participation")


class RouteRegistrationTests(unittest.TestCase):
    def test_expected_paths_are_registered(self):
        from app.stre.results_router import router

        paths = {r.path for r in router.routes}
        expected = {
            "/admin/results/", "/admin/results/save/", "/admin/results/upload/",
            "/admin/results/template/", "/admin/results/publish/", "/admin/results/export/",
            "/result/", "/certificate/verify/{code}/",
        }
        self.assertEqual(paths, expected)

    def test_mounted_under_stre_prefix_in_app(self):
        from app.main import app
        from app.stre.results_router import router as stre_results_router

        wrapper_routers = [w.original_router for w in app.routes if getattr(w, "original_router", None) is not None]
        self.assertIn(stre_results_router, wrapper_routers)


if __name__ == "__main__":
    unittest.main()

import unittest
from unittest.mock import AsyncMock, MagicMock

from app.core.errors import ApiError
from app.students.promotion import LEVELS, _as_bool, run_promotion


class AsBoolTests(unittest.TestCase):
    def test_defaults_when_blank(self):
        self.assertTrue(_as_bool(None, True))
        self.assertTrue(_as_bool("", True))
        self.assertFalse(_as_bool(None, False))

    def test_truthy_strings(self):
        for value in ("1", "true", "yes", "on", "TRUE", "On"):
            self.assertTrue(_as_bool(value, False))

    def test_falsy_strings(self):
        for value in ("0", "false", "no", "off"):
            self.assertFalse(_as_bool(value, True))


class RunPromotionValidationTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_invalid_class_level(self):
        db = AsyncMock()
        with self.assertRaises(ApiError) as raised:
            await run_promotion(db, school_id="s", performed_by_id="u", data={"from_class_level": "13"})
        self.assertEqual(raised.exception.status_code, 400)
        self.assertIn("from_class_level", raised.exception.errors)

    async def test_rejects_missing_target_year(self):
        db = AsyncMock()
        with self.assertRaises(ApiError) as raised:
            await run_promotion(db, school_id="s", performed_by_id="u", data={"from_class_level": "5"})
        self.assertIn("target_year", raised.exception.errors)

    async def test_rejects_promoting_class_12(self):
        db = AsyncMock()
        year = MagicMock(id="year-1")
        year_result = MagicMock()
        year_result.scalar_one_or_none.return_value = year
        db.execute.return_value = year_result

        data = {
            "from_class_level": "12", "target_year": "00000000-0000-0000-0000-000000000001",
            "decisions": [{"student": "00000000-0000-0000-0000-000000000002", "action": "promote"}],
        }
        with self.assertRaises(ApiError) as raised:
            await run_promotion(db, school_id="s", performed_by_id="u", data=data)
        self.assertIn("decisions", raised.exception.errors)
        self.assertIn("Class 12", str(raised.exception.errors))

    async def test_rejects_empty_decisions(self):
        db = AsyncMock()
        year = MagicMock(id="year-1")
        year_result = MagicMock()
        year_result.scalar_one_or_none.return_value = year
        db.execute.return_value = year_result

        with self.assertRaises(ApiError) as raised:
            await run_promotion(db, school_id="s", performed_by_id="u", data={"from_class_level": "5", "target_year": "00000000-0000-0000-0000-000000000001", "decisions": []})
        self.assertIn("decisions", raised.exception.errors)

    async def test_rejects_decision_with_unknown_action(self):
        db = AsyncMock()
        year = MagicMock(id="year-1")
        year_result = MagicMock()
        year_result.scalar_one_or_none.return_value = year
        db.execute.return_value = year_result

        data = {
            "from_class_level": "5", "target_year": "00000000-0000-0000-0000-000000000001",
            "decisions": [{"student": "00000000-0000-0000-0000-000000000002", "action": "graduate"}],
        }
        with self.assertRaises(ApiError) as raised:
            await run_promotion(db, school_id="s", performed_by_id="u", data=data)
        self.assertIn("decisions", raised.exception.errors)


class LevelsTests(unittest.TestCase):
    def test_levels_are_1_through_12_as_strings(self):
        self.assertEqual(LEVELS, [str(n) for n in range(1, 13)])
        self.assertIn("1", LEVELS)
        self.assertIn("12", LEVELS)
        self.assertNotIn("13", LEVELS)

import datetime
from zoneinfo import ZoneInfo

from django.test import SimpleTestCase

from apps.stre.exam_engine import exam_readiness
from apps.stre.models import StreExam

IST = ZoneInfo("Asia/Kolkata")


def _exam(**kw):
    data = dict(code="STRE", title="STRE", exam_date=datetime.date(2027, 1, 23),
                online_window_start=datetime.time(10), online_window_end=datetime.time(12), online_exam_open=True)
    data.update(kw)
    return StreExam(**data)


class ExamReadinessTests(SimpleTestCase):
    def test_wrong_date_and_closed_window_are_reported(self):
        r = exam_readiness(_exam(), now=datetime.datetime(2026, 12, 23, 15, 10, tzinfo=IST))
        self.assertFalse(r["can_start"])
        self.assertEqual({c["key"]: c["ok"] for c in r["checks"]},
                         {"window_set": True, "opened": True, "date": False, "in_window": False})

    def test_ready_inside_window_on_exam_date(self):
        r = exam_readiness(_exam(), now=datetime.datetime(2027, 1, 23, 10, 30, tzinfo=IST))
        self.assertTrue(r["can_start"])

    def test_missing_window_and_closed_exam_block_start(self):
        r = exam_readiness(_exam(online_window_start=None, online_exam_open=False),
                           now=datetime.datetime(2027, 1, 23, 10, 30, tzinfo=IST))
        self.assertFalse(r["can_start"])
        self.assertFalse(next(c for c in r["checks"] if c["key"] == "window_set")["ok"])

    def test_future_exam_is_upcoming_not_an_error(self):
        r = exam_readiness(_exam(), now=datetime.datetime(2026, 12, 23, 15, 10, tzinfo=IST))
        self.assertEqual(r["stage"], "upcoming")
        self.assertTrue(all(c["waiting"] for c in r["checks"] if not c["ok"]))

    def test_stages_ready_over_blocked(self):
        self.assertEqual(exam_readiness(_exam(), now=datetime.datetime(2027, 1, 23, 10, 30, tzinfo=IST))["stage"], "ready")
        self.assertEqual(exam_readiness(_exam(), now=datetime.datetime(2027, 1, 23, 13, 0, tzinfo=IST))["stage"], "over")
        self.assertEqual(exam_readiness(_exam(online_exam_open=False), now=datetime.datetime(2026, 12, 23, 15, 10, tzinfo=IST))["stage"], "blocked")

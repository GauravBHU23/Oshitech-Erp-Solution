from datetime import date, datetime, time
from types import SimpleNamespace

from app.stre.exam_engine import IST, exam_readiness


def _exam(**kw):
    base = dict(id="e1", code="STRE", title="STRE", exam_date=date(2027, 1, 23),
                online_window_start=time(10), online_window_end=time(12), online_exam_open=True)
    base.update(kw)
    return SimpleNamespace(**base)


def test_wrong_date_and_closed_window_are_reported():
    r = exam_readiness(_exam(), now=datetime(2026, 12, 23, 15, 10, tzinfo=IST))
    status = {c["key"]: c["ok"] for c in r["checks"]}
    assert r["can_start"] is False
    assert status == {"window_set": True, "opened": True, "date": False, "in_window": False}


def test_ready_inside_window_on_exam_date():
    r = exam_readiness(_exam(), now=datetime(2027, 1, 23, 10, 30, tzinfo=IST))
    assert r["can_start"] is True


def test_not_opened_blocks_start():
    r = exam_readiness(_exam(online_exam_open=False), now=datetime(2027, 1, 23, 10, 30, tzinfo=IST))
    assert r["can_start"] is False


def test_stages_match_django():
    assert exam_readiness(_exam(), now=datetime(2026, 12, 23, 15, 10, tzinfo=IST))["stage"] == "upcoming"
    assert exam_readiness(_exam(), now=datetime(2027, 1, 23, 10, 30, tzinfo=IST))["stage"] == "ready"
    assert exam_readiness(_exam(), now=datetime(2027, 1, 23, 13, 0, tzinfo=IST))["stage"] == "over"
    assert exam_readiness(_exam(online_exam_open=False), now=datetime(2026, 12, 23, 15, 10, tzinfo=IST))["stage"] == "blocked"

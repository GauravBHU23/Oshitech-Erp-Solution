"""One place for exam dates: notices can say {exam_date}, {last_date}, {exam_time}, {fee},
{exam_title} or {reporting_time} and get the exam's current values, so changing the date in
the exam settings changes it everywhere. Kept free of Django imports so FastAPI reuses it as-is."""

import datetime
from decimal import Decimal

PLACEHOLDERS = ("exam_date", "last_date", "exam_time", "reporting_time", "fee", "exam_title")


def _date(value):
    return f"{value.day} {value:%B %Y}" if value else ""


def _time(value):
    if not value:
        return ""
    return value.strftime("%I:%M %p").lstrip("0")


def window_label(start, end):
    """10:00 AM – 12:00 PM, from the online window times."""
    return f"{_time(start)} – {_time(end)}" if start and end else ""


def exam_values(exam):
    if exam is None:
        return {}
    note = (getattr(exam, "exam_date_note", "") or "").strip()
    fee = exam.fee if isinstance(exam.fee, Decimal) else Decimal(str(exam.fee or 0))
    return {
        "exam_date": f"{_date(exam.exam_date)} ({note})" if note and exam.exam_date else _date(exam.exam_date),
        "last_date": _date(exam.last_date),
        "exam_time": window_label(exam.online_window_start, exam.online_window_end) or (exam.exam_time or ""),
        "reporting_time": _time(exam.reporting_time),
        "fee": f"₹{fee.normalize():f}" if fee else "Free",
        "exam_title": exam.title or "",
    }


def fill(text, values):
    if not text or not values:
        return text
    for key in PLACEHOLDERS:
        text = text.replace("{" + key + "}", values.get(key, ""))
    return text

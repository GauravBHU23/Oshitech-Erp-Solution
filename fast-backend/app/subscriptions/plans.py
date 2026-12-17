"""Direct port of backend/apps/subscriptions/plans.py — plan catalog and
term-end date math must stay byte-for-byte identical (same amounts, same
module sets, same calendar rollover logic)."""
import calendar
from datetime import datetime
from decimal import Decimal

PLAN_CATALOG = {
    "basic": {
        "name": "Basic",
        "amount": Decimal("399.00"),
        "interval": 1,
        "interval_type": "MONTH",
        "term_label": "1 month",
        "modules": {"core", "people", "academics", "attendance", "notices", "timetable", "homework"},
    },
    "standard": {
        "name": "Standard",
        "amount": Decimal("999.00"),
        "interval": 3,
        "interval_type": "MONTH",
        "term_label": "3 months",
        "modules": {"core", "people", "academics", "attendance", "notices", "timetable", "homework", "exams", "fees", "library", "id_cards", "imports", "promotion"},
    },
    "premium": {
        "name": "Premium",
        "amount": Decimal("2999.00"),
        "interval": 1,
        "interval_type": "YEAR",
        "term_label": "1 year",
        "modules": {"core", "people", "academics", "attendance", "notices", "timetable", "homework", "exams", "fees", "library", "id_cards", "imports", "promotion", "analytics"},
    },
}


def plan_details(code: str) -> dict:
    try:
        return PLAN_CATALOG[code]
    except KeyError as exc:
        raise ValueError("Unknown subscription plan.") from exc


def term_end(start: datetime, code: str) -> datetime:
    plan = plan_details(code)
    if plan["interval_type"] == "YEAR":
        year, month = start.year + plan["interval"], start.month
    else:
        absolute_month = start.year * 12 + (start.month - 1) + plan["interval"]
        year, month = divmod(absolute_month, 12)
        month += 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return start.replace(year=year, month=month, day=day)


def public_catalog() -> list[dict]:
    return [
        {"code": code, "name": data["name"], "amount": str(data["amount"]), "term": data["term_label"], "modules": sorted(data["modules"])}
        for code, data in PLAN_CATALOG.items()
    ]

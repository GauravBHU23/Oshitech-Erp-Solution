"""Port of backend/apps/accounts/management/commands/registration_report.py —
export a CSV report of all registration requests (students/teachers), with
role/status counts printed to the terminal.

Run: ./venv/Scripts/python.exe scripts/registration_report.py
Optional: --school <school-id>"""
import argparse
import asyncio
import csv
import sys
import uuid
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.accounts.models import RegistrationRequest, User
from app.db.base import async_session_maker
from app.schools.models import School

ROLE_LABELS = {"student": "Student", "teacher": "Teacher"}
STATUS_LABELS = {"pending": "Pending", "approved": "Approved", "rejected": "Rejected"}


async def main(school_id: str | None) -> None:
    async with async_session_maker() as db:
        stmt = select(RegistrationRequest).order_by(RegistrationRequest.created_at.desc())
        if school_id:
            stmt = stmt.where(RegistrationRequest.school_id == uuid.UUID(school_id))
        requests = (await db.execute(stmt)).scalars().all()

        school_ids = {r.school_id for r in requests}
        reviewer_ids = {r.reviewed_by_id for r in requests if r.reviewed_by_id}
        schools = {s.id: s for s in (await db.execute(select(School).where(School.id.in_(school_ids)))).scalars().all()}
        reviewers = {u.id: u for u in (await db.execute(select(User).where(User.id.in_(reviewer_ids)))).scalars().all()}

        total = len(requests)
        role_counts = Counter(r.role for r in requests)
        status_counts = Counter(r.status for r in requests)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"registrations_report_{timestamp}.csv"

        with open(filename, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Registered on", "Role", "Status", "First name", "Last name", "Email", "Phone",
                "School", "Reviewed by", "Reviewed at",
            ])
            for r in requests:
                school = schools.get(r.school_id)
                reviewer = reviewers.get(r.reviewed_by_id)
                writer.writerow([
                    r.created_at.strftime("%Y-%m-%d %H:%M"),
                    ROLE_LABELS.get(r.role, r.role),
                    STATUS_LABELS.get(r.status, r.status),
                    r.first_name,
                    r.last_name,
                    r.email,
                    r.phone,
                    school.name if school else "",
                    (f"{reviewer.first_name} {reviewer.last_name}".strip() or reviewer.email) if reviewer else "",
                    r.reviewed_at.strftime("%Y-%m-%d %H:%M") if r.reviewed_at else "",
                ])

        print("=" * 50)
        print("REGISTRATION REPORT")
        print("=" * 50)
        print(f"Total registrations: {total}")
        print()
        print("By role:")
        for role, count in role_counts.most_common():
            print(f"  {ROLE_LABELS.get(role, role)}: {count}")
        print()
        print("By status:")
        for status, count in status_counts.most_common():
            print(f"  {STATUS_LABELS.get(status, status)}: {count}")
        print()
        print(f"CSV saved: {filename}")
        print("=" * 50)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export a CSV report of all registration requests (students/teachers), with role/status counts.")
    parser.add_argument("--school", help="Only report registrations for this school ID", default=None)
    args = parser.parse_args()
    asyncio.run(main(args.school))

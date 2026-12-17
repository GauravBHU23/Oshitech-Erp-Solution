"""Port of backend/apps/core/management/commands/purge_old_audit_logs.py — safely
review or purge audit logs older than a retention period.

Run: ./venv/Scripts/python.exe scripts/purge_old_audit_logs.py
Optional: --days 365 --execute (default is a 730-day dry run; pass --execute to delete)."""
import argparse
import asyncio
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import delete, func, select

from app.core.models import AuditLog
from app.db.base import async_session_maker


async def main(days: int, execute: bool) -> None:
    if days < 90:
        print(f"Audit retention cannot be shorter than 90 days (got {days}).", file=sys.stderr)
        sys.exit(1)

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    async with async_session_maker() as db:
        count = await db.scalar(select(func.count(AuditLog.id)).where(AuditLog.created_at < cutoff))
        if not execute:
            print(f"Dry run: {count} audit logs older than {days} days would be removed.")
            return
        result = await db.execute(delete(AuditLog).where(AuditLog.created_at < cutoff))
        await db.commit()
        print(f"Deleted {result.rowcount} old audit records.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Safely review or purge audit logs older than a retention period.")
    parser.add_argument("--days", type=int, default=730)
    parser.add_argument("--execute", action="store_true", help="Actually delete records; default is dry-run.")
    args = parser.parse_args()
    asyncio.run(main(args.days, args.execute))

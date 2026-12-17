"""Port of backend/apps/stre/management/commands/stre_sync_payments.py — confirm
STRE registrations that are paid on Cashfree but still pending here.

Intended for cron, same as Django's version: */5 * * * *
Run: ./venv/Scripts/python.exe scripts/stre_sync_payments.py

Calls the same auto_sync_payments() worker the FastAPI app already triggers inline
on specific request paths (app/stre/public_router.py) — this script exists so the
sync also runs proactively on a schedule, not only when a user/admin request happens
to land on one of those paths. The worker is debounced to at most once per 120s via
a Redis lock (shared with the inline callers), so an overlapping cron tick is a no-op,
not a double-run."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.base import async_session_maker
from app.stre import payments
from app.stre.public_router import auto_sync_payments


async def main() -> None:
    if not payments.cashfree_enabled():
        print("Cashfree is not configured.")
        return
    async with async_session_maker() as db:
        await auto_sync_payments(db)
        await db.commit()
    print("STRE payment sync run complete.")


if __name__ == "__main__":
    asyncio.run(main())

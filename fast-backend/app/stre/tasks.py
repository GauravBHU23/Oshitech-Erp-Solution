"""Port of backend/apps/stre/tasks.py's purge_expired_security_records and
sync_stre_payments (process_stre_email_logs is already synchronous/inline via
app.core.emails.deliver()).

sync_stre_payments is mainly app.stre.public_router.auto_sync_payments(),
triggered inline from the request paths that matched Django's call sites. But
Django ALSO runs it as a standalone Celery Beat task every 120s regardless of
traffic (CELERY_BEAT_SCHEDULE's "stre-payment-sync-every-two-minutes") — a
backstop so a stuck Cashfree payment still gets reconciled during a lull with
no registration-page visitors. auto_sync_payments() already debounces itself
with a 120s Redis lock (matches Django's cache.add("stre-auto-sync-enqueue", ...)),
so calling it from a periodic loop too is a safe no-op when a request already
triggered it recently — this just restores the zero-traffic backstop.

No Celery/Celery Beat here, so these periodic sweeps run as background asyncio
loops started from app.main's lifespan — same effect as Django's Celery Beat
schedule, without adding new task-queue infrastructure."""
import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import delete

from app.core.models import StreCaptcha, StreEmailOtp
from app.db.base import async_session_maker
from app.stre import exam_engine
from app.stre.public_router import auto_sync_payments

log = logging.getLogger(__name__)

PURGE_INTERVAL_SECONDS = 600  # matches other STRE background work's cadence (auto-sync is every 2 min; this is lighter, so less frequent is fine)
PAYMENT_SYNC_INTERVAL_SECONDS = 120  # matches Django's "stre-payment-sync-every-two-minutes" Beat schedule
EXAM_AUTO_SUBMIT_INTERVAL_SECONDS = 30  # matches Django's stre_auto_submit_expired management command, run frequently since a candidate is waiting


async def purge_expired_security_records() -> None:
    now = datetime.now(timezone.utc)
    async with async_session_maker() as db:
        await db.execute(delete(StreCaptcha).where(StreCaptcha.expires_at < now))
        await db.execute(delete(StreEmailOtp).where(StreEmailOtp.expires_at < now))
        await db.commit()


async def run_security_purge_loop() -> None:
    while True:
        try:
            await purge_expired_security_records()
        except Exception:  # noqa: BLE001 — a background sweep must never crash the server
            log.exception("STRE security-record purge failed")
        await asyncio.sleep(PURGE_INTERVAL_SECONDS)


async def run_stre_payment_sync_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await auto_sync_payments(db)
        except Exception:  # noqa: BLE001 — a background sweep must never crash the server
            log.exception("STRE payment sync backstop failed")
        await asyncio.sleep(PAYMENT_SYNC_INTERVAL_SECONDS)


async def run_stre_exam_auto_submit_loop() -> None:
    """Closes out online exam sessions whose time is over but the candidate's
    browser never called submit (tab closed, disconnect, etc.)."""
    while True:
        try:
            async with async_session_maker() as db:
                await exam_engine.auto_submit_expired(db)
        except Exception:  # noqa: BLE001 — a background sweep must never crash the server
            log.exception("STRE exam auto-submit sweep failed")
        await asyncio.sleep(EXAM_AUTO_SUBMIT_INTERVAL_SECONDS)

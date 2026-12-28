"""Port of backend/apps/campus/tasks.py's reconcile_school_fee_checkouts — same
debounced-across-processes Redis lock shape as app/stre/tasks.py's
purge_expired_security_records / app/stre/public_router.py's auto_sync_payments
(Django's cache.add(key, token, timeout=120) -> Redis SET NX EX)."""
import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.campus.fee_checkout import checkout_status, merchant_account
from app.campus.models import FeeCheckout, FeeInvoice
from app.campus.payments import PaymentError
from app.config import get_settings
from app.core.security.sessions import get_redis
from app.db.base import async_session_maker

log = logging.getLogger(__name__)

RECONCILE_INTERVAL_SECONDS = 120
RECONCILE_LOCK_KEY = "school-fee-checkout-reconciliation"


async def reconcile_school_fee_checkouts(db: AsyncSession) -> None:
    """Debounced: at most one reconciliation pass runs per 120s across all
    callers/processes (Redis lock, matches Django's cache.add(lock_key, token, 120)).
    On success the lock just expires naturally after 120s; only deleted early on
    exception so a failed pass can retry immediately instead of waiting out the
    full window — same convention as app/stre/public_router.py's auto_sync_payments."""
    settings = get_settings()
    if settings.school_fee_cashfree_accounts in ("", "{}") and not settings.school_fee_phonepe_accounts_dict:
        return
    redis = get_redis()
    if not await redis.set(RECONCILE_LOCK_KEY, b"1", nx=True, ex=120):
        return
    try:
        rows = (
            await db.execute(
                select(FeeCheckout, FeeInvoice)
                .join(FeeInvoice, FeeInvoice.id == FeeCheckout.invoice_id)
                .where(FeeCheckout.closed.is_(False))
                .order_by(FeeCheckout.updated_at, FeeCheckout.id)
                .limit(5)
            )
        ).all()
        for checkout, invoice in rows:
            account = merchant_account(invoice.school_id)
            if account is None:
                continue
            try:
                await checkout_status(db, checkout, account, None)
            except PaymentError as error:
                log.warning("School fee checkout %s reconciliation failed (%s)", checkout.id, error.status or "payment data")
        await db.commit()
    except Exception:
        await redis.delete(RECONCILE_LOCK_KEY)
        raise


async def run_fee_checkout_reconciliation_loop() -> None:
    while True:
        try:
            async with async_session_maker() as db:
                await reconcile_school_fee_checkouts(db)
        except Exception:
            log.exception("School fee checkout reconciliation failed")
        await asyncio.sleep(RECONCILE_INTERVAL_SECONDS)

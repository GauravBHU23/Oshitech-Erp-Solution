from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):
    """Speeds up _auto_sync_worker()'s per-request scan for stuck Cashfree orders
    (StatusView.get()/PublicInfoView.get() call this on every public page load, and
    the admin list/dashboard call it too) — a plain Seq Scan here is fine today at a
    handful of rows, but this query runs on EVERY public page hit, so it needs to stay
    fast as registrations accumulate across exam cycles. Scoped to payment_pending
    rows only, so the index stays small even once most rows move past that status."""

    atomic = False  # AddIndexConcurrently can't run inside a transaction

    dependencies = [("stre", "0016_stre_support_ticket_counter")]

    operations = [
        AddIndexConcurrently(
            model_name="streregistration",
            index=models.Index(
                fields=["payment_method", "-updated_at"],
                name="stre_reg_pending_cashfree_idx",
                condition=models.Q(status="payment_pending") & ~models.Q(gateway_order_id=""),
            ),
        ),
    ]

"""Port of backend/apps/subscriptions/access.py's access_snapshot — used by
SubscriptionMeView/SubscriptionUsageView for plan/status display, and reused
by app/subscriptions/middleware.py's SubscriptionAccessMiddleware for the
module-path gating itself (Django's subscription_allows / SubscriptionAccessPermission,
see backend/apps/core/permissions.py)."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.schools.models import School
from app.subscriptions.models import SchoolSubscription, SubscriptionStatus


async def latest_subscription(db: AsyncSession, school_id) -> SchoolSubscription | None:
    return (
        await db.execute(
            select(SchoolSubscription).where(SchoolSubscription.school_id == school_id).order_by(SchoolSubscription.created_at.desc())
        )
    ).scalars().first()


async def access_snapshot(db: AsyncSession, school: School) -> dict:
    sub = await latest_subscription(db, school.id)
    if sub is not None:
        state = sub.refresh_status(datetime.now(timezone.utc))
        if state != sub.status and state == SubscriptionStatus.EXPIRED:
            sub.status = state
        return {"plan": sub.plan, "status": state, "expires_at": sub.expires_at, "grace_until": sub.grace_until, "subscription": sub}
    # Existing schools remain available during migration; their old Standard/Premium flag
    # becomes the baseline until the first paid subscription is completed.
    plan = "premium" if getattr(school, "plan", "standard") == "premium" else "standard"
    return {"plan": plan, "status": SubscriptionStatus.ACTIVE, "expires_at": None, "grace_until": None, "subscription": None}

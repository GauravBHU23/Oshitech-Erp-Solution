from django.utils import timezone

from apps.core.roles import Role

from .models import SchoolSubscription, SubscriptionStatus
from .plans import PLAN_CATALOG


def module_for_path(path):
    path = path.lower()
    mappings = (
        ("/library-", "library"), ("/fee-", "fees"), ("/fees", "fees"),
        ("/exams", "exams"), ("/schedules", "exams"), ("/admit-cards", "exams"), ("/results", "exams"),
        ("/id-cards", "id_cards"), ("/students-import", "imports"), ("/promotion", "promotion"),
        ("/attendance", "attendance"), ("/academics/", "academics"), ("/teachers", "people"), ("/students", "people"),
        ("/notices", "notices"), ("/timetable", "timetable"), ("/homework", "homework"),
    )
    for marker, module in mappings:
        if marker in path:
            return module
    return None


def latest_subscription(school):
    return SchoolSubscription.objects.filter(school=school).order_by("-created_at").first()


def access_snapshot(school):
    sub = latest_subscription(school)
    if sub:
        state = sub.refresh_status()
        if state != sub.status and state == SubscriptionStatus.EXPIRED:
            SchoolSubscription.objects.filter(pk=sub.pk).update(status=state)
        plan = sub.plan
        return {"plan": plan, "status": state, "expires_at": sub.expires_at, "grace_until": sub.grace_until, "subscription": sub}
    # Existing schools remain available during migration; their old Standard/Premium flag
    # becomes the baseline until the first paid subscription is completed.
    plan = "premium" if getattr(school, "plan", "standard") == "premium" else "standard"
    return {"plan": plan, "status": SubscriptionStatus.ACTIVE, "expires_at": None, "grace_until": None, "subscription": None}


def subscription_allows(user, path, method):
    if not user or not user.is_authenticated or user.role in {Role.SUPER_ADMIN, Role.STRE_ADMIN} or not user.school_id:
        return True
    module = module_for_path(path)
    if not module:
        return True
    snapshot = access_snapshot(user.school)
    if module not in PLAN_CATALOG[snapshot["plan"]]["modules"]:
        return False
    if snapshot["status"] == SubscriptionStatus.EXPIRED and method.upper() not in {"GET", "HEAD", "OPTIONS"}:
        return False
    return snapshot["status"] not in {SubscriptionStatus.FAILED, SubscriptionStatus.CANCELLED}

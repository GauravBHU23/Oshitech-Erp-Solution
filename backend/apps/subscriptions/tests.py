from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.core.roles import Role
from apps.schools.models import School

from .access import subscription_allows
from .models import SchoolSubscription, SubscriptionCheckout, SubscriptionStatus
from .views import _activate_from_provider
from .plans import term_end


class SubscriptionTests(TestCase):
    def setUp(self):
        self.school = School.objects.create(name="Plan School", code="PLN1")
        self.admin = User.objects.create_user(email="admin@plans.test", password="Strong-Password-91!", role=Role.SCHOOL_ADMIN, school=self.school)

    def test_catalog_is_public_and_has_agreed_prices(self):
        response = APIClient().get("/api/v1/subscriptions/catalog/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([p["amount"] for p in response.data["plans"]], ["399.00", "999.00", "2999.00"])

    def test_standard_school_can_use_exams_but_basic_cannot(self):
        self.school.plan = "standard"
        self.school.save(update_fields=["plan"])
        self.assertTrue(subscription_allows(self.admin, "/api/v1/exams/exams/", "GET"))
        self.assertTrue(subscription_allows(self.admin, "/api/v1/attendance/", "POST"))
        SchoolSubscription.objects.create(school=self.school, plan="basic", amount="399.00", status=SubscriptionStatus.ACTIVE)
        self.assertFalse(subscription_allows(self.admin, "/api/v1/exams/exams/", "GET"))

    def test_term_lengths_match_catalog(self):
        from django.utils import timezone

        start = timezone.now()
        self.assertEqual((term_end(start, "basic") - start).days in {28, 29, 30, 31}, True)
        self.assertEqual(term_end(start, "premium").year, start.year + 1)

    def test_refunded_provider_subscription_is_revoked(self):
        checkout = SubscriptionCheckout.objects.create(
            school=self.school, requested_by=self.admin, plan="standard", amount="999.00",
            cashfree_subscription_id="sub_refunded_test",
        )
        SchoolSubscription.objects.create(
            school=self.school, plan="standard", amount="999.00", status=SubscriptionStatus.ACTIVE,
            cashfree_subscription_id=checkout.cashfree_subscription_id,
        )
        self.school.is_active = True
        self.school.save(update_fields=["is_active"])
        self.admin.is_active = True
        self.admin.save(update_fields=["is_active"])

        _activate_from_provider(checkout, {"subscription_status": "REFUNDED"})

        checkout.refresh_from_db()
        self.school.refresh_from_db()
        self.admin.refresh_from_db()
        self.assertEqual(checkout.status, SubscriptionStatus.CANCELLED)
        self.assertEqual(SchoolSubscription.objects.get(cashfree_subscription_id=checkout.cashfree_subscription_id).status, SubscriptionStatus.CANCELLED)
        self.assertFalse(self.school.is_active)
        self.assertFalse(self.admin.is_active)


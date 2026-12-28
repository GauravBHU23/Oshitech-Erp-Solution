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



from datetime import timedelta  # noqa: E402
from unittest import mock  # noqa: E402
import hashlib  # noqa: E402

from django.test import override_settings  # noqa: E402
from django.utils import timezone  # noqa: E402


@override_settings(PHONEPE_CLIENT_ID="pp", PHONEPE_CLIENT_SECRET="pp_secret", PHONEPE_ENV="sandbox", PHONEPE_AUTOPAY_ENABLED=True,
                   PHONEPE_WEBHOOK_USERNAME="hook_user", PHONEPE_WEBHOOK_PASSWORD="hook_pass",
                   CASHFREE_APP_ID="cf", CASHFREE_SECRET_KEY="cf_secret", SITE_URL="https://oshitech.in")
class PhonePeSubscriptionTests(TestCase):
    def setUp(self):
        self.school = School.objects.create(name="PP School", code="PPS1")
        self.admin = User.objects.create_user(email="admin@pp.test", password="Strong-Password-91!", role=Role.SCHOOL_ADMIN, school=self.school, phone="9876543210")
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def checkout(self):
        setup = mock.patch("apps.core.phonepe.setup_subscription", return_value={"orderId": "OMO1", "state": "PENDING", "redirectUrl": "https://mercury.phonepe.com/m"})
        with setup as call:
            response = self.client.post("/api/v1/subscriptions/checkout/", {"plan": "standard"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response, call

    def status(self, state="ACTIVE", max_amount=99900, order_state="COMPLETED"):
        order = {"state": order_state, "amount": 99900, "paymentDetails": [{"state": order_state, "transactionId": "TX1", "amount": 99900}]}
        return mock.patch.multiple("apps.core.phonepe", subscription_status=mock.Mock(return_value={"state": state, "maxAmount": max_amount}), order_status=mock.Mock(return_value=order))

    def test_checkout_uses_phonepe_autopay_with_plan_frequency(self):
        response, call = self.checkout()
        self.assertEqual(response.data["provider"], "phonepe")
        self.assertEqual(response.data["redirect_url"], "https://mercury.phonepe.com/m")
        sub_id = response.data["subscription_id"]
        self.assertTrue(sub_id.startswith("OSHPP_"))
        order_id, called_sub, amount, max_amount, frequency, return_url = call.call_args.args
        self.assertTrue(order_id.startswith("OSHPPS_"))
        self.assertEqual((called_sub, amount, max_amount, frequency), (sub_id, 99900, 99900, "QUARTERLY"))
        self.assertEqual(return_url, f"https://oshitech.in/subscription?subscription=return&subscription_id={sub_id}")
        self.assertEqual(SubscriptionCheckout.objects.get().provider_payload["setup_order_id"], order_id)

    def test_return_activates_once_and_checks_amount(self):
        response, _ = self.checkout()
        sub_id = response.data["subscription_id"]
        with self.status(max_amount=100):
            self.client.get(f"/api/v1/subscriptions/return/?subscription_id={sub_id}")
        self.assertEqual(SubscriptionCheckout.objects.get().status, SubscriptionStatus.FAILED)

        SubscriptionCheckout.objects.update(status=SubscriptionStatus.PENDING)
        with self.status(state="ACTIVE", order_state="PENDING"):
            self.assertEqual(self.client.get(f"/api/v1/subscriptions/return/?subscription_id={sub_id}").data["status"], "pending")
        with self.status():
            self.assertEqual(self.client.get(f"/api/v1/subscriptions/return/?subscription_id={sub_id}").data["status"], "active")
        sub = SchoolSubscription.objects.get(cashfree_subscription_id=sub_id)
        self.assertEqual((sub.status, sub.last_payment_id, sub.plan), (SubscriptionStatus.ACTIVE, "TX1", "standard"))
        first_expiry = sub.expires_at
        with self.status():
            self.client.get(f"/api/v1/subscriptions/return/?subscription_id={sub_id}")
        self.assertEqual(SchoolSubscription.objects.get(pk=sub.pk).expires_at, first_expiry)

    def test_webhook_through_common_endpoint_activates(self):
        response, _ = self.checkout()
        sub_id = response.data["subscription_id"]
        auth = hashlib.sha256(b"hook_user:hook_pass").hexdigest()
        body = {"event": "checkout.order.completed", "payload": {"merchantOrderId": SubscriptionCheckout.objects.get().provider_payload["setup_order_id"]}}
        with self.status():
            ok = APIClient().post("/api/v1/stre/pay/phonepe-webhook/", body, format="json", HTTP_AUTHORIZATION=auth)
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(SchoolSubscription.objects.get(cashfree_subscription_id=sub_id).status, SubscriptionStatus.ACTIVE)

    def test_renewal_notifies_then_extends_once(self):
        from .tasks import renew_phonepe_subscriptions

        expiry = timezone.now() + timedelta(days=1)
        sub = SchoolSubscription.objects.create(school=self.school, plan="standard", amount="999.00", status=SubscriptionStatus.ACTIVE,
                                                cashfree_subscription_id="OSHPP_abc_1", expires_at=expiry, grace_until=expiry + timedelta(days=3))
        with mock.patch("apps.core.phonepe.subscription_status", return_value={"state": "ACTIVE"}), \
             mock.patch("apps.core.phonepe.notify_redemption") as notify:
            renew_phonepe_subscriptions()
            renew_phonepe_subscriptions()  # same cycle: no second notify while the first is pending
        order_id = SchoolSubscription.objects.get(pk=sub.pk).provider_payload["renewal"]["order_id"]
        self.assertTrue(order_id.startswith("OSHPPR_"))
        self.assertEqual(notify.call_args.args[1:], ("OSHPP_abc_1", 99900))
        done = {"state": "COMPLETED", "amount": 99900, "paymentDetails": [{"state": "COMPLETED", "transactionId": "RTX", "amount": 99900}]}
        with mock.patch("apps.core.phonepe.order_status", side_effect=[{"state": "PENDING"}, done]):
            renew_phonepe_subscriptions()
            renew_phonepe_subscriptions()
        sub.refresh_from_db()
        self.assertEqual(sub.starts_at, expiry)
        self.assertEqual(sub.expires_at, term_end(expiry, "standard"))
        self.assertEqual(sub.last_payment_id, "RTX")
        self.assertEqual(notify.call_count, 1)


    @override_settings(PHONEPE_AUTOPAY_ENABLED=False)
    def test_plans_stay_on_cashfree_until_phonepe_enables_autopay(self):
        from .payments import checkout_provider

        self.assertEqual(checkout_provider(), "cashfree")

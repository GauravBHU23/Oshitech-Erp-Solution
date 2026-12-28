import base64
import time
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.core import mail
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.admin_mfa import code_for_step, verify_admin_factor
from apps.accounts.testutils import login_payload
from apps.attendance.models import Attendance
from apps.campus.models import FeeInvoice
from apps.core.models import StudentParentNotification
from apps.core.roles import Role
from apps.core.throttles import AtomicAnonRateThrottle
from apps.core.tasks import create_due_student_parent_notifications, send_pending_student_parent_notification_emails
from apps.core.tests import PW, User, make_school
from apps.students.models import ParentStudentLink
from apps.students.tests import make_student


class ClientRateLimitIdentityTests(SimpleTestCase):
    @override_settings(TRUST_CLOUDFLARE_CLIENT_IP=True, USE_X_FORWARDED_FOR=True, REST_FRAMEWORK={**settings.REST_FRAMEWORK, "NUM_PROXIES": 1})
    def test_tunnel_visitors_get_separate_limits(self):
        factory = RequestFactory()
        throttle = AtomicAnonRateThrottle()
        first = factory.get("/", HTTP_CF_CONNECTING_IP="203.0.113.4", HTTP_X_FORWARDED_FOR="127.0.0.1")
        second = factory.get("/", HTTP_CF_CONNECTING_IP="2001:db8::4", HTTP_X_FORWARDED_FOR="127.0.0.1")
        invalid = factory.get("/", HTTP_CF_CONNECTING_IP="203.0.113.4, 203.0.113.5", HTTP_X_FORWARDED_FOR="127.0.0.1")
        self.assertEqual(throttle.get_ident(first), "203.0.113.4")
        self.assertEqual(throttle.get_ident(second), "2001:db8::4")
        self.assertEqual(throttle.get_ident(invalid), "127.0.0.1")

    @override_settings(TRUST_CLOUDFLARE_CLIENT_IP=False, USE_X_FORWARDED_FOR=False)
    def test_direct_requests_use_the_peer_address(self):
        request = RequestFactory().get("/", HTTP_CF_CONNECTING_IP="203.0.113.4", HTTP_X_FORWARDED_FOR="203.0.113.5")
        self.assertEqual(AtomicAnonRateThrottle().get_ident(request), "127.0.0.1")


class SchoolOperationsTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.school = make_school("a")
        cls.other_school = make_school("b")
        cls.student = make_student(cls.school, 1)
        cls.parent = User.objects.create_user(email="fee-parent@example.com", role=Role.PARENT, school=cls.school["school"], phone="9876543210")
        ParentStudentLink.objects.create(parent=cls.parent, student=cls.student, school=cls.school["school"])

    def setUp(self):
        cache.clear()
        self.client.force_authenticate(self.school["admin"])

    def test_accountant_records_fees_within_own_school_but_cannot_edit_records(self):
        school = self.school["school"]
        result = self.client.post(f"/api/v1/schools/{school.pk}/create-accountant/", {
            "email": "fees@example.com", "first_name": "Accounts", "password": PW,
        }, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        self.client.force_authenticate(User.objects.get(pk=result.data["id"]))
        invoice = FeeInvoice.objects.create(school=school, student=self.student, title="Tuition", amount=50, due_date=timezone.localdate())
        result = self.client.post("/api/v1/fee-payments/", {"invoice": str(invoice.pk), "amount": "10.00"}, format="json")
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(self.client.post(f"/api/v1/fee-payments/{result.data['id']}/record-adjustment/", {}).status_code, 403)
        self.assertEqual(self.client.patch(f"/api/v1/fee-invoices/{invoice.pk}/", {"title": "Changed"}).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/students/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/exams/results/").status_code, 403)
        export = self.client.get("/api/v1/fee-invoices/pending-csv/")
        self.assertEqual(export.status_code, 200)
        self.assertIn(b"40.00", b"".join(export.streaming_content))
        self.client.force_authenticate(self.other_school["admin"])
        export = self.client.get("/api/v1/fee-invoices/pending-csv/")
        self.assertNotIn(invoice.invoice_no.encode(), b"".join(export.streaming_content))

    def test_monthly_attendance_export_uses_classroom_permissions(self):
        day = timezone.localdate()
        room = self.school["room"]
        Attendance.objects.create(school=self.school["school"], classroom=room, student=self.student, date=day, status=Attendance.Status.PRESENT)
        params = {"classroom": room.pk, "from": day.replace(day=1), "to": day}
        report = self.client.get("/api/v1/attendance/monthly-csv/", params)
        self.assertEqual(report.status_code, 200)
        self.assertIn(self.student.admission_no.encode(), b"".join(report.streaming_content))
        self.client.force_authenticate(self.other_school["admin"])
        self.assertEqual(self.client.get("/api/v1/attendance/monthly-csv/", params).status_code, 404)

    def test_admission_review_withdrawal_and_certificate_snapshot(self):
        url = f"/api/v1/students/{self.student.pk}/records/"
        self.assertEqual(self.client.post(url + "certificate/", {"kind": "transfer"}).status_code, 400)
        document = self.client.post(url + "document/", {"kind": "birth", "reference": "FILE-12", "verified": True})
        self.assertEqual(document.status_code, 200, document.data)
        self.assertTrue(document.data["documents"][0]["verified"])
        bonafide = self.client.post(url + "certificate/", {"kind": "bonafide"})
        self.assertEqual(bonafide.status_code, 200)
        withdrawal = self.client.post(url + "withdrawal/", {"left_on": timezone.localdate(), "reason": "Moved school"})
        self.assertEqual(withdrawal.status_code, 200, withdrawal.data)
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_active)
        self.assertFalse(self.student.user.is_active)
        certificate = self.client.post(url + "certificate/", {"kind": "transfer"})
        self.assertEqual(certificate.status_code, 200, certificate.data)
        self.assertTrue(certificate.data["certificates"][0]["number"].startswith("TC-"))
        self.assertEqual(self.client.post(url + "certificate/", {"kind": "transfer"}).status_code, 400)
        self.client.force_authenticate(self.other_school["admin"])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_admin_mfa_enrollment_login_and_one_use_recovery(self):
        admin = self.school["admin"]
        with patch("apps.accounts.admin_mfa.time.time", return_value=time.time()) as clock:
            started = self.client.post("/api/v1/auth/admin-mfa/", {"password": PW}, format="json")
            self.assertEqual(started.status_code, 200, started.data)
            enrollment_code = code_for_step(started.data["secret"], int(clock.return_value) // 30)
            enrolled = self.client.post("/api/v1/auth/admin-mfa/", {"password": PW, "code": enrollment_code}, format="json")
            self.assertEqual(enrolled.status_code, 200, enrolled.data)
            self.assertFalse(verify_admin_factor(admin, enrollment_code))
            self.client.force_authenticate(None)
            with patch("apps.accounts.views.captcha_security.check_captcha_and_turnstile"):
                payload = login_payload(admin.email, PW)
                rejected = self.client.post("/api/v1/auth/login/", payload, format="json")
                self.assertEqual(rejected.data["code"], "admin_mfa_required")
                payload["authenticator_code"] = enrolled.data["recovery_codes"][0]
                accepted = self.client.post("/api/v1/auth/login/", payload, format="json")
                self.assertEqual(accepted.status_code, 202, accepted.data)
                from apps.accounts.testutils import finish_admin_otp
                accepted = finish_admin_otp(self.client, accepted)
                self.assertEqual(accepted.status_code, 200, accepted.data)
                rejected = self.client.post("/api/v1/auth/login/", payload, format="json")
                self.assertEqual(rejected.data["code"], "admin_mfa_required")

    def test_totp_matches_the_rfc_test_vector_at_59_seconds(self):
        secret = base64.b32encode(b"12345678901234567890")
        self.assertEqual(code_for_step(secret, 59 // 30), "287082")

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_outstanding_fee_reminders_are_emailed_once_to_the_linked_parent(self):
        school = self.school["school"]
        invoice = FeeInvoice.objects.create(school=school, student=self.student, title="Tuition", amount=Decimal("12.00"), due_date=timezone.localdate() + timedelta(days=3))
        no_balance = FeeInvoice.objects.create(school=school, student=self.student, title="Waived fee", amount=12, discount=12, due_date=timezone.localdate())
        for _ in range(2):
            create_due_student_parent_notifications()
        updates = StudentParentNotification.objects.filter(user=self.parent, event_key__startswith=f"fee-reminder:{invoice.pk}:")
        self.assertEqual(updates.count(), 1)
        self.assertFalse(StudentParentNotification.objects.filter(event_key__startswith=f"fee-reminder:{no_balance.pk}:").exists())
        send_pending_student_parent_notification_emails()
        send_pending_student_parent_notification_emails()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.parent.email])
        self.assertIn(invoice.invoice_no, mail.outbox[0].body)
        self.assertIsNotNone(updates.get().email_sent_at)

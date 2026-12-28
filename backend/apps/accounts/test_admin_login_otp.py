import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from apps.accounts.admin_login_otp import parse_user_agent
from apps.accounts.models import AdminLoginRecord
from apps.accounts.testutils import login_payload
from apps.core.roles import Role

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


class AdminEmailOtpTests(APITestCase):
    def setUp(self):
        cache.clear()
        from apps.core.tests import make_school
        self.data = make_school("s")
        User = get_user_model()
        self.super_admin = User.objects.create_user(email="root@example.com", password="Str0ng-Passw0rd!", role=Role.SUPER_ADMIN)
        self.client.get("/api/v1/auth/csrf/")
        self.client.credentials(HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value, HTTP_USER_AGENT=UA,
                                HTTP_CF_IPCITY="Varanasi", HTTP_CF_REGION="Uttar Pradesh", HTTP_CF_IPCOUNTRY="IN")

    def start(self, email="admin@s.com"):
        res = self.client.post("/api/v1/auth/login/", login_payload(email, "Str0ng-Passw0rd!"), format="json")
        self.assertEqual(res.status_code, 202, res.data)
        code = re.search(r"sign-in code is (\d{6})", mail.outbox[-1].body).group(1)
        return res.data["challenge_id"], code

    def test_password_alone_gives_no_session_and_emails_a_code(self):
        res = self.client.post("/api/v1/auth/login/", login_payload("admin@s.com", "Str0ng-Passw0rd!"), format="json")
        self.assertEqual(res.status_code, 202)
        self.assertEqual(res.data["code"], "admin_email_otp_required")
        self.assertNotIn("user", res.data)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 401)
        self.assertEqual(mail.outbox[-1].to, ["admin@s.com"])
        self.assertIn("Windows", mail.outbox[-1].body)

    @override_settings(TRUST_CLOUDFLARE_CLIENT_IP=True)
    def test_right_code_signs_in_and_records_device_without_alert_email(self):
        challenge, code = self.start()
        res = self.client.post("/api/v1/auth/login/verify-otp/", {"challenge_id": challenge, "code": code}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["user"]["email"], "admin@s.com")
        self.assertIsNone(res.data["last_sign_in"])
        record = AdminLoginRecord.objects.get()
        self.assertEqual((record.browser, record.os, record.device), ("Chrome", "Windows", "Desktop"))
        self.assertEqual(record.location, "Varanasi, Uttar Pradesh, IN")
        # Only the OTP email; no separate "new sign-in" alert.
        self.assertFalse(any("New sign-in" in m.subject for m in mail.outbox))
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 200)
        # The code is single-use.
        again = self.client.post("/api/v1/auth/login/verify-otp/", {"challenge_id": challenge, "code": code}, format="json")
        self.assertEqual(again.data["code"], "admin_otp_expired")

        # Second sign-in reports the first one as "last signed in".
        self.client.cookies.pop("access_token", None)
        challenge, code = self.start()
        res = self.client.post("/api/v1/auth/login/verify-otp/", {"challenge_id": challenge, "code": code}, format="json")
        self.assertEqual(res.data["last_sign_in"]["id"], str(record.id))
        activity = self.client.get("/api/v1/auth/login-activity/")
        self.assertEqual(activity.status_code, 200)
        self.assertEqual(activity.data["previous"]["id"], str(record.id))
        self.assertEqual(len(activity.data["recent"]), 2)

    def test_wrong_codes_run_out(self):
        challenge, code = self.start()
        wrong = "000000" if code != "000000" else "111111"
        for left in (4, 3, 2, 1):
            res = self.client.post("/api/v1/auth/login/verify-otp/", {"challenge_id": challenge, "code": wrong}, format="json")
            self.assertEqual(res.status_code, 400)
            self.assertIn(f"{left} attempt", res.data["detail"])
        res = self.client.post("/api/v1/auth/login/verify-otp/", {"challenge_id": challenge, "code": wrong}, format="json")
        self.assertEqual(res.data["code"], "admin_otp_expired")
        res = self.client.post("/api/v1/auth/login/verify-otp/", {"challenge_id": challenge, "code": code}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertFalse(AdminLoginRecord.objects.exists())

    def test_resend_waits_a_minute(self):
        challenge, _code = self.start()
        res = self.client.post("/api/v1/auth/login/resend-otp/", {"challenge_id": challenge}, format="json")
        self.assertEqual(res.status_code, 429)

    def test_only_super_admin_sees_every_admin_signin(self):
        challenge, code = self.start()
        self.client.post("/api/v1/auth/login/verify-otp/", {"challenge_id": challenge, "code": code}, format="json")
        self.assertEqual(self.client.get("/api/v1/auth/admin-logins/").status_code, 403)
        self.client.force_authenticate(self.super_admin)
        res = self.client.get("/api/v1/auth/admin-logins/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["results"][0]["user"]["email"], "admin@s.com")

    def test_user_agent_parsing(self):
        self.assertEqual(parse_user_agent("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1"), ("Safari", "iOS", "Mobile"))
        self.assertEqual(parse_user_agent("Mozilla/5.0 (Linux; Android 14) Chrome/131.0 Mobile Safari/537.36"), ("Chrome", "Android", "Mobile"))
        self.assertEqual(parse_user_agent(UA + " Edg/131.0"), ("Microsoft Edge", "Windows", "Desktop"))

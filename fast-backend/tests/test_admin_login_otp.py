import unittest
from types import SimpleNamespace

from app.accounts.admin_login_otp import mask_email, parse_user_agent, requires_email_otp, router


class AdminLoginOtpTests(unittest.TestCase):
    def test_only_admin_roles_need_email_otp(self):
        self.assertTrue(requires_email_otp(SimpleNamespace(role="school_admin")))
        self.assertTrue(requires_email_otp(SimpleNamespace(role="super_admin")))
        self.assertFalse(requires_email_otp(SimpleNamespace(role="teacher")))

    def test_user_agent_and_mask(self):
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
        self.assertEqual(parse_user_agent(ua), ("Chrome", "Windows", "Desktop"))
        self.assertEqual(parse_user_agent("Mozilla/5.0 (Linux; Android 14) Chrome/131.0 Mobile Safari/537.36"), ("Chrome", "Android", "Mobile"))
        self.assertEqual(mask_email("gaurav@example.com"), "ga••••@example.com")

    def test_routes(self):
        paths = {r.path for r in router.routes}
        self.assertTrue({"/login/verify-otp/", "/login/resend-otp/", "/login-activity/", "/admin-logins/"} <= paths)

from types import SimpleNamespace

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from apps.accounts.views import LoginRateThrottle
from apps.stre.candidate_auth import (
    StreCandidateLoginThrottle, StreRecoveryOtpSendThrottle, StreForgotRegNoThrottle,
)
from apps.stre.views import ExamSubmitThrottle, ExamTrafficThrottle, StreOtpSendThrottle


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "OPTIONS": {"MAX_ENTRIES": 10000}}})
class NetworkTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def allowed(self, cls, **data):
        request = SimpleNamespace(data=data, method="POST", META={"REMOTE_ADDR": "192.0.2.1"})
        return cls().allow_request(request, object())

    def test_same_school(self):
        for i in range(50):
            self.assertTrue(self.allowed(LoginRateThrottle, email=f"{i}@example.org"))
            for _ in range(4):
                self.assertTrue(self.allowed(ExamTrafficThrottle, token=str(i)))
        for _ in range(60):
            self.assertTrue(self.allowed(ExamTrafficThrottle, token="candidate"))
        self.assertFalse(self.allowed(ExamTrafficThrottle, token="candidate"))
        self.assertTrue(self.allowed(ExamSubmitThrottle, token="candidate"))

    def test_aggregate_limit(self):
        for i in range(60):
            self.assertTrue(self.allowed(StreOtpSendThrottle, email=f"{i}@example.org"))
        self.assertFalse(self.allowed(StreOtpSendThrottle, email="extra@example.org"))

    def test_500_candidates_same_network(self):
        for i in range(500):
            for _ in range(6):
                self.assertTrue(self.allowed(ExamTrafficThrottle, token=str(i)))
            self.assertTrue(self.allowed(ExamSubmitThrottle, token=str(i)))
        for _ in range(9):
            self.assertTrue(self.allowed(ExamSubmitThrottle, token="0"))
        self.assertFalse(self.allowed(ExamSubmitThrottle, token="0"))

    def test_candidate_login(self):
        for _ in range(10):
            self.assertTrue(self.allowed(StreCandidateLoginThrottle, registration_no="QA-1"))
        self.assertFalse(self.allowed(StreCandidateLoginThrottle, registration_no=" qa-1 "))
        self.assertTrue(self.allowed(StreCandidateLoginThrottle, registration_no="QA-2"))

    def test_recovery_uses_separate_send_budget_by_address(self):
        for i in range(12):
            self.assertTrue(self.allowed(StreRecoveryOtpSendThrottle, email=f"{i}@example.org"))
        for _ in range(4):
            self.assertTrue(self.allowed(StreOtpSendThrottle, email="0@example.org"))
        self.assertTrue(self.allowed(StreForgotRegNoThrottle, email=" 0@EXAMPLE.ORG "))
        self.assertTrue(self.allowed(StreForgotRegNoThrottle, email="1@example.org"))

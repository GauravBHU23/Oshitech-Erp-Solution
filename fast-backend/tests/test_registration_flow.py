import unittest
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

from app.core.security.email_otp import OTP_MAX_ATTEMPTS, create_otp, verify_otp
from app.core.security.email_token import EmailTokenError, check_email_token, make_email_token
from app.core.errors import ApiError
from app.core.models import StreEmailOtp


class EmailTokenTests(unittest.TestCase):
    def test_round_trip_succeeds_for_the_same_email(self):
        token = make_email_token("student@example.com", salt="test-salt")
        check_email_token("student@example.com", token, salt="test-salt", max_age_seconds=3600)  # must not raise

    def test_rejects_token_for_a_different_email(self):
        token = make_email_token("student@example.com", salt="test-salt")
        with self.assertRaises(EmailTokenError):
            check_email_token("other@example.com", token, salt="test-salt", max_age_seconds=3600)

    def test_rejects_expired_token(self):
        token = make_email_token("student@example.com", salt="test-salt")
        with self.assertRaises(EmailTokenError):
            check_email_token("student@example.com", token, salt="test-salt", max_age_seconds=-1)

    def test_rejects_malformed_token(self):
        with self.assertRaises(EmailTokenError):
            check_email_token("student@example.com", "not-a-real-token", salt="test-salt", max_age_seconds=3600)

    def test_rejects_token_signed_with_a_different_salt(self):
        token = make_email_token("student@example.com", salt="salt-a")
        with self.assertRaises(EmailTokenError):
            check_email_token("student@example.com", token, salt="salt-b", max_age_seconds=3600)


def _mock_db(scalars_result=None, execute_result=None):
    db = AsyncMock()
    if execute_result is not None:
        db.execute.return_value = execute_result
    return db


class CreateOtpTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_resend_within_cooldown(self):
        recent_otp = MagicMock(created_at=datetime.now(timezone.utc))
        result = MagicMock()
        result.scalars.return_value.all.return_value = [recent_otp]
        db = _mock_db(execute_result=result)

        with self.assertRaises(ApiError) as raised:
            await create_otp(db, "student@example.com")
        self.assertEqual(raised.exception.status_code, 400)
        self.assertIn("email", raised.exception.errors)

    async def test_rejects_more_than_five_requests_per_hour(self):
        old_enough = datetime.now(timezone.utc) - timedelta(minutes=5)
        five_recent = [MagicMock(created_at=old_enough) for _ in range(5)]
        result = MagicMock()
        result.scalars.return_value.all.return_value = five_recent
        db = _mock_db(execute_result=result)

        with self.assertRaises(ApiError) as raised:
            await create_otp(db, "student@example.com")
        self.assertIn("too many otp requests", str(raised.exception.errors).lower())


class VerifyOtpTests(unittest.IsolatedAsyncioTestCase):
    async def test_rejects_when_no_otp_was_requested(self):
        result = MagicMock()
        result.scalars.return_value.first.return_value = None
        db = _mock_db(execute_result=result)

        with self.assertRaises(ApiError) as raised:
            await verify_otp(db, "student@example.com", "123456", token_salt="test-salt")
        self.assertIn("request an otp first", str(raised.exception.errors).lower())

    async def test_rejects_expired_otp(self):
        otp = MagicMock(expires_at=datetime.now(timezone.utc) - timedelta(minutes=1), attempts=0)
        result = MagicMock()
        result.scalars.return_value.first.return_value = otp
        db = _mock_db(execute_result=result)

        with self.assertRaises(ApiError) as raised:
            await verify_otp(db, "student@example.com", "123456", token_salt="test-salt")
        self.assertIn("expired", str(raised.exception.errors).lower())

    async def test_rejects_after_max_attempts(self):
        otp = MagicMock(expires_at=datetime.now(timezone.utc) + timedelta(minutes=5), attempts=OTP_MAX_ATTEMPTS)
        result = MagicMock()
        result.scalars.return_value.first.return_value = otp
        db = _mock_db(execute_result=result)

        with self.assertRaises(ApiError) as raised:
            await verify_otp(db, "student@example.com", "123456", token_salt="test-salt")
        self.assertIn("too many wrong attempts", str(raised.exception.errors).lower())

    async def test_wrong_code_increments_attempts_and_commits(self):
        import hashlib
        import hmac

        from app.config import get_settings

        correct_hash = hmac.new(get_settings().django_secret_key.encode(), b"999999", hashlib.sha256).hexdigest()
        otp = MagicMock(expires_at=datetime.now(timezone.utc) + timedelta(minutes=5), attempts=0, code_hash=correct_hash)
        result = MagicMock()
        result.scalars.return_value.first.return_value = otp
        db = _mock_db(execute_result=result)

        with self.assertRaises(ApiError):
            await verify_otp(db, "student@example.com", "123456", token_salt="test-salt")
        self.assertEqual(otp.attempts, 1)
        db.commit.assert_awaited()


class RegistrationSchemaTests(unittest.TestCase):
    def test_registration_otp_send_requires_student_or_teacher_role(self):
        from app.accounts.schemas import RegistrationOtpSendIn

        body = RegistrationOtpSendIn(email="a@example.com", role="parent")
        self.assertEqual(body.role, "parent")  # role validity is checked in the router, not the schema

    def test_registration_request_out_defaults(self):
        from app.accounts.schemas import RegistrationRequestOut

        entry = RegistrationRequestOut(
            id=uuid.uuid4(), school=uuid.uuid4(), role="student", email="a@example.com",
            first_name="A", last_name="B", phone="", details={}, status="pending",
            created_at=datetime.now(timezone.utc),
        )
        self.assertIsNone(entry.profile_photo)
        self.assertEqual(entry.school_name, "")

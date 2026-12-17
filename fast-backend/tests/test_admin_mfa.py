import base64
import secrets
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from fastapi import Response

from app.accounts.admin_mfa import _cipher
from app.accounts.router_auth import login
from app.config import get_settings
from app.core.errors import ApiError


class AdminMfaLoginTests(unittest.IsolatedAsyncioTestCase):
    async def test_enrolled_platform_admin_cannot_sign_in_via_password_only_route(self):
        admin = SimpleNamespace(
            id=uuid4(), role="super_admin", school_id=None, is_active=True, password="test-hash",
            failed_login_attempts=0, locked_until=None,
        )
        settings = get_settings()
        secret = base64.b32encode(secrets.token_bytes(20))
        factor = SimpleNamespace(
            user_id=admin.id, encrypted_secret=_cipher(settings).encrypt(secret),
            last_step=-1, recovery_hashes=[],
        )
        db = AsyncMock()
        db.scalar.return_value = 1
        db.execute.return_value = SimpleNamespace(scalar_one_or_none=lambda: factor, scalar_one=lambda: admin)
        payload = SimpleNamespace(
            email="admin@example.com", password="test-password", turnstile_token="test-token",
            portal_role=None, captcha_id=uuid4(), captcha="ABCDE", authenticator_code="",
        )
        request = SimpleNamespace(client=None)

        with (
            patch("app.accounts.router_auth._enforce_csrf_or_raise"),
            patch("app.accounts.router_auth.check_captcha_and_turnstile"),
            patch("app.accounts.router_auth.record_security_event"),
            patch("app.accounts.router_auth.service.get_user_by_email", return_value=admin),
            patch("app.accounts.router_auth.service.is_locked", return_value=False),
            patch("app.accounts.router_auth.verify_password", return_value=True),
            patch("app.accounts.router_auth.service.issue_session") as issue_session,
        ):
            with self.assertRaises(ApiError) as error:
                await login(payload, request, Response(), db, settings)
        self.assertEqual(error.exception.status_code, 400)
        self.assertEqual(error.exception.errors["code"], "admin_mfa_required")
        issue_session.assert_not_called()

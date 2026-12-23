from datetime import timedelta

from django.utils import timezone


def registration_email_token(email):
    """Create the same signed proof returned by the registration OTP endpoint."""
    from apps.accounts.email_verification import REGISTRATION_EMAIL_TOKEN_SALT
    from apps.stre.security import make_email_token

    return make_email_token(email, token_salt=REGISTRATION_EMAIL_TOKEN_SALT)


def login_payload(email, password):
    """Issue the same one-use login challenge that the browser must submit, plus the
    Turnstile test token tests are allowed to submit."""
    from apps.stre.models import StreCaptcha
    from apps.stre.security import TURNSTILE_TEST_TOKEN, _hash

    captcha = StreCaptcha.objects.create(
        answer_hash=_hash("ABCDE"),
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    return {
        "email": email, "password": password,
        "captcha_id": str(captcha.pk), "captcha": "ABCDE",
        "turnstile_token": TURNSTILE_TEST_TOKEN,
    }


def finish_admin_otp(client, response, **extra):
    """Admin logins answer 202 and email a code; read it from the test mailbox and verify it."""
    import json
    import re

    from django.core import mail

    if response.status_code != 202:
        return response
    code = re.search(r"sign-in code is (\d{6})", mail.outbox[-1].body).group(1)
    return client.post(
        "/api/v1/auth/login/verify-otp/",
        json.dumps({"challenge_id": response.json()["challenge_id"] if hasattr(response, "json") else response.data["challenge_id"], "code": code}),
        content_type="application/json", **extra,
    )

import base64
import hashlib
import hmac
import re
import secrets
import time

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import log_action
from apps.core.roles import Role

from .models import AdminAuthenticator

MFA_ROLES = (Role.SCHOOL_ADMIN, Role.SUPER_ADMIN)


def _cipher():
    key = hmac.digest(settings.SECRET_KEY.encode(), b"oshitech-admin-authenticator-v1", hashlib.sha256)
    return Fernet(base64.urlsafe_b64encode(key))


def code_for_step(secret, step):
    digest = hmac.digest(base64.b32decode(secret), step.to_bytes(8, "big"), "sha1")
    offset = digest[-1] & 15
    value = int.from_bytes(digest[offset:offset + 4], "big") & 0x7fffffff
    return f"{value % 1_000_000:06d}"


def matching_step(secret, code):
    if not re.fullmatch(r"[0-9]{6}", code):
        return None
    current = int(time.time()) // 30
    for step in (current, current - 1, current + 1):
        if hmac.compare_digest(code_for_step(secret, step), code):
            return step
    return None


def _recovery_hash(code):
    return hashlib.sha256(code.encode()).hexdigest()


@transaction.atomic
def verify_admin_factor(user, code):
    if user.role not in MFA_ROLES:
        return True
    factor = AdminAuthenticator.objects.select_for_update().filter(user=user).first()
    if factor is None:
        return True
    normalized = code.strip().upper()
    if re.fullmatch(r"[A-F0-9]{16}", normalized):
        digest = _recovery_hash(normalized)
        for existing in factor.recovery_hashes:
            if hmac.compare_digest(existing, digest):
                factor.recovery_hashes.remove(existing)
                factor.save(update_fields=["recovery_hashes"])
                return True
        return False
    try:
        secret = _cipher().decrypt(bytes(factor.encrypted_secret))
    except InvalidToken:
        return False
    step = matching_step(secret, code.strip())
    if step is None or step <= factor.last_step:
        return False
    factor.last_step = step
    factor.save(update_fields=["last_step"])
    return True


class EnrollmentInput(serializers.Serializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=1024)
    code = serializers.RegexField(r"\A[0-9]{6}\Z", required=False)
    action = serializers.ChoiceField(choices=["enable", "regenerate"], required=False, default="enable")


class AdminMfaView(APIView):
    def get(self, request):
        self._check_role(request.user)
        return Response({"enabled": AdminAuthenticator.objects.filter(user=request.user).exists()}, headers={"Cache-Control": "no-store"})

    def _check_role(self, user):
        if user.role not in MFA_ROLES:
            raise PermissionDenied()

    @transaction.atomic
    def post(self, request):
        self._check_role(request.user)
        user = type(request.user).objects.select_for_update().get(pk=request.user.pk)
        form = EnrollmentInput(data=request.data)
        form.is_valid(raise_exception=True)
        if not user.check_password(form.validated_data["password"]):
            raise ValidationError("The current password is incorrect.")
        existing = AdminAuthenticator.objects.select_for_update().filter(user=user).first()
        if existing:
            if form.validated_data.get("action") != "regenerate":
                raise ValidationError("Two-factor authentication is already enabled.")
            recovery_codes = [secrets.token_hex(8).upper() for _ in range(8)]
            existing.recovery_hashes = [_recovery_hash(item) for item in recovery_codes]
            existing.save(update_fields=["recovery_hashes"])
            log_action(request, "admin_mfa_recovery_codes_regenerated", user)
            return Response({"enabled": True, "recovery_codes": recovery_codes}, headers={"Cache-Control": "no-store"})
        key = f"admin-mfa-setup:{user.pk}"
        attempts_key = f"{key}:attempts"
        code = form.validated_data.get("code")
        if not code:
            secret = base64.b32encode(secrets.token_bytes(20))
            cache.set(key, _cipher().encrypt(secret), timeout=600)
            cache.set(attempts_key, 0, timeout=600)
            return Response({"secret": secret.decode("ascii")}, headers={"Cache-Control": "no-store"})
        encrypted = cache.get(key)
        if not encrypted or cache.get(attempts_key, 5) >= 5:
            raise ValidationError("Setup expired. Start setup again.")
        secret = _cipher().decrypt(encrypted)
        step = matching_step(secret, code)
        if step is None:
            try:
                cache.incr(attempts_key)
            except ValueError:
                cache.delete(key)
            raise ValidationError("The authenticator code is incorrect or expired.")
        recovery_codes = [secrets.token_hex(8).upper() for _ in range(8)]
        AdminAuthenticator.objects.create(user=user, encrypted_secret=encrypted, last_step=step, recovery_hashes=[_recovery_hash(item) for item in recovery_codes])
        transaction.on_commit(lambda: cache.delete_many([key, attempts_key]))
        log_action(request, "admin_mfa_enabled", user)
        return Response({"enabled": True, "recovery_codes": recovery_codes}, headers={"Cache-Control": "no-store"})

    @transaction.atomic
    def delete(self, request):
        self._check_role(request.user)
        user = type(request.user).objects.select_for_update().get(pk=request.user.pk)
        password = request.data.get("password", "")
        if not user.check_password(password):
            raise ValidationError("The current password is incorrect.")
        deleted, _ = AdminAuthenticator.objects.filter(user=user).delete()
        if deleted:
            log_action(request, "admin_mfa_disabled", user)
        return Response({"enabled": False}, headers={"Cache-Control": "no-store"})

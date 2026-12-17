from ipaddress import ip_address

from django.conf import settings

from .models import AuditLog, SecurityEvent


def _normalized_ip(value):
    try:
        return str(ip_address(value.strip())) if value and "%" not in value else None
    except ValueError:
        return None


def get_client_ip(request):
    if settings.TRUST_CLOUDFLARE_CLIENT_IP:
        cloudflare_ip = _normalized_ip(request.META.get("HTTP_CF_CONNECTING_IP"))
        if cloudflare_ip:
            return cloudflare_ip
    if settings.USE_X_FORWARDED_FOR:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")
        proxy_count = settings.REST_FRAMEWORK.get("NUM_PROXIES")
        if proxy_count and len(forwarded) >= proxy_count:
            client = _normalized_ip(forwarded[-proxy_count])
            if client:
                return client
    return _normalized_ip(request.META.get("REMOTE_ADDR"))


def log_action(request, action, instance, changes=None):
    user = request.user if request.user.is_authenticated else None
    AuditLog.objects.create(
        user=user,
        # School par hua action bhi usi school ke audit log me dikhe
        school_id=getattr(instance, "school_id", None) or (instance.pk if instance.__class__.__name__ == "School" else None),
        action=action,
        model=instance.__class__.__name__,
        object_id=str(instance.pk),
        changes=changes or {},
        ip_address=get_client_ip(request),
    )


def record_security_event(request, kind, *, email="", user=None, details=None):
    """Record a safe security signal; callers must never pass secrets."""
    return SecurityEvent.objects.create(
        kind=kind,
        email=(email or "").strip().lower()[:254],
        user=user,
        school_id=getattr(user, "school_id", None) if user else None,
        ip_address=get_client_ip(request),
        details=details or {},
    )

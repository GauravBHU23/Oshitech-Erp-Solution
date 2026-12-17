import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.core.models import BaseModel


class SubscriptionStatus(models.TextChoices):
    PENDING = "pending", "Pending payment"
    ACTIVE = "active", "Active"
    GRACE = "grace", "Grace period"
    EXPIRED = "expired", "Expired"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"


class SchoolSubscription(BaseModel):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.CharField(max_length=20)
    status = models.CharField(max_length=20, choices=SubscriptionStatus.choices, default=SubscriptionStatus.PENDING, db_index=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR")
    starts_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    grace_until = models.DateTimeField(null=True, blank=True)
    cashfree_subscription_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    cashfree_session_id = models.TextField(blank=True)
    last_payment_id = models.CharField(max_length=100, blank=True)
    last_reminder_sent_on = models.DateField(null=True, blank=True)
    provider_payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["school", "status", "expires_at"])]

    def __str__(self):
        return f"{self.school.code} · {self.plan} · {self.status}"

    def refresh_status(self, now=None):
        if self.status not in {SubscriptionStatus.ACTIVE, SubscriptionStatus.GRACE} or not self.expires_at:
            return self.status
        now = now or timezone.now()
        if now <= self.expires_at:
            return SubscriptionStatus.ACTIVE
        if self.grace_until and now <= self.grace_until:
            return SubscriptionStatus.GRACE
        return SubscriptionStatus.EXPIRED


class SubscriptionCheckout(BaseModel):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="subscription_checkouts")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="subscription_checkouts")
    plan = models.CharField(max_length=20)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=SubscriptionStatus.choices, default=SubscriptionStatus.PENDING, db_index=True)
    cashfree_subscription_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    cashfree_session_id = models.TextField(blank=True)
    payment_id = models.CharField(max_length=100, blank=True)
    provider_payload = models.JSONField(default=dict, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.school.code} · {self.plan} · {self.status}"

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [("accounts", "0009_adminauthenticator_user_family_alert_channel_and_more"), ("schools", "0001_initial")]
    operations = [
        migrations.CreateModel(
            name="SchoolSubscription",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("plan", models.CharField(max_length=20)),
                ("status", models.CharField(choices=[("pending", "Pending payment"), ("active", "Active"), ("grace", "Grace period"), ("expired", "Expired"), ("failed", "Failed"), ("cancelled", "Cancelled")], db_index=True, default="pending", max_length=20)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=10)),
                ("currency", models.CharField(default="INR", max_length=3)),
                ("starts_at", models.DateTimeField(blank=True, null=True)),
                ("expires_at", models.DateTimeField(blank=True, db_index=True, null=True)),
                ("grace_until", models.DateTimeField(blank=True, null=True)),
                ("cashfree_subscription_id", models.CharField(blank=True, max_length=100, null=True, unique=True)),
                ("cashfree_session_id", models.TextField(blank=True)),
                ("last_payment_id", models.CharField(blank=True, max_length=100)),
                ("last_reminder_sent_on", models.DateField(blank=True, null=True)),
                ("provider_payload", models.JSONField(blank=True, default=dict)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="subscriptions", to="schools.school")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="SubscriptionCheckout",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("plan", models.CharField(max_length=20)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=10)),
                ("status", models.CharField(choices=[("pending", "Pending payment"), ("active", "Active"), ("grace", "Grace period"), ("expired", "Expired"), ("failed", "Failed"), ("cancelled", "Cancelled")], db_index=True, default="pending", max_length=20)),
                ("cashfree_subscription_id", models.CharField(blank=True, max_length=100, null=True, unique=True)),
                ("cashfree_session_id", models.TextField(blank=True)),
                ("payment_id", models.CharField(blank=True, max_length=100)),
                ("provider_payload", models.JSONField(blank=True, default=dict)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("requested_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="subscription_checkouts", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="subscription_checkouts", to="schools.school")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(model_name="schoolsubscription", index=models.Index(fields=["school", "status", "expires_at"], name="subscriptio_school__cbb758_idx")),
    ]

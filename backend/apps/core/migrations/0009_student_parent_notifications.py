import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0008_studentparentnotificationread"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("schools", "0001_initial"),
    ]

    operations = [
        migrations.DeleteModel(name="StudentParentNotificationRead"),
        migrations.CreateModel(
            name="StudentParentNotification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_key", models.CharField(max_length=100)),
                ("kind", models.CharField(max_length=20)),
                ("title", models.CharField(max_length=200)),
                ("body", models.CharField(max_length=500)),
                ("href", models.CharField(max_length=200)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
                ("email_sent_at", models.DateTimeField(blank=True, null=True)),
                ("email_attempts", models.PositiveSmallIntegerField(default=0)),
                ("email_error", models.CharField(blank=True, max_length=200)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="student_parent_notifications", to="schools.school")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="student_parent_notifications", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(
            model_name="studentparentnotification",
            constraint=models.UniqueConstraint(fields=("user", "event_key"), name="uniq_user_notification_event"),
        ),
        migrations.AddIndex(
            model_name="studentparentnotification",
            index=models.Index(fields=["user", "created_at"], name="notif_user_created_idx"),
        ),
        migrations.AddIndex(
            model_name="studentparentnotification",
            index=models.Index(fields=["email_sent_at", "email_attempts"], name="notif_email_pending_idx"),
        ),
    ]

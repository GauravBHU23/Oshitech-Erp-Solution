import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0007_supportrequest_demo_category"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="StudentParentNotificationRead",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_key", models.CharField(max_length=100)),
                ("read_at", models.DateTimeField(auto_now_add=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notification_reads", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddConstraint(
            model_name="studentparentnotificationread",
            constraint=models.UniqueConstraint(fields=("user", "event_key"), name="uniq_user_notification_read"),
        ),
        migrations.AddIndex(
            model_name="studentparentnotificationread",
            index=models.Index(fields=["user", "read_at"], name="notif_read_user_time_idx"),
        ),
    ]

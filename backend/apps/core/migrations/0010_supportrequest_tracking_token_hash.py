from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0009_student_parent_notifications")]

    operations = [
        migrations.AddField(
            model_name="supportrequest",
            name="tracking_token_hash",
            field=models.CharField(blank=True, db_index=True, default="", max_length=64),
        ),
    ]

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("stre", "0014_registration_demographics")]

    operations = [
        migrations.AlterField(
            model_name="streemailotp",
            name="expires_at",
            field=models.DateTimeField(db_index=True),
        ),
        migrations.AlterField(
            model_name="strecaptcha",
            name="expires_at",
            field=models.DateTimeField(db_index=True),
        ),
    ]

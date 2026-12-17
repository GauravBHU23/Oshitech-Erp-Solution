from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("campus", "0007_parentteacherappointment")]
    operations = [
        migrations.AddField(
            model_name="librarybook",
            name="barcode",
            field=models.CharField(blank=True, db_index=True, max_length=64),
        ),
    ]

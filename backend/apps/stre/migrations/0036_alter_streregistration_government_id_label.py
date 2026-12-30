from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("stre", "0035_alter_streregistration_id_proof_type")]

    operations = [
        migrations.AlterField(
            model_name="streregistration",
            name="id_proof_type",
            field=models.CharField(
                blank=True,
                choices=[
                    ("school_id", "School ID Card"),
                    ("college_id", "College ID Card"),
                    ("aadhaar", "Aadhaar"),
                    ("government_id", "Other Government ID Card"),
                ],
                default="",
                max_length=20,
            ),
        ),
    ]

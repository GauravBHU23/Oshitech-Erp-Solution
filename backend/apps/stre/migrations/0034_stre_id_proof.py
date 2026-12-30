from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("stre", "0033_exam_warnings")]

    operations = [
        migrations.AddField(
            model_name="streregistration",
            name="id_proof_type",
            field=models.CharField(blank=True, choices=[("school_id", "School ID"), ("college_id", "College ID Card"), ("aadhaar", "Aadhaar"), ("government_id", "Other Government ID")], default="", max_length=20),
        ),
        migrations.AddField(
            model_name="streregistration",
            name="id_proof_number_encrypted",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="streregistration",
            name="id_proof_number_last4",
            field=models.CharField(blank=True, default="", max_length=4),
        ),
    ]

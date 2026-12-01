from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("accounts", "0007_password_reset_otp")]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("super_admin", "Super Admin"),
                    ("school_admin", "School Admin"),
                    ("teacher", "Teacher"),
                    ("student", "Student"),
                    ("parent", "Parent"),
                    ("exam_controller", "Exam Controller"),
                    ("stre_admin", "Exam Portal Admin"),
                ],
                default="student",
                max_length=20,
            ),
        ),
    ]

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("accounts", "0010_alter_user_role")]
    operations = [migrations.AlterField(
        model_name="registrationrequest", name="school",
        field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                                related_name="registration_requests", to="schools.school"),
    )]

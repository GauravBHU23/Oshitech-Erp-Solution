from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("core", "0006_supportrequest_chat_closed_at")]

    operations = [
        migrations.AlterField(
            model_name="supportrequest",
            name="category",
            field=models.CharField(
                choices=[
                    ("login", "Login problem"),
                    ("bug", "Website issue"),
                    ("account", "Account help"),
                    ("question", "Question"),
                    ("admission", "Admission enquiry"),
                    ("contact", "Contact / general enquiry"),
                    ("fees", "Fees enquiry"),
                    ("demo", "Book a demo"),
                    ("other", "Other"),
                ],
                max_length=20,
            ),
        ),
    ]

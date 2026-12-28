from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("stre", "0030_exam_online_exam_open")]

    operations = [
        migrations.AddField(
            model_name="streexam",
            name="admit_card_open",
            field=models.BooleanField(default=False, help_text="Admin switch: the public Admit Card link is shown on the website only while this is on"),
        ),
    ]

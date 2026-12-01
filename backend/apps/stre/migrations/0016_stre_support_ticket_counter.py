from django.db import migrations, models


def seed_ticket_counter(apps, schema_editor):
    Ticket = apps.get_model("stre", "StreSupportTicket")
    Counter = apps.get_model("stre", "StreSupportTicketCounter")
    using = schema_editor.connection.alias
    highest = 0
    for ticket_no in Ticket.objects.using(using).values_list("ticket_no", flat=True).iterator():
        suffix = ticket_no.rsplit("-", 1)[-1]
        if suffix.isdigit():
            highest = max(highest, int(suffix))
    Counter.objects.using(using).create(name="tickets", next_value=highest + 1)


def clear_ticket_counter(apps, schema_editor):
    apps.get_model("stre", "StreSupportTicketCounter").objects.using(schema_editor.connection.alias).filter(name="tickets").delete()


class Migration(migrations.Migration):

    dependencies = [("stre", "0015_otp_captcha_expiry_indexes")]

    operations = [
        migrations.CreateModel(
            name="StreSupportTicketCounter",
            fields=[
                ("name", models.CharField(max_length=20, primary_key=True, serialize=False)),
                ("next_value", models.PositiveBigIntegerField(default=1)),
            ],
        ),
        migrations.RunPython(seed_ticket_counter, clear_ticket_counter),
    ]

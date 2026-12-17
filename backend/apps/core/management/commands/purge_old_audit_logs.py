from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.core.models import AuditLog


class Command(BaseCommand):
    help = "Safely review or purge audit logs older than a retention period."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=730)
        parser.add_argument("--execute", action="store_true", help="Actually delete records; default is dry-run.")

    def handle(self, *args, **options):
        days = options["days"]
        if days < 90:
            raise CommandError("Audit retention cannot be shorter than 90 days.")
        cutoff = timezone.now() - timedelta(days=days)
        qs = AuditLog.objects.filter(created_at__lt=cutoff)
        count = qs.count()
        if not options["execute"]:
            self.stdout.write(self.style.WARNING(f"Dry run: {count} audit logs older than {days} days would be removed."))
            return
        deleted, _ = qs.delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} old audit records."))

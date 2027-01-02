from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand

from apps.accounts.sessions import rotate_server_boot_id


class Command(BaseCommand):
    help = "Invalidate all active portal and Django admin sessions (run on server start/stop)."

    def handle(self, *args, **options):
        rotate_server_boot_id()
        deleted, _ = Session.objects.all().delete()
        self.stdout.write(
            self.style.SUCCESS(f"Rotated server boot ID and cleared {deleted} Django admin session(s).")
        )

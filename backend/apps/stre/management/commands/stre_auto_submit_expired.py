"""Cron ke liye: online exam sessions jinka time khatam ho gaya but candidate ne submit nahi kiya,
unhe auto-submit + grade karo. Production me har minute: * * * * * python manage.py stre_auto_submit_expired"""
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone
import time
from pathlib import Path

from apps.stre import exam_engine


class Command(BaseCommand):
    help = "Auto-submit and grade STRE online exam sessions whose time is over."

    def add_arguments(self, parser):
        parser.add_argument("--watch", action="store_true", help="Run every minute until stopped.")
        parser.add_argument("--heartbeat", type=Path, help="Record completion of the latest sweep.")

    def handle(self, *args, **options):
        while True:
            if options["watch"]:
                close_old_connections()
            try:
                count = exam_engine.auto_submit_expired()
                self.stdout.write(f"{timezone.now().isoformat()} Auto-submitted {count} expired session(s).")
                self.stdout.flush()
                if options["heartbeat"]:
                    options["heartbeat"].write_text(str(time.time()), encoding="utf-8")
            finally:
                if options["watch"]:
                    close_old_connections()
            if not options["watch"]:
                return
            time.sleep(60)

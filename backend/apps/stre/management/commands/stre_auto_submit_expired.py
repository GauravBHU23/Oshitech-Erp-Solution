"""Cron ke liye: online exam sessions jinka time khatam ho gaya but candidate ne submit nahi kiya,
unhe auto-submit + grade karo. Production me har minute: * * * * * python manage.py stre_auto_submit_expired"""
from django.core.management.base import BaseCommand

from apps.stre import exam_engine


class Command(BaseCommand):
    help = "Auto-submit and grade STRE online exam sessions whose time is over."

    def handle(self, *args, **options):
        count = exam_engine.auto_submit_expired()
        self.stdout.write(f"Auto-submitted {count} expired session(s).")

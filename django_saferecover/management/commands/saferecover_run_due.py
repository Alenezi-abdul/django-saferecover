"""Apply password resets whose waiting period has ended.

Run every few minutes from cron / Task Scheduler / Celery beat:

    python manage.py saferecover_run_due
"""
from django.core.management.base import BaseCommand

from django_saferecover import get_recover


class Command(BaseCommand):
    help = "Apply due (waited-out) password resets."

    def handle(self, *args, **opts):
        n = get_recover().run_due()
        self.stdout.write(self.style.SUCCESS(f"Applied {n} due reset(s)."))

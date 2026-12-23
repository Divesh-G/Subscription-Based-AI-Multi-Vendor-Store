"""Run every few minutes (or daily) from cron / Task Scheduler:
    python manage.py expire_unpaid
Cancels online orders that stayed unpaid longer than PAYMENT_TIMEOUT_MINUTES and puts their stock back.
"""
from django.core.management.base import BaseCommand

from apps.payments.services import expire_unpaid


class Command(BaseCommand):
    help = "Cancel online orders that were never paid, after checking with the gateway."

    def handle(self, *args, **options):
        cancelled = expire_unpaid()
        for c in cancelled:
            self.stdout.write(f"cancelled {c.number}")
        self.stdout.write(self.style.SUCCESS(f"{len(cancelled)} unpaid checkout(s) cancelled"))

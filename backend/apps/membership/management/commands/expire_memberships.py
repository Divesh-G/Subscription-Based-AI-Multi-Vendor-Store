"""Run once a day (cron / Windows Task Scheduler):
    python manage.py expire_memberships
Trials and paid periods that have ended go back to Free.
"""
from django.core.management.base import BaseCommand

from apps.membership.services import expire_due


class Command(BaseCommand):
    help = "Return ended Plus trials and periods to Free."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"{expire_due()} membership(s) returned to Free"))

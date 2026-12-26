"""python manage.py refresh_trust : recompute every approved shop's Trust Score. Run once a day."""
from django.core.management.base import BaseCommand

from apps.trust import services


class Command(BaseCommand):
    help = "Recompute the Trust Score of every approved shop (schedule daily)."

    def handle(self, *args, **opts):
        rows = services.refresh_all()
        self.stdout.write(f"Trust Score refreshed for {len(rows)} shop(s).")

"""Optional vendor plans. Run once a day next to expire_memberships:
    python manage.py expire_vendor_plans
Paid periods that have ended become expired (does nothing while VENDOR_PLANS_ENABLED is off).
"""
from django.core.management.base import BaseCommand

from apps.vendors import plans


class Command(BaseCommand):
    help = "Mark ended vendor plan periods as expired."

    def handle(self, *args, **options):
        if not plans.enabled():
            self.stdout.write("VENDOR_PLANS_ENABLED is off; nothing to do")
            return
        self.stdout.write(self.style.SUCCESS(f"{plans.expire_due()} vendor plan(s) expired"))

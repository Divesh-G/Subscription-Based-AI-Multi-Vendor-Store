"""Optional vendor plans: add the starting plans if they do not exist yet (safe to run again).

    python manage.py seed_vendor_plans            add the plans
    python manage.py seed_vendor_plans --grant 30 also give every approved shop 30 free days,
                                                  so switching VENDOR_PLANS_ENABLED on hides nobody overnight

The prices are PLACEHOLDERS from docs/PROJECT.md (Rs. 1,500 a month, Rs. 15,000 a year, 500 listings).
Change them in the admin area (A4) once the supervisor confirms; this command never overwrites them.
"""
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.vendors import plans
from apps.vendors.models import Vendor, VendorPlan

PLANS = [
    {"code": "monthly", "name": "Monthly", "price": Decimal("1500"), "period_days": 30, "listing_limit": 500, "sort": 1},
    {"code": "yearly", "name": "Yearly", "price": Decimal("15000"), "period_days": 365, "listing_limit": 500, "sort": 0},
]


class Command(BaseCommand):
    help = "Add the starting vendor plans (placeholder prices); optionally grant approved shops free days."

    def add_arguments(self, parser):
        parser.add_argument("--grant", type=int, default=0, help="Free days for every approved shop")

    def handle(self, *args, **options):
        for p in PLANS:
            _, made = VendorPlan.objects.get_or_create(code=p["code"], defaults=p)
            self.stdout.write(f"{'added' if made else 'kept'} vendor plan {p['code']}")
        if options["grant"] > 0:
            first = VendorPlan.objects.filter(is_active=True).order_by("period_days").first()
            shops = Vendor.objects.filter(status=Vendor.Status.ACTIVE)
            for shop in shops:
                plans.grant(shop, first, options["grant"])
            plans.changed()
            self.stdout.write(f"gave {shops.count()} shop(s) {options['grant']} free days")

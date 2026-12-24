"""Create the starting Plus plans and member coupon if they do not exist yet (safe to run again).

The prices are PLACEHOLDERS from the design (docs/PROJECT.md: prices are undecided).
Change them in the admin area (A4) once they are confirmed; this command never overwrites them.
"""
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.membership.models import PlusPlan
from apps.orders.models import Coupon

PLANS = [
    {"code": "monthly", "name": "Monthly", "price": Decimal("250"), "period_days": 30, "trial_days": 7, "sort": 1},
    {"code": "yearly", "name": "Yearly", "price": Decimal("2500"), "period_days": 365, "trial_days": 7, "sort": 0},
]
COUPONS = [
    {"code": "PLUS10", "description": "10% off for Plus members", "kind": "percent", "value": Decimal("10"),
     "audience": "plus", "max_discount": Decimal("500"), "per_user_limit": 3},
    {"code": "WELCOME", "description": "Rs. 200 off your first order", "kind": "flat", "value": Decimal("200"),
     "audience": "new", "min_subtotal": Decimal("1000")},
]


class Command(BaseCommand):
    help = "Add the starting Plus plans (placeholder prices) and coupons."

    def handle(self, *args, **options):
        for p in PLANS:
            _, made = PlusPlan.objects.get_or_create(code=p["code"], defaults=p)
            self.stdout.write(f"{'added' if made else 'kept'} plan {p['code']}")
        for c in COUPONS:
            _, made = Coupon.objects.get_or_create(code=c["code"], defaults={**c, "valid_from": date.today()})
            self.stdout.write(f"{'added' if made else 'kept'} coupon {c['code']}")

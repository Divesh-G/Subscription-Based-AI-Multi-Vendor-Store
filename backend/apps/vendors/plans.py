"""Optional vendor plans: a shop pays a monthly or yearly plan to sell (VENDOR_PLANS_ENABLED).

While the setting is off (the default, until the supervisor confirms) every function here says
"selling is allowed" and nothing changes for anyone.

When it is on:
    apply (chooses a plan, status pending) --admin approves--> pays a period --> active
    active --period end passes--> expired: products stay saved but are not shown in the store
Paying adds time on top of what is left, the same rule as Plus (apps/membership/lifecycle.py):
    new_end = max(now, current_end) + period_days
A shop may have at most plan.listing_limit products live or held for a check at one time.
"""
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.membership import lifecycle as lc

from .models import Vendor, VendorPlan, VendorPlanPurchase, VendorSubscription


class PlanError(Exception):
    def __init__(self, message, field="plan"):
        super().__init__(message)
        self.field = field


def enabled():
    return bool(getattr(settings, "VENDOR_PLANS_ENABLED", False))


def is_paid(sub, now=None):
    """Paid and the period has not ended."""
    now = now or timezone.now()
    return bool(sub) and sub.status == VendorSubscription.Status.ACTIVE and sub.current_period_end is not None \
        and sub.current_period_end > now


def subscription(vendor):
    return VendorSubscription.objects.select_related("plan").filter(vendor=vendor).first()


def can_sell(vendor, now=None):
    """True when the setting is off, or the shop has a paid period running."""
    return not enabled() or is_paid(subscription(vendor), now)


def selling_filter(prefix="vendor__", now=None):
    """Q() for products/shops that may be shown in the store (everything while the setting is off)."""
    if not enabled():
        return Q()
    now = now or timezone.now()
    return Q(**{f"{prefix}plan__status": VendorSubscription.Status.ACTIVE, f"{prefix}plan__current_period_end__gt": now})


def listings_used(vendor, exclude_id=None):
    from apps.catalog.models import Product
    qs = Product.objects.filter(vendor=vendor, status__in=[Product.Status.ACTIVE, Product.Status.FLAGGED])
    return qs.exclude(pk=exclude_id).count() if exclude_id else qs.count()


def publish_problem(vendor, product_id=None, now=None):
    """Why this shop may not put one more product live, or None."""
    if not enabled():
        return None
    sub = subscription(vendor)
    if not is_paid(sub, now):
        return "Pay for your plan to start selling. Your products are saved as drafts until then."
    if sub.plan and listings_used(vendor, product_id) >= sub.plan.listing_limit:
        return f"Your {sub.plan.name} plan allows {sub.plan.listing_limit} live products. Move one to draft first."
    return None


def active_plan(plan_id):
    plan = VendorPlan.objects.filter(pk=plan_id, is_active=True).first()
    if not plan:
        raise PlanError("Choose one of the plans on offer.")
    return plan


def choose(vendor, plan):
    """At apply time: remember the plan; nothing is paid before the admin approves the shop."""
    sub, _ = VendorSubscription.objects.get_or_create(vendor=vendor, defaults={"plan": plan})
    if sub.plan_id != plan.pk and not is_paid(sub):
        sub.plan = plan
        sub.save(update_fields=["plan", "updated_at"])
    return sub


def buy(vendor, plan):
    """An unpaid purchase of one period at today's price. Only approved shops pay."""
    if vendor.status != Vendor.Status.ACTIVE:
        raise PlanError("You can pay once our team has approved your shop.")
    return VendorPlanPurchase.objects.create(vendor=vendor, plan=plan, amount=plan.price, period_days=plan.period_days)


@transaction.atomic
def activate_purchase(purchase_id, now=None):
    """Called once a payment is verified. Adds period_days on top of the time left."""
    now = now or timezone.now()
    purchase = VendorPlanPurchase.objects.select_for_update().get(pk=purchase_id)
    if purchase.status == VendorPlanPurchase.Status.PAID:
        return purchase  # a second callback changes nothing
    purchase.status, purchase.paid_at = VendorPlanPurchase.Status.PAID, now
    purchase.save(update_fields=["status", "paid_at"])
    sub, _ = VendorSubscription.objects.select_for_update().get_or_create(vendor=purchase.vendor)
    current = sub.current_period_end if is_paid(sub, now) else None
    sub.plan, sub.status = purchase.plan, VendorSubscription.Status.ACTIVE
    sub.current_period_end = lc.extend(current, now, purchase.period_days)
    sub.save()
    changed()
    return purchase


def grant(vendor, plan, days, now=None):
    """Admin/command: give a shop free time (e.g. existing shops when the setting is switched on)."""
    now = now or timezone.now()
    sub, _ = VendorSubscription.objects.get_or_create(vendor=vendor, defaults={"plan": plan})
    current = sub.current_period_end if is_paid(sub, now) else None
    sub.plan = sub.plan or plan
    sub.status, sub.current_period_end = VendorSubscription.Status.ACTIVE, lc.extend(current, now, days)
    sub.save()
    return sub


def expire_due(now=None):
    """Daily job: mark ended periods as expired. Returns how many."""
    now = now or timezone.now()
    n = VendorSubscription.objects.filter(status=VendorSubscription.Status.ACTIVE, current_period_end__lte=now).update(
        status=VendorSubscription.Status.EXPIRED)
    if n:
        changed()
    return n


def changed():
    """Which shops are visible changed: the search index and recommender must not show stale products."""
    from apps.recommend import services as recommend
    from apps.search import services as search
    search.invalidate()
    recommend.reset()


def summary(vendor, now=None):
    """For the dashboard and the plan page."""
    now = now or timezone.now()
    sub = subscription(vendor)
    paid = is_paid(sub, now)
    plan = sub.plan if sub else None
    return {
        "enabled": enabled(),
        "status": ("active" if paid else ("expired" if sub and sub.current_period_end else "unpaid")) if sub else "none",
        "plan": {"id": plan.id, "code": plan.code, "name": plan.name, "listing_limit": plan.listing_limit} if plan else None,
        "period_end": sub.current_period_end if sub else None,
        "days_left": lc.days_left(sub.current_period_end, now) if paid else 0,
        "listings_used": listings_used(vendor),
        "can_sell": not enabled() or paid,
    }

"""Plus membership actions. Every change of a membership goes through here.

Rules are in lifecycle.py; prices and lengths come from PlusPlan rows (admin-editable).
Buying a period creates a PlusPurchase that is paid online through apps/payments;
the membership is extended only when payments verifies that payment (activate_purchase).
"""
from django.db import transaction
from django.utils import timezone

from . import lifecycle as lc
from .models import PlusMembership, PlusPlan, PlusPurchase


class PlusError(Exception):
    def __init__(self, message, field="detail"):
        super().__init__(message)
        self.field = field


def membership(user):
    return PlusMembership.objects.filter(user=user).select_related("plan").first()


def is_plus(user, now=None):
    """True while the customer has Plus benefits (trial, paid, or cancelled but not ended yet)."""
    if not getattr(user, "is_authenticated", False):
        return False
    m = membership(user)
    return bool(m) and lc.is_member(m.status, m.current_period_end, now or timezone.now())


def active_plan(plan_id):
    plan = PlusPlan.objects.filter(pk=plan_id, is_active=True).first()
    if plan is None:
        raise PlusError("Choose a plan that is on offer.", "plan")
    return plan


@transaction.atomic
def start_trial(user, plan):
    now = timezone.now()
    m = PlusMembership.objects.select_for_update().filter(user=user).first()
    if not lc.can_start_trial(m.trial_used if m else False, m.status if m else "", m.current_period_end if m else None,
                              now, plan.trial_days):
        raise PlusError("The free trial is for new members only, once per account.")
    end = lc.trial_end(now, plan.trial_days)
    if m:
        m.plan, m.status, m.current_period_end, m.trial_used, m.cancelled_at = plan, "trial", end, True, None
        m.save()
        return m
    return PlusMembership.objects.create(user=user, plan=plan, status="trial", current_period_end=end, trial_used=True)


def buy(user, plan):
    """An unpaid purchase of one period at today's price. Payment starts in apps/payments."""
    return PlusPurchase.objects.create(user=user, plan=plan, amount=plan.price, period_days=plan.period_days)


@transaction.atomic
def activate_purchase(purchase_id, now=None):
    """Called once a payment for the purchase is verified. Adds period_days on top of the time left."""
    now = now or timezone.now()
    purchase = PlusPurchase.objects.select_for_update().get(pk=purchase_id)
    if purchase.status == PlusPurchase.Status.PAID:
        return purchase  # second callback: nothing to do
    purchase.status, purchase.paid_at = PlusPurchase.Status.PAID, now
    purchase.save(update_fields=["status", "paid_at"])
    m = PlusMembership.objects.select_for_update().filter(user=purchase.user).first()
    current_end = m.current_period_end if m and lc.is_member(m.status, m.current_period_end, now) else None
    end = lc.extend(current_end, now, purchase.period_days)
    if m:
        m.plan, m.status, m.current_period_end, m.cancelled_at = purchase.plan, "active", end, None
        m.save()
    else:
        PlusMembership.objects.create(user=purchase.user, plan=purchase.plan, status="active", current_period_end=end)
    return purchase


@transaction.atomic
def cancel(user):
    """Stop being Plus at the end of the current period. Nothing renews by itself, so nothing more is charged."""
    m = PlusMembership.objects.select_for_update().filter(user=user).first()
    if not m or not lc.is_member(m.status, m.current_period_end, timezone.now()):
        raise PlusError("You are not a Plus member.")
    if m.status == "cancelled":
        raise PlusError("Your Plus is already cancelled.")
    m.status, m.cancelled_at = "cancelled", timezone.now()
    m.save(update_fields=["status", "cancelled_at", "updated_at"])
    return m


def expire_due(now=None):
    """Daily job: memberships whose period has ended go back to Free (status expired). Returns how many."""
    now = now or timezone.now()
    return PlusMembership.objects.filter(status__in=lc.LIVE, current_period_end__lte=now).update(status="expired", updated_at=now)


def summary(user, now=None):
    """What C8 and C10 show about the customer's Plus."""
    now = now or timezone.now()
    m = membership(user)
    member = bool(m) and lc.is_member(m.status, m.current_period_end, now)
    first_plan = PlusPlan.objects.filter(is_active=True).first()
    return {
        "is_member": member,
        "status": (m.status if member else "free") if m else "free",
        "plan": {"id": m.plan.pk, "name": m.plan.name} if m and m.plan and member else None,
        "period_end": m.current_period_end if member else None,
        "days_left": lc.days_left(m.current_period_end, now) if member else 0,
        "can_start_trial": lc.can_start_trial(m.trial_used if m else False, m.status if m else "",
                                              m.current_period_end if m else None, now,
                                              first_plan.trial_days if first_plan else 0),
    }

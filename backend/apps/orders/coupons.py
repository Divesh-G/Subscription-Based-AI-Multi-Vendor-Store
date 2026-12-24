"""Coupon rules.

Discount on the bag subtotal (delivery is never discounted):
    percent:  d = min(subtotal * value / 100, max_discount)   (no cap if max_discount is empty)
    flat:     d = min(value, subtotal)
rounded down to the paisa, so the discount is never more than promised.

Split across shop orders in proportion to their subtotals (each shop carries its share):
    share_i = floor(d * subtotal_i / subtotal)   then the leftover paisa go to the largest shops,
so the shares always add up to exactly d.

A coupon applies when: active, today within valid_from..valid_to, subtotal >= min_subtotal,
the audience fits (everyone / Plus members / new customers = no earlier live order),
and the customer has used it fewer than per_user_limit times (cancelled checkouts do not count).
"""
from decimal import ROUND_DOWN, Decimal

from django.utils import timezone

from . import status as st

PAISA = Decimal("0.01")


class CouponError(Exception):
    pass


def discount_for(kind, value, subtotal, max_discount=None):
    """Rupees off a subtotal (see formula above)."""
    if subtotal <= 0:
        return Decimal("0.00")
    if kind == "percent":
        d = subtotal * value / 100
        if max_discount is not None:
            d = min(d, max_discount)
    else:
        d = value
    return min(d, subtotal).quantize(PAISA, rounding=ROUND_DOWN)


def split(discount, subtotals):
    """Share `discount` across shops in proportion to `subtotals` (list of Decimals). Shares sum to discount."""
    total = sum(subtotals, Decimal(0))
    if discount <= 0 or total <= 0:
        return [Decimal("0.00") for _ in subtotals]
    shares = [(discount * s / total).quantize(PAISA, rounding=ROUND_DOWN) for s in subtotals]
    left = int((discount - sum(shares, Decimal(0))) / PAISA)
    for i in sorted(range(len(subtotals)), key=lambda i: -subtotals[i])[:left]:
        shares[i] += PAISA
    return shares


def live_checkouts(user):
    """The customer's checkouts with at least one shop order not cancelled."""
    from .models import Checkout

    return Checkout.objects.filter(user=user, orders__status__in=[s for s in st.STEPS]).distinct()


def check(coupon, user, subtotal, is_plus, today=None):
    """Raise CouponError with a reason the customer can read, or return None if the coupon applies."""
    today = today or timezone.localdate()
    if not coupon.is_active or (coupon.valid_from and today < coupon.valid_from):
        raise CouponError("This code is not active.")
    if coupon.valid_to and today > coupon.valid_to:
        raise CouponError("This code has expired.")
    if coupon.audience == "plus" and not is_plus:
        raise CouponError("This code is for Plus members.")
    if coupon.audience == "new" and live_checkouts(user).exists():
        raise CouponError("This code is for your first order.")
    if subtotal < coupon.min_subtotal:
        raise CouponError(f"Spend at least Rs. {coupon.min_subtotal:,.0f} to use this code.")
    if live_checkouts(user).filter(coupon=coupon).count() >= coupon.per_user_limit:
        raise CouponError("You have already used this code.")


def find(code):
    from .models import Coupon

    coupon = Coupon.objects.filter(code=(code or "").strip().upper()).first()
    if coupon is None:
        raise CouponError("We do not know this code.")
    return coupon

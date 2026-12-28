"""Refunds for online payments whose shop orders were cancelled.

    refund_amount = sum(total of each cancelled shop order)   when the checkout was paid online
                  = 0                                          otherwise (cash on delivery, or never paid)
    refund due    = refund_amount - refunded_amount

A shop order's total already has its share of the coupon taken off and its delivery fee added,
so it is exactly what the customer paid for that order. Khalti and eSewa run in sandbox here, so
the money is sent back by hand; the admin then marks the refund done (A1 / admin refunds list).

It is recomputed whenever a shop order is cancelled and whenever a payment is verified, so a
payment that arrives after its order was already cancelled is owed back too.
"""
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from . import status as st
from .models import Checkout

ONLINE = {Checkout.PaymentMethod.KHALTI, Checkout.PaymentMethod.ESEWA}


def owed(payment_method, payment_status, cancelled_totals):
    """refund_amount for one checkout (formula above). Pure: no database."""
    if payment_method not in ONLINE or payment_status != Checkout.PaymentStatus.PAID:
        return Decimal("0.00")
    return sum((Decimal(t) for t in cancelled_totals), Decimal("0.00"))


@transaction.atomic
def update(checkout):
    """Recompute and save refund_amount. Returns the checkout."""
    checkout = Checkout.objects.select_for_update().get(pk=checkout.pk)
    cancelled = checkout.orders.filter(status=st.CANCELLED).values_list("total", flat=True)
    amount = owed(checkout.payment_method, checkout.payment_status, cancelled)
    if amount != checkout.refund_amount:
        checkout.refund_amount = amount
        checkout.save(update_fields=["refund_amount"])
    return checkout


def due():
    """Checkouts with money still to pay back, oldest first."""
    return Checkout.objects.filter(refund_amount__gt=F("refunded_amount")).order_by("created_at")


@transaction.atomic
def mark_refunded(checkout, admin):
    """Admin: the money has been sent back. refunded_amount catches up with refund_amount."""
    checkout = Checkout.objects.select_for_update().get(pk=checkout.pk)
    if checkout.refund_due <= 0:
        return checkout
    checkout.refunded_amount, checkout.refunded_at, checkout.refunded_by = checkout.refund_amount, timezone.now(), admin
    checkout.save(update_fields=["refunded_amount", "refunded_at", "refunded_by"])
    return checkout

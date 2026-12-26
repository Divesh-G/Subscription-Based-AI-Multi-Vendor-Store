"""Approval rules for vendor applications, kept out of the views so they are
easy to test and explain.

    apply:   (none | rejected) -> pending
    approve: pending -> active
    reject:  pending -> rejected (reason required)
"""
from django.db import transaction
from django.utils import timezone

from .models import Vendor


class TransitionError(Exception):
    """Raised when an application is not in a state that allows the action."""


def can_apply(user):
    """A vendor may apply if they have no shop yet or their last one was rejected."""
    shop = getattr(user, "vendor", None)
    return shop is None or shop.status == Vendor.Status.REJECTED


@transaction.atomic
def approve(vendor, admin):
    """pending -> active. Records who approved it and when."""
    if vendor.status != Vendor.Status.PENDING:
        raise TransitionError(f"Only waiting applications can be approved (this one is {vendor.status}).")
    now = timezone.now()
    vendor.status = Vendor.Status.ACTIVE
    vendor.approved_at = now
    vendor.reviewed_at = now
    vendor.reviewed_by = admin
    vendor.reject_reason = ""
    vendor.save(update_fields=["status", "approved_at", "reviewed_at", "reviewed_by", "reject_reason"])
    from apps.trust.services import refresh
    refresh(vendor)  # a new shop starts at the marketplace values, marked "New shop"
    return vendor


@transaction.atomic
def reject(vendor, admin, reason):
    """pending -> rejected. The reason is shown to the vendor so they can fix and re-apply."""
    reason = (reason or "").strip()
    if not reason:
        raise TransitionError("A reason is required to reject an application.")
    if vendor.status != Vendor.Status.PENDING:
        raise TransitionError(f"Only waiting applications can be rejected (this one is {vendor.status}).")
    vendor.status = Vendor.Status.REJECTED
    vendor.reviewed_at = timezone.now()
    vendor.reviewed_by = admin
    vendor.reject_reason = reason
    vendor.save(update_fields=["status", "reviewed_at", "reviewed_by", "reject_reason"])
    return vendor

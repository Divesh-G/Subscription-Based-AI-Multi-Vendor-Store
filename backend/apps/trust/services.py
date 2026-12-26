"""Algorithm 2 with the database: count each shop's orders and reviews, then core.compute().

Which orders count:
- orders: every order except those the system cancelled because online payment never arrived.
- delivered / ontime: Delivered orders; on time if delivered on or before promised_by (local date).
- vendor_cancelled: orders the shop cancelled.
- reply_minutes: for each order the shop acted on (Packed, or cancelled by the shop), minutes from
  when it could act (placed; for online payment, when the payment was verified) to that action.
- ratings: visible reviews of the shop (kept even if the product was deleted).
Recomputed by signals.py when an order or review of the shop changes, and for every shop daily
by `python manage.py refresh_trust` (the marketplace values move for everyone).
"""
from datetime import timedelta

from django.conf import settings
from django.db.models import Count, Min, Q, Sum
from django.utils import timezone

from apps.orders.models import Checkout, Order
from apps.payments.models import Payment
from apps.reviews.models import Review
from apps.vendors.models import Vendor

from . import core
from .models import VendorTrust


def counted_orders(vendor=None):
    qs = Order.objects.exclude(cancelled_by="system")
    return qs.filter(vendor=vendor) if vendor is not None else qs


def reply_minutes(orders):
    """Minutes from 'could act' to the shop's first action, for orders the shop acted on.
    Could act = placed, or for online payment the time the payment was verified (one query)."""
    acted = orders.filter(Q(packed_at__isnull=False) | Q(cancelled_by="vendor")).annotate(
        paid=Min("checkout__payments__verified_at", filter=Q(checkout__payments__status=Payment.Status.COMPLETED)),
    ).values_list("placed_at", "paid", "packed_at", "cancelled_at", "checkout__payment_method")
    out = []
    for placed, paid, packed, cancelled, method in acted:
        action = packed or cancelled
        start = max(placed, paid) if paid and method != Checkout.PaymentMethod.COD else placed
        if action and action >= start:
            out.append((action - start).total_seconds() / 60)
    return out


def ontime_count(delivered):
    return sum(1 for d, promised in delivered.values_list("delivered_at", "promised_by")
               if d and timezone.localdate(d) <= promised)


def vendor_stats(vendor):
    """The counts core.compute() needs, for one shop."""
    orders = counted_orders(vendor)
    delivered = orders.filter(status=Order.Status.DELIVERED)
    reviews = Review.objects.filter(vendor=vendor, is_hidden=False).aggregate(s=Sum("rating"), n=Count("id"))
    return {
        "ratings_sum": reviews["s"] or 0,
        "ratings_n": reviews["n"],
        "orders": orders.count(),
        "vendor_cancelled": orders.filter(cancelled_by="vendor").count(),
        "delivered": delivered.count(),
        "ontime": ontime_count(delivered),
        "reply_minutes": reply_minutes(orders),
    }


def market():
    """Marketplace values, pooled over all shops, for parts a shop has no data for yet."""
    start = settings.TRUST_START_VALUES
    orders = counted_orders()
    delivered = orders.filter(status=Order.Status.DELIVERED)
    ratings = Review.objects.filter(is_hidden=False).aggregate(s=Sum("rating"), n=Count("id"))
    n_orders, n_delivered = orders.count(), delivered.count()
    reply = core.median(reply_minutes(orders))
    return {
        "rating_mean": ratings["s"] / ratings["n"] if ratings["n"] else start["rating_mean"],
        "ontime": ontime_count(delivered) / n_delivered if n_delivered else start["ontime"],
        "noncancel": 1 - orders.filter(cancelled_by="vendor").count() / n_orders if n_orders else start["noncancel"],
        "response": core.response_part(reply, settings.TRUST_RESPONSE_TARGET_MINUTES) if reply is not None else start["response"],
    }


def compute(vendor, market_values=None):
    stats = vendor_stats(vendor)
    result = core.compute(
        stats, market_values or market(), settings.TRUST_WEIGHTS,
        prior=settings.TRUST_PRIOR_WEIGHT, target=settings.TRUST_RESPONSE_TARGET_MINUTES,
        new_below=settings.TRUST_NEW_SHOP_ORDERS, bands=settings.TRUST_BANDS,
    )
    stats["reply_minutes"] = len(stats["reply_minutes"])  # store how many, not every value
    return result, stats


def refresh(vendor, market_values=None):
    """Recompute, store today's row and copy the score to the shop. Returns the VendorTrust row."""
    result, stats = compute(vendor, market_values)
    row, _ = VendorTrust.objects.update_or_create(
        vendor=vendor, day=timezone.localdate(),
        defaults={"score": result["score"], "band": result["band"], "is_new": result["is_new"],
                  "components": result["components"], "stats": stats},
    )
    Vendor.objects.filter(pk=vendor.pk).update(trust_score=result["score"], trust_is_new=result["is_new"])
    vendor.trust_score, vendor.trust_is_new = result["score"], result["is_new"]
    return row


def refresh_all():
    """Every approved shop, with the marketplace values computed once."""
    values = market()
    return [refresh(v, values) for v in Vendor.objects.filter(status=Vendor.Status.ACTIVE)]


def current(vendor):
    """Latest stored row, computing it first if the shop has none yet."""
    return vendor.trust_history.first() or refresh(vendor)


def breakdown(vendor):
    """Score plus its parts, for the product page, storefront and V6. None before the first computation."""
    if vendor.status != Vendor.Status.ACTIVE:
        return None
    row = current(vendor)
    return {"score": row.score, "band": row.band, "is_new": row.is_new, "components": row.components,
            "computed_at": row.computed_at, "orders": row.stats.get("orders", 0), "reviews": row.stats.get("ratings_n", 0)}


TIPS = {
    "rating": "Ask happy customers to leave a review after delivery. A few reviews count less than many, so the score grows as reviews add up.",
    "ontime": "Deliver by the promised date and mark orders Delivered when they arrive.",
    "noncancel": "Keep stock numbers right so you do not have to cancel orders.",
    "response": "Pack or answer new orders quickly. Paid orders are timed from when payment arrives.",
}


def tips(components, weights=None):
    """Advice for the parts that lose the most points (weight x missing share), largest first, at most 3."""
    weights = weights or settings.TRUST_WEIGHTS
    loss = sorted(((weights[k] * (1 - c["value"]), k) for k, c in components.items() if not c["from_market"]), reverse=True)
    return [{"part": k, "points": round(100 * lost), "text": TIPS[k]} for lost, k in loss if lost >= 0.01][:3]


def trend(vendor, weeks=12):
    """One point per week (latest row of each week), oldest first, for the V6 line."""
    since = timezone.localdate() - timedelta(weeks=weeks)
    points = {}
    for row in vendor.trust_history.filter(day__gte=since).order_by("day"):
        points[row.day.isocalendar()[:2]] = {"day": row.day, "score": row.score}
    return list(points.values())

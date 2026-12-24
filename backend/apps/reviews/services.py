"""Review rules.

Who may review:  a customer who received the product, i.e. an OrderItem of theirs
                 whose shop order is Delivered. One review per customer and product.
Product rating:  rating_avg = (sum of visible ratings) / n,  rating_count = n
                 (hidden reviews are not counted). The Bayesian shop rating used by
                 the Trust Score is computed separately in apps/trust (Step 9).
"""
from django.db import transaction
from django.db.models import Avg, Count

from apps.orders import status as st
from apps.orders.models import OrderItem

from .models import Review


class ReviewError(Exception):
    def __init__(self, message, field="detail", code=400):
        super().__init__(message)
        self.field, self.code = field, code


def delivered_item(user, product):
    """The customer's first delivered purchase of this product, or None."""
    return (OrderItem.objects.filter(order__checkout__user=user, product=product, order__status=st.DELIVERED)
            .order_by("order__delivered_at", "id").first())


def review_state(user, product):
    """What C3 shows the customer: 'reviewed', 'can' (bought and delivered) or 'cannot'."""
    if not user.is_authenticated or user.role != "customer":
        return "cannot"
    if Review.objects.filter(user=user, product=product).exists():
        return "reviewed"
    return "can" if delivered_item(user, product) else "cannot"


def item_review_state(item):
    """For an order line on C7: 'reviewed', 'can' (delivered, not reviewed yet) or None."""
    if item.product_id is None or item.order.status != st.DELIVERED:
        return None
    done = Review.objects.filter(user_id=item.order.checkout.user_id, product_id=item.product_id).exists()
    return "reviewed" if done else "can"


def to_review(checkout):
    """How many delivered products of this checkout the customer has not reviewed yet (C10 'Review' link)."""
    product_ids = {i.product_id for o in checkout.orders.all() if o.status == st.DELIVERED
                   for i in o.items.all() if i.product_id}
    done = set(Review.objects.filter(user_id=checkout.user_id, product_id__in=product_ids).values_list("product_id", flat=True))
    return len(product_ids - done)


def refresh_rating(product):
    """Recompute the product's mean rating and count from its visible reviews."""
    if product is None:
        return
    agg = product.reviews.filter(is_hidden=False).aggregate(avg=Avg("rating"), n=Count("id"))
    product.rating_avg = round(agg["avg"] or 0, 2)
    product.rating_count = agg["n"]
    product.save(update_fields=["rating_avg", "rating_count"])


@transaction.atomic
def create_review(user, product, rating, text=""):
    if Review.objects.filter(user=user, product=product).exists():
        raise ReviewError("You have already reviewed this product. Edit your review instead.")
    item = delivered_item(user, product)
    if item is None:
        raise ReviewError("Only customers who received this product can review it.", code=403)
    review = Review.objects.create(product=product, vendor=product.vendor, user=user, order_item=item,
                                   rating=rating, text=text.strip())
    refresh_rating(product)
    return review


@transaction.atomic
def update_review(review, rating=None, text=None):
    if rating is not None:
        review.rating = rating
    if text is not None:
        review.text = text.strip()
    review.save(update_fields=["rating", "text", "updated_at"])
    refresh_rating(review.product)
    return review


@transaction.atomic
def delete_review(review):
    product = review.product
    review.delete()
    refresh_rating(product)


@transaction.atomic
def set_hidden(review, hidden):
    """Admin moderation: a hidden review stays stored but leaves the average."""
    review.is_hidden = hidden
    review.save(update_fields=["is_hidden"])
    refresh_rating(review.product)


def distribution(product):
    """How many visible reviews gave 5, 4, 3, 2 and 1 stars: {5: n5, ..., 1: n1}."""
    rows = product.reviews.filter(is_hidden=False).values("rating").annotate(n=Count("id"))
    counts = {r["rating"]: r["n"] for r in rows}
    return {star: counts.get(star, 0) for star in (5, 4, 3, 2, 1)}


def reviewer_label(review):
    """'Anita S., Lalitpur': first name, initial of the last name, district of the delivery. No email or phone."""
    parts = (review.user.name or "Customer").split()
    name = parts[0] + (f" {parts[-1][0]}." if len(parts) > 1 else "")
    district = ""
    if review.order_item_id:
        district = review.order_item.order.checkout.address.get("district", "")
    return f"{name}, {district}" if district else name

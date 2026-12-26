"""Record interactions where they happen: bag adds, orders and reviews. Views are recorded by the
product page view (record_view), because a GET does not save anything we could listen to."""
from django.db.models.signals import post_delete, post_save
from django.utils import timezone


def is_customer(user):
    return getattr(user, "role", None) == "customer"


def on_cart_item(sender, instance, created, **kwargs):
    from .models import Interaction
    user = instance.cart.user
    if created and is_customer(user):
        Interaction.objects.create(user=user, product_id=instance.product_id, kind="cart", ts=timezone.now())


def on_order_item(sender, instance, created, **kwargs):
    from .models import Interaction
    user = instance.order.checkout.user
    if created and instance.product_id and is_customer(user):
        Interaction.objects.create(user=user, product_id=instance.product_id, kind="order", ts=timezone.now())


def on_review(sender, instance, **kwargs):
    """One rating interaction per customer and product, kept equal to the review's stars."""
    from .models import Interaction
    if instance.product_id is None:
        return
    Interaction.objects.update_or_create(
        user_id=instance.user_id, product_id=instance.product_id, kind="rating",
        defaults={"value": instance.rating, "ts": timezone.now()},
    )


def on_review_deleted(sender, instance, **kwargs):
    from .models import Interaction
    if instance.product_id:
        Interaction.objects.filter(user_id=instance.user_id, product_id=instance.product_id, kind="rating").delete()


def connect():
    from apps.orders.models import CartItem, OrderItem
    from apps.reviews.models import Review
    post_save.connect(on_cart_item, sender=CartItem, dispatch_uid="rec-cart")
    post_save.connect(on_order_item, sender=OrderItem, dispatch_uid="rec-order")
    post_save.connect(on_review, sender=Review, dispatch_uid="rec-review")
    post_delete.connect(on_review_deleted, sender=Review, dispatch_uid="rec-review-del")

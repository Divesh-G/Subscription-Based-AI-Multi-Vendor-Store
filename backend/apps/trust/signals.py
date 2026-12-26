"""Recompute a shop's Trust Score when one of its orders or reviews changes."""
from django.db.models.signals import post_delete, post_save


def recompute(sender, instance, **kwargs):
    from apps.vendors.models import Vendor
    from . import services
    vendor = Vendor.objects.filter(pk=instance.vendor_id).first()
    if vendor is not None:
        services.refresh(vendor)


def connect():
    from apps.orders.models import Order
    from apps.reviews.models import Review
    for model in (Order, Review):
        post_save.connect(recompute, sender=model, dispatch_uid=f"trust-{model.__name__}-save")
        post_delete.connect(recompute, sender=model, dispatch_uid=f"trust-{model.__name__}-del")

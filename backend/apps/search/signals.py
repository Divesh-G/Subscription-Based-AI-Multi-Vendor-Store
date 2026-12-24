"""Throw the search index away when anything it is built from changes."""
from django.db.models.signals import post_delete, post_save

from . import services


def connect():
    from apps.catalog.models import Category, Product
    from apps.vendors.models import Vendor
    from .models import Synonym
    for model in (Product, Category, Vendor, Synonym):
        post_save.connect(services.invalidate, sender=model, dispatch_uid=f"search-{model.__name__}-save")
        post_delete.connect(services.invalidate, sender=model, dispatch_uid=f"search-{model.__name__}-del")

"""The small Trust badge shown next to a shop name. No model imports, so any app can use it."""
from django.conf import settings

from . import core


def badge(vendor):
    """{score, band, is_new} from the score copied onto the shop, or None before the first computation."""
    if vendor is None or vendor.trust_score is None:
        return None
    return {"score": vendor.trust_score, "band": core.band(vendor.trust_score, *settings.TRUST_BANDS),
            "is_new": vendor.trust_is_new}


def brief(vendor):
    """shop_name, slug and the badge: how every API names a shop."""
    return {"shop_name": vendor.shop_name, "slug": vendor.slug, "trust": badge(vendor)}

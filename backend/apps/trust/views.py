"""GET vendor/trust-score/ : V6, the shop's own Trust Score with parts, trend and tips."""
from django.conf import settings
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsApprovedVendor

from . import services


class MyTrustView(APIView):
    """score, band, is_new, components (value 0..1, shown, weight, from_market), trend [{day, score}]
    for the last 12 weeks, tips (largest point losses first) and the settings used."""

    permission_classes = [IsApprovedVendor]

    def get(self, request):
        shop = request.user.vendor
        data = services.breakdown(shop)
        data.update({
            "trend": services.trend(shop),
            "tips": services.tips(data["components"]),
            "settings": {"bands": settings.TRUST_BANDS, "new_shop_orders": settings.TRUST_NEW_SHOP_ORDERS,
                         "response_target_minutes": settings.TRUST_RESPONSE_TARGET_MINUTES,
                         "prior_weight": settings.TRUST_PRIOR_WEIGHT},
        })
        return Response(data)

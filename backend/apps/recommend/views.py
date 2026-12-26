"""GET recommendations/?for=home  |  GET recommendations/?for=product&product=:slug"""
from django.shortcuts import get_object_or_404
from rest_framework import permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.serializers import ProductCardSerializer
from apps.catalog.views import public_products

from . import services


def cards(ids, request):
    found = {p.id: p for p in public_products().filter(id__in=ids)}
    return ProductCardSerializer([found[i] for i in ids if i in found], many=True, context={"request": request}).data


class RecommendationsView(APIView):
    """Returns {strategy, results}. strategy: hybrid (CF + TF-IDF), content (cold start: TF-IDF only)
    or popular (visitor without history). Works logged out; logged-in customers get their own."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        target = request.query_params.get("for", "home")
        if target == "home":
            strategy, ids = services.for_user(request.user)
        elif target == "product":
            product = get_object_or_404(public_products(), slug=request.query_params.get("product", ""))
            strategy, ids = services.for_product(product, request.user)
        else:
            raise serializers.ValidationError({"for": "Use home or product."})
        return Response({"strategy": strategy, "results": cards(ids, request)})

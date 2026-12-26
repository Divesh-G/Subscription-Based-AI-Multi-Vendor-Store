"""C4 compare, V4 match prompt, A3 match review."""
import json

from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category
from apps.catalog.serializers import ProductCardSerializer, cover_url
from apps.catalog.views import public_products
from apps.common.permissions import IsAdmin, IsApprovedVendor
from apps.trust.badge import brief

from . import services
from .models import MatchCandidate

RANKS = ("balanced", "cheapest", "trusted")


def number_param(params, name):
    value = params.get(name)
    if value in (None, "", "any"):
        return None
    try:
        return float(value)
    except ValueError:
        raise serializers.ValidationError({name: "Must be a number."})


def is_plus(user):
    if not user.is_authenticated:
        return False
    from apps.membership.services import is_plus as plus
    return plus(user)


class CompareView(APIView):
    """GET products/:slug/compare/?budget=&min_ram=&rank=balanced|cheapest|trusted

    offers: every shop selling this item, best score first, with values (0..1 per criterion),
    score, eligible (Trust Score >= 60) and labels (best, cheapest, trusted); best_pick + reason;
    alternatives with similarity, price difference and notes; needs: which needs apply here."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        product = get_object_or_404(public_products(), slug=slug)
        p = request.query_params
        rank = p.get("rank", "balanced")
        if rank not in RANKS:
            raise serializers.ValidationError({"rank": f"Use one of {', '.join(RANKS)}."})
        template = product.category.template_fields()
        has_ram = services.ram_field(template) is not None
        needs = {"budget": number_param(p, "budget"), "min_ram": number_param(p, "min_ram") if has_ram else None}
        plus = is_plus(request.user)
        result = services.compare(product, needs, rank, plus)
        ctx = {"request": request}

        def offer(r):
            listing = result["listings"][r["id"]]
            return {
                **{k: r[k] for k in ("score", "values", "eligible", "labels", "rating", "trust", "days", "fee", "ram")},
                "price": listing.price, "product": ProductCardSerializer(listing, context=ctx).data,
                "vendor": brief(listing.vendor),
            }

        best = result["best"]
        return Response({
            "product": ProductCardSerializer(product, context=ctx).data,
            "specs": product.specs, "rank": rank, "needs": needs, "is_plus": plus,
            "needs_available": {"budget": True, "min_ram": has_ram},
            "offers": [offer(r) for r in result["rows"]],
            "best_pick": offer(best) if best else None,
            "reason": result["reason"],
            "alternatives": {
                "fields": [{"key": f["key"], "label": f["label"], "unit": f.get("unit", "")} for f in result["alternatives"]["fields"]],
                "items": [{"similarity": a["similarity"], "price_diff": a["price_diff"], "notes": a["notes"],
                           "specs": a["product"].specs, "product": ProductCardSerializer(a["product"], context=ctx).data}
                          for a in result["alternatives"]["items"]],
            },
        })


class MatchPreviewView(APIView):
    """GET vendor/products/match/?category=&title=&specs={json}&exclude=:id
    The V4 MatchPrompt: the best existing listing from another shop, or {match: null}."""

    permission_classes = [IsApprovedVendor]

    def get(self, request):
        p = request.query_params
        category = get_object_or_404(Category, pk=p.get("category") or 0)
        try:
            specs = json.loads(p.get("specs") or "{}")
        except json.JSONDecodeError:
            raise serializers.ValidationError({"specs": "Must be JSON."})
        if not isinstance(specs, dict):
            raise serializers.ValidationError({"specs": "Must be an object."})
        exclude = int(p["exclude"]) if (p.get("exclude") or "").isdigit() else None
        return Response({"match": services.preview(category, p.get("title", ""), specs, request.user.vendor.pk, exclude)})


def listing(product, request):
    return {"id": product.id, "title": product.title, "slug": product.slug, "price": product.price,
            "status": product.status, "image": cover_url(product), "vendor": brief(product.vendor),
            "specs": product.specs}


class MatchSerializer(serializers.ModelSerializer):
    a = serializers.SerializerMethodField()
    b = serializers.SerializerMethodField()
    decided_by = serializers.CharField(source="decided_by.email", default=None)

    class Meta:
        model = MatchCandidate
        fields = ["id", "score", "status", "breakdown", "a", "b", "created_at", "decided_at", "decided_by"]

    def get_a(self, m):
        return listing(m.product_a, self.context["request"])

    def get_b(self, m):
        return listing(m.product_b, self.context["request"])


class AdminMatchListView(generics.ListAPIView):
    """GET admin/matches/?status=borderline|auto|confirmed|rejected (default borderline), with counts."""

    permission_classes = [IsAdmin]
    serializer_class = MatchSerializer

    def get_queryset(self):
        status = self.request.query_params.get("status", "borderline")
        return (MatchCandidate.objects.filter(status=status)
                .select_related("product_a__vendor", "product_b__vendor", "decided_by")
                .prefetch_related("product_a__images", "product_b__images").order_by("-score", "-id"))

    def list(self, request, *args, **kwargs):
        res = super().list(request, *args, **kwargs)
        res.data["counts"] = {s: MatchCandidate.objects.filter(status=s).count() for s, _ in MatchCandidate.Status.choices}
        return res


class AdminMatchDecisionView(APIView):
    """POST admin/matches/:id/confirm/ (same product, group them) or split/ (different products)."""

    permission_classes = [IsAdmin]
    decision = None

    def post(self, request, pk):
        m = get_object_or_404(MatchCandidate.objects.select_related("product_a", "product_b"), pk=pk)
        if self.decision == "confirm":
            if m.status == MatchCandidate.Status.CONFIRMED:
                raise serializers.ValidationError({"status": "Already confirmed."})
            services.confirm(m, request.user)
        else:
            if m.status == MatchCandidate.Status.REJECTED:
                raise serializers.ValidationError({"status": "Already marked as different."})
            services.split(m, request.user)
        m.refresh_from_db()
        return Response(MatchSerializer(m, context={"request": request}).data)

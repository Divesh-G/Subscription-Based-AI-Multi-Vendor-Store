"""GET search/ : C2 search results (algorithm 3)."""
from collections import Counter

from rest_framework import permissions, serializers
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import APIView

from apps.catalog.models import Category
from apps.catalog.serializers import ProductCardSerializer
from apps.catalog.views import SORTS, public_products

from . import services


def filtered(params):
    """Public products narrowed by category (with its subcategories), price and shop."""
    qs = public_products()
    if params.get("category"):
        category = Category.objects.filter(slug=params["category"]).first()
        qs = qs.filter(category_id__in=category.subtree_ids()) if category else qs.none()
    for param, lookup in (("min_price", "price__gte"), ("max_price", "price__lte")):
        if params.get(param):
            try:
                qs = qs.filter(**{lookup: float(params[param])})
            except ValueError:
                raise serializers.ValidationError({param: "Must be a number."})
    if params.get("vendor"):
        qs = qs.filter(vendor__slug=params["vendor"])
    if params.get("min_trust"):
        try:
            qs = qs.filter(vendor__trust_score__gte=int(params["min_trust"]))
        except ValueError:
            raise serializers.ValidationError({"min_trust": "Must be a whole number."})
    return qs


def category_counts(qs):
    """Matches per category for the filter panel: each leaf and its parent, largest first."""
    counts = Counter()
    names = {}
    for leaf, parent in qs.values_list("category_id", "category__parent_id"):
        counts[leaf] += 1
        if parent:
            counts[parent] += 1
    for c in Category.objects.filter(id__in=counts):
        names[c.id] = c
    rows = [{"slug": names[i].slug, "name": names[i].name,
             "parent": names[names[i].parent_id].slug if names[i].parent_id in names else None, "count": n}
            for i, n in counts.items() if i in names]
    return sorted(rows, key=lambda r: (-r["count"], r["name"]))


def ordered_ids(qs, scores, sort):
    """best: relevance, then rating, then newest.  trust: shop Trust Score first, then relevance.
    price_asc / price_desc / new: as on the catalog."""
    if scores is not None:
        qs = qs.filter(id__in=scores)
    if sort in SORTS or (scores is None and sort != "trust"):
        return list(qs.order_by(SORTS.get(sort, "-created_at"), "-id").values_list("id", flat=True))
    scores = scores or {}
    rows = qs.values_list("id", "rating_avg", "created_at", "vendor__trust_score")
    relevance = lambda r: (-scores.get(r[0], 0), -r[1], -r[2].timestamp(), -r[0])  # noqa: E731
    if sort == "trust":
        return [r[0] for r in sorted(rows, key=lambda r: (-(r[3] if r[3] is not None else -1), *relevance(r)))]
    return [r[0] for r in sorted(rows, key=relevance)]


class SearchView(APIView):
    """GET search/?q=&category=&min_price=&max_price=&vendor=&min_trust=&sort=best|trust|new|price_asc|price_desc&exact=1&page=

    Returns the usual page (count, next, previous, results) plus query, corrected_query,
    changes [[typed, used]], exact, shop_count and categories (counts before the category filter).
    """

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        p = request.query_params
        exact = p.get("exact") in ("1", "true")
        found = services.search(p.get("q", ""), exact=exact)
        sort = p.get("sort") or ("best" if found["scores"] is not None else "new")

        without_category = {k: v for k, v in p.items() if k != "category"}
        base = filtered(without_category)
        matched = base.filter(id__in=found["scores"]) if found["scores"] is not None else base
        ids = ordered_ids(filtered(p), found["scores"], sort)

        pager = PageNumberPagination()
        page_ids = pager.paginate_queryset(ids, request, view=self)
        products = {x.id: x for x in public_products().filter(id__in=page_ids)}
        results = ProductCardSerializer([products[i] for i in page_ids if i in products], many=True,
                                        context={"request": request}).data
        res = pager.get_paginated_response(results)
        res.data.update({
            "query": found["query"],
            "corrected_query": found["corrected"],
            "changes": found["changes"],
            "exact": exact,
            "sort": sort,
            "shop_count": filtered(p).filter(id__in=ids).values("vendor_id").distinct().count(),
            "categories": category_counts(matched),
        })
        return res

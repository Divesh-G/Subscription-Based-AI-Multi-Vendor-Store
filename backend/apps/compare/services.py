"""Algorithm 4 with the database: group listings, compare offers, find alternatives."""
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import Product, ProductGroup
from apps.catalog.views import public_products
from apps.recommend.core import tfidf_vectors
from apps.search.core import tokens

from . import core
from .models import MatchCandidate

MATCH_FIELDS = ("title", "specs", "category", "status")  # edits to these re-run matching


# ---- matching -----------------------------------------------------------------------

def limits():
    return {"auto": settings.MATCH_AUTO, "review": settings.MATCH_REVIEW}


def rules():
    return {"digits_must_match": settings.MATCH_DIGITS_MUST_MATCH,
            "required_numbers_exact": settings.MATCH_REQUIRED_NUMBERS_EXACT}


def rivals(category, vendor_id, exclude_id=None):
    """Active listings from other shops in the same category: one per group (its oldest
    product) plus every ungrouped one."""
    qs = (Product.objects.filter(category=category, status=Product.Status.ACTIVE)
          .exclude(vendor_id=vendor_id).select_related("vendor").order_by("created_at", "id"))
    if exclude_id:
        qs = qs.exclude(pk=exclude_id)
    seen, out = set(), []
    for p in qs:
        if p.group_id:
            if p.group_id in seen:
                continue
            seen.add(p.group_id)
        out.append(p)
    return out


def score_against(category, title, specs, others):
    """[(score, parts, blocked, other)] best first (blocked pairs last). TF-IDF idf comes from
    the titles being compared."""
    template = category.template_fields()
    docs = {o.id: o.title for o in others}
    docs["new"] = title
    vectors = tfidf_vectors(docs, tokens)
    out = []
    for o in others:
        cos = core.title_cosine(vectors, "new", o.id)
        s, parts, blocked = core.match_score(template, specs or {}, o.specs or {}, cos,
                                             settings.MATCH_ATTRIBUTE_SHARE, settings.MATCH_TITLE_SHARE, **rules())
        out.append((s, parts, blocked, o))
    out.sort(key=lambda t: (t[2] is not None, -t[0], t[3].id))
    return out


def preview(category, title, specs, vendor_id, exclude_id=None):
    """V4 MatchPrompt: the best existing listing for what the vendor is typing, or None."""
    if not core.takes_part(category.template_fields()):
        return None
    scored = score_against(category, title, specs, rivals(category, vendor_id, exclude_id))
    if not scored or core.decision(scored[0][0], blocked=scored[0][2], **limits()) == "separate":
        return None
    s, parts, _, other = scored[0]
    shops = (other.group.products.filter(status=Product.Status.ACTIVE).exclude(vendor_id=vendor_id)
             .values("vendor_id").distinct().count()) if other.group_id else 1
    return {"score": s, "decision": core.decision(s, **limits()), "parts": parts,
            "product": {"id": other.id, "title": other.title, "slug": other.slug, "specs": other.specs},
            "shops": shops}


def rejected_pair(a, b):
    return MatchCandidate.objects.filter(
        Q(product_a=a, product_b=b) | Q(product_a=b, product_b=a), status=MatchCandidate.Status.REJECTED).exists()


def join_group(product, other):
    """Put `product` in `other`'s group, creating the group if `other` has none."""
    if other.group_id is None:
        other.group = ProductGroup.objects.create(canonical_title=other.title, category=other.category)
        Product.objects.filter(pk=other.pk).update(group=other.group)
    Product.objects.filter(pk=product.pk).update(group=other.group)
    product.group = other.group


@transaction.atomic
def assign(product):
    """Run after a listing is saved: auto-join (>= 0.85), ask an admin (0.60 to 0.85) or leave alone.
    Pairs an admin called different are never grouped again. Returns the decision."""
    MatchCandidate.objects.filter(Q(product_a=product) | Q(product_b=product),
                                  status=MatchCandidate.Status.BORDERLINE).delete()
    MatchCandidate.objects.filter(product_a=product, status=MatchCandidate.Status.AUTO).delete()
    confirmed = MatchCandidate.objects.filter(Q(product_a=product) | Q(product_b=product),
                                              status=MatchCandidate.Status.CONFIRMED).exists()
    if product.status != Product.Status.ACTIVE or not core.takes_part(product.category.template_fields()):
        if product.group_id and not confirmed:
            Product.objects.filter(pk=product.pk).update(group=None)
            product.group = None
        return "separate"
    if confirmed and product.group_id:
        return "confirmed"
    if product.group_id:
        Product.objects.filter(pk=product.pk).update(group=None)
        product.group = None
    for s, parts, blocked, other in score_against(product.category, product.title, product.specs,
                                                  rivals(product.category, product.vendor_id, product.pk)):
        if rejected_pair(product, other):
            continue
        result = core.decision(s, blocked=blocked, **limits())
        if result == "separate":
            return "separate"
        MatchCandidate.objects.update_or_create(
            product_a=product, product_b=other,
            defaults={"score": s, "breakdown": parts,
                      "status": MatchCandidate.Status.AUTO if result == "auto" else MatchCandidate.Status.BORDERLINE},
        )
        if result == "auto":
            join_group(product, other)
        return result
    return "separate"


def after_save(product, changed_fields):
    """Called by the product form serializer."""
    if changed_fields is None or set(changed_fields) & set(MATCH_FIELDS):
        assign(product)


@transaction.atomic
def confirm(candidate, admin):
    """Admin: same product. product_a joins product_b's group."""
    join_group(candidate.product_a, candidate.product_b)
    _decide(candidate, MatchCandidate.Status.CONFIRMED, admin)


@transaction.atomic
def split(candidate, admin):
    """Admin: different products. An automatic grouping is undone."""
    a = candidate.product_a
    if candidate.status in (MatchCandidate.Status.AUTO, MatchCandidate.Status.CONFIRMED) and a.group_id and a.group_id == candidate.product_b.group_id:
        Product.objects.filter(pk=a.pk).update(group=None)
    _decide(candidate, MatchCandidate.Status.REJECTED, admin)


def _decide(candidate, status, admin):
    candidate.status, candidate.decided_by, candidate.decided_at = status, admin, timezone.now()
    candidate.save(update_fields=["status", "decided_by", "decided_at"])


# ---- offers and best pick -----------------------------------------------------------

def offers_of(product):
    """Public listings of the same item (its group), or just this product."""
    if product.group_id:
        return list(public_products().filter(group_id=product.group_id))
    return [product]


def ram_field(template):
    return next((f for f in template if f["key"] == "ram" and f["type"] == "number"), None)


def offer_row(p, plus):
    ram = (p.specs or {}).get("ram")
    return {
        "id": p.id, "price": float(p.price), "trust": p.vendor.trust_score,
        "rating": float(p.rating_avg) if p.rating_count else None,
        "days": settings.DELIVERY_PROMISE_DAYS, "fee": 0 if plus else settings.DELIVERY_FEE_PER_SHOP,
        "ram": float(ram) if core.is_number(ram) else None,
    }


def compare(product, needs, rank, plus):
    """C4: offers ranked for the customer's needs, labels, reason and alternatives."""
    weights = settings.BEST_PICK_WEIGHTS[rank]
    listings = {p.id: p for p in offers_of(product)}
    rows = core.best_pick([offer_row(p, plus) for p in listings.values()], needs, weights, settings.BEST_PICK_MIN_TRUST)
    best = next((r for r in rows if "best" in r["labels"]), None)
    cheapest = next((r for r in rows if "cheapest" in r["labels"]), None)
    return {
        "rows": rows, "listings": listings, "best": best,
        "reason": core.reason(best, cheapest, needs, plus),
        "alternatives": alternatives_for(product, set(listings)),
    }


def alternatives_for(product, exclude_ids, k=None):
    """Other products in the category (one per group, the cheapest offer), most similar first."""
    k = k or settings.ALTERNATIVES_COUNT
    template = product.category.template_fields()
    fields = [f for f in template if f["type"] == "number" and f.get("use_in_compare")]
    pool = {}
    for p in public_products().filter(category=product.category).exclude(id__in=exclude_ids).order_by("price", "id"):
        pool.setdefault(p.group_id or f"p{p.id}", p)
    others = list(pool.values())
    target = {"id": product.id, "specs": product.specs or {}, "price": float(product.price)}
    found = core.alternatives(target, [{"id": o.id, "specs": o.specs or {}, "price": float(o.price)} for o in others],
                              [f["key"] for f in fields], k)
    by_id = {o.id: o for o in others}
    for a in found:
        a["product"] = by_id[a["id"]]
        a["notes"] = core.differences(product.specs or {}, by_id[a["id"]].specs or {}, fields)
    return {"fields": fields, "items": found}

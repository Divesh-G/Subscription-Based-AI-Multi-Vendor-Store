"""Algorithm 5 on the live catalog: suggestions for V4, flags when a product is published,
and the admin's decisions. The formulas are in core.py."""
import math
import time
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Category, Product
from apps.catalog.views import public_products

from . import core
from .models import ClassifierFlag

CHECK_FIELDS = {"title", "description", "category", "price", "status"}
_MODEL = None
_BUILT_AT = 0.0


# ---------- model (counts from live products) ----------

def build(products=None):
    """Train on live products: Naive Bayes counts plus, per category, n, sum and sum of squares
    of log(price). Flagged products are not live, so they never teach the model."""
    if products is None:
        products = public_products().select_related(None).prefetch_related(None).only(
            "id", "title", "description", "price", "category_id")
    docs, prices, sums = [], {}, {}
    for p in products:
        docs.append((core.words(p.title, p.description), p.category_id))
        x = math.log(float(p.price))
        prices[p.id] = (p.category_id, x)
        n, s, ss = sums.get(p.category_id, (0, 0.0, 0.0))
        sums[p.category_id] = (n + 1, s + x, ss + x * x)
    return {"nb": core.train(docs, settings.CLASSIFY_ALPHA), "prices": prices, "sums": sums}


def model():
    global _MODEL, _BUILT_AT
    if _MODEL is None or time.monotonic() - _BUILT_AT > settings.CLASSIFY_REBUILD_MINUTES * 60:
        _MODEL, _BUILT_AT = build(), time.monotonic()
    return _MODEL


def reset():
    global _MODEL
    _MODEL = None


def enough(m):
    """Suggestions only once there are CLASSIFY_MIN_DOCS live products in at least 2 categories."""
    return m["nb"]["docs"] >= settings.CLASSIFY_MIN_DOCS and len(m["nb"]["doc_count"]) >= 2


# ---------- checks ----------

def suggest(m, title, description=""):
    """[(category_id, probability)] best first, or [] while there is too little data."""
    if not enough(m) or not core.words(title, description):
        return []
    return core.predict(m["nb"], core.words(title, description))


def price_stats(m, category_id, exclude_id=None):
    """(n, mean, std) of log(price) in the category, leaving out the product itself."""
    n, s, ss = m["sums"].get(category_id, (0, 0.0, 0.0))
    own = m["prices"].get(exclude_id)
    if own and own[0] == category_id:
        n, s, ss = n - 1, s - own[1], ss - own[1] ** 2
    return core.stats_from_sums(n, s, ss)


def price_check(m, category_id, price, exclude_id=None):
    """{n, z, low, high, ok, position} or None when the category has too few prices to judge."""
    n, mean, std = price_stats(m, category_id, exclude_id)
    if n < settings.CLASSIFY_MIN_PRICES or std <= 0 or not price or price <= 0:
        return None
    z = core.z_score(float(price), mean, std)
    low, high = core.usual_range(mean, std, settings.CLASSIFY_RANGE_Z)
    position = "below" if float(price) < low else "above" if float(price) > high else "inside"
    return {"n": n, "z": round(z, 2), "low": low, "high": high, "position": position,
            "ok": not core.price_flag(z, settings.CLASSIFY_PRICE_Z)}


def check(title, description, category_id, price, exclude_id=None):
    """Everything V4 shows and publishing uses: suggestions, category flag, price check."""
    m = model()
    ranked = suggest(m, title, description)
    flag = bool(category_id) and core.category_flag(category_id, ranked, settings.CLASSIFY_TOP_N,
                                                    settings.CLASSIFY_MIN_CONFIDENCE, settings.CLASSIFY_RUNNER_UP_MIN)
    return {"ranked": ranked, "category_flag": flag,
            "price": price_check(m, category_id, price, exclude_id) if category_id else None}


def names(ids):
    return {c.id: c.path for c in Category.objects.filter(id__in=ids).select_related("parent")}


def suggestion_rows(ranked, k=None):
    top = ranked[: k or settings.CLASSIFY_SUGGESTIONS]
    paths = names([c for c, _ in top])
    return [{"id": c, "path": paths.get(c, ""), "confidence": round(p, 3)} for c, p in top]


# ---------- flags on publish ----------

def reasons(product):
    """[(reason, detail)] for this product; a value an admin already called fine is not flagged again."""
    result = check(product.title, product.description, product.category_id, product.price, product.pk)
    out = []
    if result["category_flag"]:
        best, p = result["ranked"][0]
        out.append((ClassifierFlag.Reason.CATEGORY, {
            "value": product.category_id, "chosen": product.category.path,
            "suggested_id": best, "suggested": names([best]).get(best, ""), "confidence": round(p, 3)}))
    price = result["price"]
    if price and not price["ok"]:
        out.append((ClassifierFlag.Reason.PRICE, {"value": str(product.price), **price}))
    dismissed = ClassifierFlag.objects.filter(product=product, status=ClassifierFlag.Status.DISMISSED)
    return [(r, d) for r, d in out if not dismissed.filter(reason=r, detail__value=d["value"]).exists()]


def close_flags(product, status=ClassifierFlag.Status.RESOLVED):
    ClassifierFlag.objects.filter(product=product, status__in=[ClassifierFlag.Status.OPEN, ClassifierFlag.Status.ACTIONED]
                                  ).update(status=status)


def after_save(product, changed_fields):
    """Called by the product form serializer, before offer matching.
    Publishing (or editing a live product's title, description, category or price) runs the checks;
    any reason holds the product as 'flagged' until an admin decides. Returns the reasons."""
    if changed_fields is not None and not set(changed_fields) & CHECK_FIELDS:
        return []
    if product.status == Product.Status.DRAFT:
        close_flags(product)      # withdrawn: the old flags no longer apply
        return []
    if product.status != Product.Status.ACTIVE:
        return []
    found = reasons(product)
    close_flags(product)
    if found:
        ClassifierFlag.objects.bulk_create(ClassifierFlag(product=product, reason=r, detail=d) for r, d in found)
        product.status = Product.Status.FLAGGED
        Product.objects.filter(pk=product.pk).update(status=Product.Status.FLAGGED)
    else:
        reset()   # a new live product: the counts are rebuilt on the next check
    return found


# ---------- admin decisions ----------

def open_flags(product):
    return ClassifierFlag.objects.filter(product=product, status=ClassifierFlag.Status.OPEN)


@transaction.atomic
def approve(product, admin):
    """Admin: the product is fine. It goes live; the same category or price is not flagged again."""
    _decide(product, ClassifierFlag.Status.DISMISSED, admin, Product.Status.ACTIVE)
    reset()


@transaction.atomic
def send_back(product, admin):
    """Admin: the vendor must fix it. Back to draft; the vendor sees why on V3 and V4."""
    _decide(product, ClassifierFlag.Status.ACTIONED, admin, Product.Status.DRAFT)


def _decide(product, flag_status, admin, product_status):
    open_flags(product).update(status=flag_status, decided_by=admin, decided_at=timezone.now())
    product.status = product_status
    product.save(update_fields=["status", "updated_at"])
    from apps.compare.services import assign
    assign(product)   # live again: may join its product group; draft: leaves it


def flag_text(flag):
    """One line for the vendor and the admin."""
    d = flag.detail
    if flag.reason == ClassifierFlag.Reason.CATEGORY:
        return f"Category: looks like {d.get('suggested', '?')} ({round(100 * d.get('confidence', 0))}%)"
    return f"Price: usually Rs. {d.get('low', 0):,} to Rs. {d.get('high', 0):,} here"


def vendor_flags(product):
    """Flags to show the vendor: open ones while flagged, the admin's reasons while sent back to draft."""
    wanted = {Product.Status.FLAGGED: ClassifierFlag.Status.OPEN,
              Product.Status.DRAFT: ClassifierFlag.Status.ACTIONED}.get(product.status)
    if not wanted:
        return []
    return [{"reason": f.reason, "status": f.status, "text": flag_text(f)}
            for f in product.flags.all() if f.status == wanted]


def to_decimal(value):
    try:
        return Decimal(str(value)) if value not in (None, "") else None
    except Exception:
        return None

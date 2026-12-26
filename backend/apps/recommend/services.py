"""Algorithm 1 with the database. The similarity model (item-item cosine and TF-IDF vectors) is
built from all interactions and public products, kept in memory and rebuilt at most every
RECOMMEND_REBUILD_MINUTES. Each request uses the customer's own interactions live from the
database, so a new view or order changes their rail at once."""
import time

from django.conf import settings
from django.utils import timezone

from apps.catalog.models import Product
from apps.catalog.views import public_products
from apps.search.core import tokens

from . import core
from .models import Interaction

_MODEL = None
_BUILT_AT = 0.0


def rows(qs=None):
    qs = Interaction.objects.all() if qs is None else qs
    return qs.values_list("user_id", "product_id", "kind", "value")


def scores_for(rows_):
    return core.implicit_scores(rows_, settings.RECOMMEND_SIGNALS, settings.RECOMMEND_RATING_CENTRE)


def product_text(p):
    """title + category (and its parent) + brand + description"""
    parts = [p.title, p.category.name, p.category.parent.name if p.category.parent_id else "",
             str((p.specs or {}).get("brand", "")), p.description]
    return " ".join(parts)


def build(interaction_rows=None, products=None):
    """{R, sims, vectors, popular, candidates, category}: everything the rails need."""
    R = scores_for(rows() if interaction_rows is None else interaction_rows)
    products = list(public_products().select_related(None).select_related("category", "category__parent")
                    .prefetch_related(None)) if products is None else products
    return {
        "R": R,
        "sims": core.item_similarities(R, keep=settings.RECOMMEND_NEIGHBOURS),
        "vectors": core.tfidf_vectors({p.id: product_text(p) for p in products}, tokens),
        "popular": core.popularity(R),
        "candidates": {p.id for p in products},
        "category": {p.id: p.category_id for p in products},
    }


def model():
    global _MODEL, _BUILT_AT
    if _MODEL is None or time.monotonic() - _BUILT_AT > settings.RECOMMEND_REBUILD_MINUTES * 60:
        _MODEL, _BUILT_AT = build(), time.monotonic()
    return _MODEL


def reset():
    global _MODEL
    _MODEL = None


def record_view(user, product):
    """One view per customer, product and day."""
    if getattr(user, "role", None) != "customer":
        return
    today = timezone.localdate()
    if not Interaction.objects.filter(user=user, product=product, kind="view", ts__date=today).exists():
        Interaction.objects.create(user=user, product=product, kind="view", ts=timezone.now())


def user_items(user):
    """The customer's implicit scores, live: {product_id: r}."""
    return scores_for(rows(Interaction.objects.filter(user=user))).get(user.id, {})


def bought(user):
    return set(Interaction.objects.filter(user=user, kind="order").values_list("product_id", flat=True))


def fill(ranked, m, k, exclude, only_category=None):
    """Top up a short list with popular products; with only_category, only from that category
    (a phone page should not end with tea)."""
    if len(ranked) >= k:
        return ranked[:k]
    seen = set(ranked) | set(exclude)
    rest = [i for i in m["candidates"] if i not in seen and (only_category is None or m["category"].get(i) == only_category)]
    rest.sort(key=lambda i: (-m["popular"].get(i, 0), -i))
    return (ranked + rest)[:k]


def for_user(user, k=None):
    """Home rail. Returns (strategy, product ids). popular (no history) / content (cold start) / hybrid.
    Products the customer already viewed, added or bought are left out: the rail shows new things."""
    k = k or settings.RECOMMEND_RAIL_SIZE
    m = model()
    mine = user_items(user) if user and user.is_authenticated else {}
    exclude = set(mine)
    if not mine:
        return "popular", fill(core.top(m["popular"], k), m, k, ())
    alpha = core.alpha_for(len(mine), settings.RECOMMEND_ALPHA, settings.RECOMMEND_MIN_INTERACTIONS)
    candidates = m["candidates"] - exclude
    cf = core.cf_scores(mine, m["sims"], candidates) if alpha else {}
    content = core.content_scores(core.profile(mine, m["vectors"]), m["vectors"], candidates)
    ranked = core.top(core.blend(cf, content, alpha), k, exclude=exclude, tie=m["popular"])
    return ("hybrid" if alpha else "content"), fill(ranked, m, k, exclude)


def same_product(product):
    """Other shops' listings of this exact product (same match group): they belong on the
    compare page, not in "You may also like"."""
    if not product.group_id:
        return set()
    return set(Product.objects.filter(group_id=product.group_id).values_list("id", flat=True))


def for_product(product, user=None, k=None):
    """"You may also like" on a product page: products similar to this one.
    score(j) = alpha * cf_sim(i, j) + (1 - alpha) * content_sim(i, j); alpha = 0 when fewer than
    RECOMMEND_MIN_INTERACTIONS customers touched this product."""
    k = k or settings.RECOMMEND_RAIL_SIZE
    m = model()
    if product.id not in m["vectors"]:
        reset()
        m = model()
    exclude = {product.id} | same_product(product) | (bought(user) if user and user.is_authenticated else set())
    users = sum(1 for items in m["R"].values() if product.id in items)
    alpha = core.alpha_for(users, settings.RECOMMEND_ALPHA, settings.RECOMMEND_MIN_INTERACTIONS)
    candidates = m["candidates"] - exclude
    cf = {j: s for j, s in m["sims"].get(product.id, {}).items() if j in candidates} if alpha else {}
    content = core.content_scores(m["vectors"].get(product.id, {}), m["vectors"], candidates)
    ranked = core.top(core.blend(cf, content, alpha), k, exclude=exclude, tie=m["popular"])
    return ("hybrid" if alpha else "content"), fill(ranked, m, k, exclude, only_category=product.category_id)

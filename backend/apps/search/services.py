"""Algorithm 3 with the database: builds the index from public products and runs a query.

The index (field words per product, vocabulary with document frequency, synonyms) is built once
and kept in memory. When a product, category, shop or synonym changes, signals.py writes a new token
to IndexVersion; each server process compares tokens on every search and rebuilds if they differ.
"""
import uuid
from collections import Counter

from django.conf import settings

from apps.catalog.views import public_products

from . import core
from .models import IndexVersion, Synonym

_INDEX = None
_TOKEN = None


def product_fields(p):
    """Words of each searchable field. Brand is the 'brand' spec; category includes its parent."""
    cats = [p.category.name, p.category.name_np]
    if p.category.parent_id:
        cats += [p.category.parent.name, p.category.parent.name_np]
    return {
        "title": set(core.tokens(p.title)),
        "brand": set(core.tokens(str((p.specs or {}).get("brand", "")))),
        "category": set(core.tokens(" ".join(cats))),
        "description": set(core.tokens(p.description)),
    }


def synonym_map():
    """Two-way map from the Synonym table: {'jutta': {'shoes', 'shoe'}, 'shoes': {'jutta', ...}}."""
    out = {}
    for term, maps_to in Synonym.objects.filter(is_active=True).values_list("term", "maps_to"):
        for a, b in ((term, maps_to), (maps_to, term)):
            for x in core.tokens(a):
                out.setdefault(x, set()).update(core.tokens(b))
    return out


def build_index():
    """docs: product id -> field words. vocab: title/brand/category word -> number of products
    using it (document frequency). known: description words (real words, never corrected)."""
    docs, vocab, known = {}, Counter(), set()
    for p in public_products().select_related(None).select_related("category", "category__parent").prefetch_related(None):
        f = product_fields(p)
        docs[p.id] = f
        vocab.update(f["title"] | f["brand"] | f["category"])
        known |= f["description"]
    synonyms = synonym_map()
    known |= set(synonyms)
    return {"docs": docs, "vocab": dict(vocab), "known": known - set(vocab), "synonyms": synonyms}


def current_token():
    return IndexVersion.objects.filter(pk=1).values_list("token", flat=True).first()


def index():
    """The in-memory index, rebuilt when the database token says something changed."""
    global _INDEX, _TOKEN
    token = current_token()
    if _INDEX is None or token != _TOKEN:
        _INDEX, _TOKEN = build_index(), token
    return _INDEX


def invalidate(*args, **kwargs):
    """Signal receiver: new token in the database (all processes) and drop this process's copy."""
    global _INDEX
    IndexVersion.objects.update_or_create(pk=1, defaults={"token": uuid.uuid4().hex})
    _INDEX = None


def limits():
    return {
        "short_len": settings.SEARCH_SHORT_WORD,
        "short": settings.SEARCH_MAX_EDITS_SHORT,
        "long": settings.SEARCH_MAX_EDITS_LONG,
    }


def understand(q, exact=False):
    ix = index()
    return core.understand(q, ix["vocab"], ix["synonyms"], exact=exact, known=ix["known"],
                           min_prefix=settings.SEARCH_MIN_PREFIX, **limits())


def scores(groups):
    """product id -> relevance score, only for products that match every query word."""
    weights, prefix = settings.SEARCH_FIELD_WEIGHTS, settings.SEARCH_MIN_PREFIX
    out = {}
    for pid, fields in index()["docs"].items():
        s = core.score(fields, groups, weights, prefix)
        if s:
            out[pid] = s
    return out


def search(q, exact=False):
    """Run the query. Returns {"query", "corrected", "changes", "scores"}; `scores` is None for an
    empty query (browse everything). If the corrected query finds nothing, the words as typed are
    tried too, so a correction can never make results disappear."""
    plan = understand(q, exact)
    if not plan["groups"]:
        return {"query": "", "corrected": None, "changes": [], "scores": None}
    found = scores(plan["groups"])
    if not found and plan["corrected"]:
        plain = understand(q, exact=True)
        as_typed = scores(plain["groups"])
        if as_typed:
            plan, found = plain, as_typed
    return {"query": core.normalise(q), "corrected": plan["corrected"], "changes": plan["changes"], "scores": found}


def ilike_ids(q, limit=10):
    """Baseline for the evaluation: the old plain match (title or description contains q), newest first."""
    from django.db.models import Q
    qs = public_products().filter(Q(title__icontains=q) | Q(description__icontains=q))
    return list(qs.order_by("-created_at", "-id").values_list("id", flat=True)[:limit])

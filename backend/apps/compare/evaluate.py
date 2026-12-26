"""Evaluation of algorithm 4 (docs/ALGORITHMS.md).

(a) Matching on labelled pairs. The pairs are generated from a seeded list of phones, and the
    label comes from how each pair was made:
      same product      title reworded, model written differently, an optional field left out
      different product other storage, other RAM, another model of the brand, another brand
    Reported at the auto threshold (0.85) and the review threshold (0.60): accuracy, precision,
    recall; plus how many pairs would go to an admin. Pairs an admin confirmed or rejected in the
    database are measured too, when there are any.
(b) Best pick versus cheapest pick on the real groups: average Trust Score, rating and on-time
    gain of the best pick, and the extra price paid for it.
"""
import random

from django.conf import settings

from apps.catalog.management.commands.seed_catalog import CATALOG
from apps.catalog.models import ProductGroup
from apps.catalog.views import public_products
from apps.recommend.core import tfidf_vectors
from apps.search.core import tokens

from . import core, services
from .models import MatchCandidate

PHONES = [
    ("Samsung", "Galaxy A15"), ("Samsung", "Galaxy A25"), ("Samsung", "Galaxy M14"), ("Xiaomi", "Redmi Note 13"),
    ("Xiaomi", "Redmi 13C"), ("Realme", "Narzo 70"), ("Realme", "C67"), ("Vivo", "Y28"), ("Vivo", "T3"),
    ("Oppo", "A79"), ("Nokia", "G42"), ("OnePlus", "Nord CE4"),
]
SIZES = [(4, 64), (6, 128), (8, 128), (8, 256), (12, 256)]


def phone_template():
    return next(fields for name, _, fields in CATALOG["electronics"] if name == "Mobile phones")


def title_of(brand, model, ram, storage, style):
    return [
        f"{brand} {model}, {ram} GB RAM, {storage} GB",
        f"{brand} {model} ({ram}GB/{storage}GB)",
        f"New {brand} {model} {storage}GB storage {ram}GB RAM official",
        f"{model} by {brand} - {ram}+{storage} GB",
    ][style]


def model_variant(model, rng):
    """The same model written another way: 'Galaxy A15' -> 'galaxy-a15' or 'Galaxy A 15'."""
    return rng.choice([model.lower(), model.replace(" ", "-"), model.upper(), model.replace(" ", "  ")])


def labelled_pairs(n=100, seed=None):
    """[(title_a, specs_a, title_b, specs_b, same)] about half same, half different."""
    rng = random.Random(settings.MATCH_EVAL_SEED if seed is None else seed)
    pairs = []
    while len(pairs) < n:
        brand, model = rng.choice(PHONES)
        ram, storage = rng.choice(SIZES)
        battery = rng.choice([4500, 5000, 6000])
        a = {"brand": brand, "model": model, "ram": ram, "storage": storage, "battery": battery}
        b = dict(a)
        same = rng.random() < 0.5
        if same:
            change = rng.choice(["title", "model", "battery_missing", "ram_missing"])
            if change == "model":
                b["model"] = model_variant(model, rng)
            elif change == "battery_missing":
                b.pop("battery")
            elif change == "ram_missing":
                b.pop("ram")
        else:
            change = rng.choice(["storage", "ram", "model", "brand"])
            if change == "storage":
                b["storage"] = rng.choice([s for _, s in SIZES if s != storage])
            elif change == "ram":
                b["ram"] = rng.choice([r for r, _ in SIZES if r != ram])
            elif change == "model":
                b["model"] = rng.choice([m for br, m in PHONES if br == brand and m != model] or ["X1"])
            else:
                b["brand"], b["model"] = rng.choice([p for p in PHONES if p[0] != brand])
        ta = title_of(a["brand"], a["model"], a["ram"], a["storage"], rng.randrange(4))
        tb = title_of(b["brand"], b["model"], b.get("ram", a["ram"]), b["storage"], rng.randrange(4))
        pairs.append((ta, a, tb, b, same))
    return pairs


def score_pairs(pairs, template, use_rules=True):
    """(score, same) for each pair; a blocked pair counts as score 0 (different).
    use_rules=False measures the formula exactly as first specified, for comparison."""
    docs = {}
    for i, (ta, _, tb, _, _) in enumerate(pairs):
        docs[f"{i}a"], docs[f"{i}b"] = ta, tb
    vectors = tfidf_vectors(docs, tokens)
    out = []
    for i, (_, sa, _, sb, same) in enumerate(pairs):
        cos = core.title_cosine(vectors, f"{i}a", f"{i}b")
        on = use_rules
        s, _, blocked = core.match_score(template, sa, sb, cos, settings.MATCH_ATTRIBUTE_SHARE, settings.MATCH_TITLE_SHARE,
                                         digits_must_match=on and settings.MATCH_DIGITS_MUST_MATCH,
                                         required_numbers_exact=on and settings.MATCH_REQUIRED_NUMBERS_EXACT)
        out.append((0.0 if blocked else s, same))
    return out


def matching_metrics(scored):
    auto, review = settings.MATCH_AUTO, settings.MATCH_REVIEW
    to_admin = sum(1 for s, _ in scored if review <= s < auto)
    wrong_auto = sum(1 for s, same in scored if (s >= auto and not same) or (s < review and same))
    return {
        "pairs": len(scored),
        "at_auto": core.classify_pairs(scored, auto),
        "at_review": core.classify_pairs(scored, review),
        "sent_to_admin": to_admin,
        "decided_wrongly_without_admin": wrong_auto,
    }


def admin_labelled():
    """Pairs an admin decided: confirmed = same, rejected = different."""
    decided = MatchCandidate.objects.filter(status__in=[MatchCandidate.Status.CONFIRMED, MatchCandidate.Status.REJECTED])
    scored = [(float(m.score), m.status == MatchCandidate.Status.CONFIRMED) for m in decided]
    return matching_metrics(scored) if scored else None


def best_vs_cheapest():
    """Over groups with 2+ offers: what the balanced best pick gains over the cheapest offer."""
    rows = []
    for group in ProductGroup.objects.all():
        listings = list(public_products().filter(group=group))
        if len(listings) < 2:
            continue
        result = services.compare(listings[0], {}, "balanced", plus=False)
        best = result["best"]
        if best is None:
            continue
        cheapest = min(result["rows"], key=lambda r: (r["price"], r["id"]))
        rows.append((best, cheapest, result["listings"]))
    if not rows:
        return None

    def mean(xs):
        xs = [x for x in xs if x is not None]
        return round(sum(xs) / len(xs), 3) if xs else None

    def ontime(listing):
        row = listing.vendor.trust_history.first()
        return row.components["ontime"]["value"] if row else None

    return {
        "groups": len(rows),
        "same_offer_share": mean([1.0 if b["id"] == c["id"] else 0.0 for b, c, _ in rows]),
        "trust_gain": mean([(b["trust"] or 0) - (c["trust"] or 0) for b, c, _ in rows]),
        "rating_gain": mean([b["rating"] - c["rating"] if b["rating"] is not None and c["rating"] is not None else None for b, c, _ in rows]),
        "ontime_gain": mean([(ontime(ls[b["id"]]) or 0) - (ontime(ls[c["id"]]) or 0) for b, c, ls in rows]),
        "extra_price": mean([b["price"] - c["price"] for b, c, _ in rows]),
        "extra_price_pct": mean([100 * (b["price"] - c["price"]) / c["price"] for b, c, _ in rows]),
    }


def run():
    template = phone_template()
    pairs = labelled_pairs()
    metrics = {"matching": matching_metrics(score_pairs(pairs, template, use_rules=True)),
               "matching_spec_formula_only": matching_metrics(score_pairs(pairs, template, use_rules=False))}
    decided = admin_labelled()
    if decided:
        metrics["matching_admin_labelled"] = decided
    metrics["best_vs_cheapest"] = best_vs_cheapest()
    params = {
        "thresholds": [settings.MATCH_REVIEW, settings.MATCH_AUTO],
        "shares": [settings.MATCH_ATTRIBUTE_SHARE, settings.MATCH_TITLE_SHARE],
        "seed": settings.MATCH_EVAL_SEED, "weights": settings.BEST_PICK_WEIGHTS["balanced"],
        "min_trust": settings.BEST_PICK_MIN_TRUST,
        "rules": {"digits_must_match": settings.MATCH_DIGITS_MUST_MATCH,
                  "required_numbers_exact": settings.MATCH_REQUIRED_NUMBERS_EXACT},
        "pairs_note": "Generated labelled phone pairs (label from how each pair was made).",
    }
    return metrics, params

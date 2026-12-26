"""Algorithm 4: offer matching, best pick and alternatives. Pure Python, no Django.

MATCHING (are two listings the same product?)
    match = sum_f w_f * s_f  +  0.10 * cosine(tfidf(title_a), tfidf(title_b))
    w_f = the field's match_weight, normalised so the attribute weights add up to 0.90
    s_f text   = 1 if equal after normalising, else Levenshtein ratio 1 - d / max(len)
    s_f number = 1 - |a - b| / max(a, b)
    s_f        = 0 when either side is missing
    >= 0.85 same product (auto) . 0.60 to 0.85 admin decides . < 0.60 different
    Two rules added after measuring (each can be switched off in settings):
      digits rule    numbers inside a text field must be equal ('A15' vs 'A25' -> s_f = 0)
      required rule  a required number field that differs (8 vs 12 GB RAM) -> different product

BEST PICK (which offer of the same product?)
    each criterion scaled to 0..1 over the offers:
      price    (max - p) / (max - min)            lower is better
      trust    trust / 100
      rating   rating / 5 (no reviews: the mean of the offers that have one)
      delivery (max - c) / (max - min), c = days + fee / 100 (fee 0 for Plus)
      fit      share of the customer's needs met (budget, minimum RAM)
    score = 100 * sum(weight[rank mode][c] * value[c]);  Trust Score < 60 is never the best pick.

ALTERNATIVES (other products worth a look)
    vector = numeric specs scaled by the category maximum + one-hot brand; cosine similarity.
"""
import math
import re

from apps.recommend.core import cosine
from apps.search.core import levenshtein

CRITERIA = ("price", "trust", "rating", "delivery", "fit")


# ---- matching -----------------------------------------------------------------------

def norm_text(value):
    """'  Galaxy-A15 ' -> 'galaxy a15'"""
    return " ".join(re.sub(r"[^0-9a-zऀ-ॿ]+", " ", str(value).lower()).split())


def text_similarity(a, b, digits_must_match=False):
    """1 if equal after normalising, else 1 - levenshtein / longer length.
    With digits_must_match, texts whose numbers differ ('a15' vs 'a25') score 0."""
    a, b = norm_text(a), norm_text(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if digits_must_match and re.findall(r"\d+", a) != re.findall(r"\d+", b):
        return 0.0
    return 1 - levenshtein(a, b) / max(len(a), len(b))


def number_similarity(a, b):
    """1 - |a - b| / max(a, b); both zero counts as equal."""
    try:
        a, b = float(a), float(b)
    except (TypeError, ValueError):
        return 0.0
    if a < 0 or b < 0:
        return 0.0
    top = max(a, b)
    return 1.0 if top == 0 else 1 - abs(a - b) / top


def missing(value):
    return value is None or str(value).strip() == ""


def matching_fields(template):
    """Spec fields that decide 'same product': text or number with a weight above 0."""
    return [f for f in template if f["type"] in ("text", "number") and float(f.get("match_weight") or 0) > 0]


def takes_part(template):
    """Only categories with a weighted brand or model field are matched."""
    return any(f["key"] in ("brand", "model") for f in matching_fields(template))


def match_score(template, specs_a, specs_b, title_cosine, attribute_share=0.90, title_share=0.10,
                digits_must_match=False, required_numbers_exact=False):
    """Returns (score 0..1, parts, blocked). parts: one row per field and one for the title.
    blocked: label of a required number field that differs (required rule), else None."""
    fields = matching_fields(template)
    total = sum(float(f["match_weight"]) for f in fields) or 1
    parts, score, blocked = [], 0.0, None
    for f in fields:
        a, b = specs_a.get(f["key"]), specs_b.get(f["key"])
        if missing(a) or missing(b):
            s = 0.0
        elif f["type"] == "number":
            s = number_similarity(a, b)
            if required_numbers_exact and f.get("required") and s < 1 and blocked is None:
                blocked = f["label"]
        else:
            s = text_similarity(a, b, digits_must_match)
        w = attribute_share * float(f["match_weight"]) / total
        score += w * s
        parts.append({"key": f["key"], "label": f["label"], "a": a, "b": b, "unit": f.get("unit", ""),
                      "weight": round(w, 4), "similarity": round(s, 4)})
    score += title_share * title_cosine
    parts.append({"key": "title", "label": "Title similarity (TF-IDF)", "a": None, "b": None, "unit": "",
                  "weight": title_share, "similarity": round(title_cosine, 4)})
    return round(score, 4), parts, blocked


def decision(score, auto=0.85, review=0.60, blocked=None):
    """'auto' (same), 'borderline' (admin decides) or 'separate'. A blocked pair is always separate."""
    if blocked:
        return "separate"
    if score >= auto:
        return "auto"
    if score >= review:
        return "borderline"
    return "separate"


# ---- best pick ----------------------------------------------------------------------

def minmax_lower_better(values):
    """(max - v) / (max - min); all equal -> 1.0 for everyone."""
    lo, hi = min(values), max(values)
    return [1.0 if hi == lo else (hi - v) / (hi - lo) for v in values]


def needs_met(offer, needs):
    """Share of stated needs this offer meets. needs: {'budget': 30000, 'min_ram': 8}."""
    checks = []
    if needs.get("budget") is not None:
        checks.append(offer["price"] <= needs["budget"])
    if needs.get("min_ram") is not None:
        ram = offer.get("ram")
        checks.append(ram is not None and ram >= needs["min_ram"])
    return sum(checks) / len(checks) if checks else 1.0


def best_pick(offers, needs, weights, min_trust=60):
    """offers: [{id, price, trust, rating (None if no reviews), days, fee, ram}].
    Adds values (0..1 per criterion), score (0..100), eligible, labels. Returns offers sorted by score."""
    if not offers:
        return []
    rated = [o["rating"] for o in offers if o.get("rating") is not None]
    mean_rating = sum(rated) / len(rated) if rated else 0
    price = minmax_lower_better([o["price"] for o in offers])
    delivery = minmax_lower_better([o["days"] + o["fee"] / 100 for o in offers])
    for i, o in enumerate(offers):
        trust = o.get("trust") or 0
        o["values"] = {
            "price": price[i],
            "trust": trust / 100,
            "rating": (o["rating"] if o.get("rating") is not None else mean_rating) / 5,
            "delivery": delivery[i],
            "fit": needs_met(o, needs),
        }
        o["score"] = round(100 * sum(weights[c] * o["values"][c] for c in CRITERIA), 1)
        o["eligible"] = trust >= min_trust
        o["labels"] = []
    ranked = sorted(offers, key=lambda o: (-o["eligible"], -o["score"], o["price"], o["id"]))
    eligible = [o for o in ranked if o["eligible"]]
    if eligible:
        eligible[0]["labels"].append("best")
        min(eligible, key=lambda o: (o["price"], -o["score"]))["labels"].append("cheapest")
        max(eligible, key=lambda o: (o.get("trust") or 0, o["score"]))["labels"].append("trusted")
    return ranked


def rs(amount):
    return f"Rs. {amount:,.0f}"


def reason(best, cheapest, needs, plus=False):
    """Why the best pick, said against the cheapest eligible offer.
    'Rs. 1,300 more than the cheapest, but its Trust Score is 19 points higher and delivery is free for Plus members.'"""
    if best is None:
        return "No shop selling this has a Trust Score of 60 or more yet, so there is no best pick."
    gains = []
    if best is not cheapest and cheapest is not None:
        dt = (best.get("trust") or 0) - (cheapest.get("trust") or 0)
        if dt > 0:
            gains.append(f"its Trust Score is {dt} point{'s' if dt != 1 else ''} higher")
        if best.get("rating") is not None and cheapest.get("rating") is not None:
            dr = round(best["rating"] - cheapest["rating"], 1)
            if dr > 0:
                gains.append(f"its rating is {dr} higher")
        dd = cheapest["days"] - best["days"]
        if dd > 0:
            gains.append(f"it arrives {dd} day{'s' if dd != 1 else ''} sooner")
    if plus and best["fee"] == 0:
        gains.append("delivery is free for Plus members")
    stated = sum(1 for k in ("budget", "min_ram") if needs.get(k) is not None)
    meets = ""
    if stated:
        met = round(needs_met(best, needs) * stated)
        meets = " It meets both of your needs." if met == stated == 2 else (
            " It meets your need." if met == stated == 1 else f" It meets {met} of your {stated} needs.")
    if cheapest is None or best is cheapest or best["price"] <= cheapest["price"]:
        head = "It is the cheapest offer from a trusted shop"
        return head + (", and " + join(gains) if gains else "") + "." + meets
    extra = rs(best["price"] - cheapest["price"])
    if gains:
        return f"{extra} more than the cheapest, but {join(gains)}." + meets
    return f"{extra} more than the cheapest, and it scores higher overall on your chosen ranking." + meets


def join(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


# ---- alternatives -------------------------------------------------------------------

def feature_vector(specs, numeric_keys, maxima, brand_key="brand"):
    """Numeric specs scaled by the category maximum, plus one-hot brand ('brand=samsung': 1)."""
    v = {}
    for k in numeric_keys:
        try:
            x = float(specs.get(k))
        except (TypeError, ValueError):
            continue
        if maxima.get(k):
            v[k] = x / maxima[k]
    brand = norm_text(specs.get(brand_key, ""))
    if brand:
        v[f"{brand_key}={brand}"] = 1.0
    return v


def alternatives(target, others, numeric_keys, k=3):
    """target/others: {id, specs, price}. Returns the k most similar others with notes on what differs."""
    rows = [target] + others
    maxima = {}
    for key in numeric_keys:
        values = []
        for r in rows:
            try:
                values.append(float(r["specs"].get(key)))
            except (TypeError, ValueError):
                pass
        maxima[key] = max(values) if values else 0
    tv = feature_vector(target["specs"], numeric_keys, maxima)
    scored = [(cosine(tv, feature_vector(o["specs"], numeric_keys, maxima)), o) for o in others]
    scored = [(s, o) for s, o in scored if s > 0]
    scored.sort(key=lambda so: (-so[0], so[1]["price"], so[1]["id"]))
    return [{"id": o["id"], "similarity": round(s, 4), "price_diff": o["price"] - target["price"]} for s, o in scored[:k]]


def differences(target_specs, other_specs, fields):
    """['Storage -64 GB', 'Battery +1,000 mAh'] for numeric compare fields that differ."""
    notes = []
    for f in fields:
        try:
            a, b = float(target_specs.get(f["key"])), float(other_specs.get(f["key"]))
        except (TypeError, ValueError):
            continue
        if a != b:
            d = b - a
            unit = f" {f['unit']}" if f.get("unit") else ""
            notes.append(f"{f['label']} {'+' if d > 0 else '-'}{abs(d):,.0f}{unit}")
    return notes


def classify_pairs(scores_labels, threshold):
    """Accuracy, precision and recall of 'score >= threshold means same product'."""
    tp = sum(1 for s, same in scores_labels if s >= threshold and same)
    fp = sum(1 for s, same in scores_labels if s >= threshold and not same)
    fn = sum(1 for s, same in scores_labels if s < threshold and same)
    tn = len(scores_labels) - tp - fp - fn
    n = len(scores_labels) or 1
    return {
        "accuracy": round((tp + tn) / n, 4),
        "precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "recall": round(tp / (tp + fn), 4) if tp + fn else None,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }


def title_cosine(vectors, a, b):
    """Dot product of two L2-normalised TF-IDF vectors."""
    va, vb = vectors.get(a, {}), vectors.get(b, {})
    return sum(x * vb.get(w, 0.0) for w, x in va.items())


def is_number(x):
    try:
        return not math.isnan(float(x))
    except (TypeError, ValueError):
        return False

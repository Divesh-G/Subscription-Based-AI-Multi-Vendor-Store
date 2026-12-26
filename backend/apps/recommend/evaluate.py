"""Evaluation of algorithm 1 (docs/ALGORITHMS.md): hold out each user's last 20% of interactions.

Split: for every user, sort their interactions by time; the last ceil(20%) are the test part,
the rest train the model. Users with fewer than 2 interactions are left out.
Precision@K: recommend K products the user did not touch in training; relevant = products that
appear only in their test part. P@K = hits / K, averaged over users with something relevant.
RMSE: for each held-out rating, predict the stars from training data and compare.
  popularity -> the product's mean training rating (else the overall mean)
  CF         -> sum_j sim(i, j) * stars(u, j) / sum_j |sim(i, j)| over the user's rated products
  content    -> the same with TF-IDF similarity
  hybrid     -> alpha * CF + (1 - alpha) * content, alpha by the user's number of interactions
Methods compared: popularity baseline, CF only, TF-IDF only, hybrid.
"""
import math
from collections import defaultdict

from django.conf import settings

from apps.catalog.views import public_products

from . import core, services
from .models import Interaction

METHODS = ("popularity", "cf", "content", "hybrid")


def split(rows, holdout):
    """rows: (user, item, kind, value, ts). Returns (train_rows, test_rows) per the rule above."""
    by_user = defaultdict(list)
    for r in rows:
        by_user[r[0]].append(r)
    train, test = [], []
    for user_rows in by_user.values():
        user_rows.sort(key=lambda r: (r[4], r[1]))
        if len(user_rows) < 2:
            train += user_rows
            continue
        n_test = max(1, math.ceil(holdout * len(user_rows)))
        train += user_rows[:-n_test]
        test += user_rows[-n_test:]
    return train, test


def ranked_lists(m, user_train, k):
    """Top-k product ids for each method, never products the user touched in training."""
    exclude = set(user_train)
    candidates = m["candidates"] - exclude
    alpha = core.alpha_for(len(user_train), settings.RECOMMEND_ALPHA, settings.RECOMMEND_MIN_INTERACTIONS)
    cf = core.cf_scores(user_train, m["sims"], candidates)
    content = core.content_scores(core.profile(user_train, m["vectors"]), m["vectors"], candidates)
    pop = {i: s for i, s in m["popular"].items() if i in candidates}
    return {
        "popularity": core.top(pop, k),
        "cf": core.top(cf, k, tie=m["popular"]),
        "content": core.top(content, k, tie=m["popular"]),
        "hybrid": core.top(core.blend(cf, content, alpha), k, tie=m["popular"]),
    }


def rating_predictions(m, train_rows, test_rows):
    """(predicted, actual) pairs per method for every held-out rating."""
    stars = defaultdict(dict)
    item_stars = defaultdict(list)
    for user, item, kind, value, _ in train_rows:
        if kind == "rating":
            stars[user][item] = value
            item_stars[item].append(value)
    all_stars = [v for vs in item_stars.values() for v in vs]
    overall = sum(all_stars) / len(all_stars) if all_stars else 3.0
    n_touched = {u: len(items) for u, items in m["R"].items()}
    pairs = {name: [] for name in METHODS}
    for user, item, kind, value, _ in test_rows:
        if kind != "rating":
            continue
        fallback = sum(item_stars[item]) / len(item_stars[item]) if item_stars.get(item) else overall
        mine = stars.get(user, {})
        cf_sims = {j: m["sims"].get(j, {}).get(item, 0.0) for j in mine}
        content_sims = {j: core.dot(m["vectors"].get(item, {}), m["vectors"].get(j, {})) for j in mine}
        cf = core.predict_rating(mine, cf_sims, fallback)
        content = core.predict_rating(mine, content_sims, fallback)
        alpha = core.alpha_for(n_touched.get(user, 0), settings.RECOMMEND_ALPHA, settings.RECOMMEND_MIN_INTERACTIONS)
        pairs["popularity"].append((fallback, value))
        pairs["cf"].append((cf, value))
        pairs["content"].append((content, value))
        pairs["hybrid"].append((alpha * cf + (1 - alpha) * content, value))
    return pairs


def run(holdout=None, ks=None):
    """Returns (metrics, params). Raises ValueError without enough data."""
    holdout = settings.RECOMMEND_EVAL_HOLDOUT if holdout is None else holdout
    ks = tuple(ks or settings.RECOMMEND_EVAL_K)
    rows = list(Interaction.objects.values_list("user_id", "product_id", "kind", "value", "ts"))
    if len(rows) < 20:
        raise ValueError("Too few interactions to evaluate (need at least 20). Seed demo data first.")
    train, test = split(rows, holdout)
    products = list(public_products().select_related(None).select_related("category", "category__parent").prefetch_related(None))
    m = services.build([r[:4] for r in train], products)
    train_items = services.scores_for([r[:4] for r in train])
    relevant = defaultdict(set)
    for user, item, *_ in test:
        if item not in train_items.get(user, {}):
            relevant[user].add(item)

    k_max = max(ks)
    totals = {(name, k): 0.0 for name in METHODS for k in ks}
    users = [u for u, items in relevant.items() if items]
    for user in users:
        lists = ranked_lists(m, train_items.get(user, {}), k_max)
        for name in METHODS:
            for k in ks:
                totals[(name, k)] += core.precision_at_k(lists[name], relevant[user], k)

    pairs = rating_predictions(m, train, test)
    metrics = {}
    for name in METHODS:
        for k in ks:
            metrics[f"{name}_precision_at_{k}"] = round(totals[(name, k)] / len(users), 4) if users else None
        value = core.rmse(pairs[name])
        metrics[f"{name}_rmse"] = round(value, 4) if value is not None else None
    metrics["users_evaluated"] = len(users)
    metrics["ratings_evaluated"] = len(pairs["hybrid"])
    params = {
        "holdout": holdout, "k": list(ks), "interactions": len(rows), "train": len(train), "test": len(test),
        "products": len(products), "alpha": settings.RECOMMEND_ALPHA,
        "min_interactions": settings.RECOMMEND_MIN_INTERACTIONS, "signals": settings.RECOMMEND_SIGNALS,
        "neighbours": settings.RECOMMEND_NEIGHBOURS,
    }
    return metrics, params

"""Evaluation of algorithm 5 on the live catalog (needs the demo data of Step 13 for real numbers).

(a) Category: 80/20 split, train on 80%, predict the 20%: accuracy, top-2 accuracy,
    confusion matrix, against the majority-class baseline (always guess the biggest category).
(b) Category flags: each test product once with its real category (should not flag) and once
    with a wrong category (should flag): precision and recall of the flag, with and without
    the runner-up rule (CLASSIFY_RUNNER_UP_MIN).
(c) Price flags: each test product once at its real price and once at price x10 or /10
    (injected outlier): precision and recall of |z| > 3.
"""
import random
from collections import Counter

from django.conf import settings

from apps.catalog.models import Category
from apps.catalog.views import public_products

from . import core, services

MIN_PRODUCTS = 20


def products():
    return list(public_products().select_related(None).prefetch_related(None)
                .only("id", "title", "description", "price", "category_id").order_by("id"))


def category_metrics(m, test, labels):
    pairs, top2 = [], 0
    for p in test:
        ranked = core.predict(m["nb"], core.words(p.title, p.description))
        pairs.append((p.category_id, ranked[0][0] if ranked else None))
        top2 += p.category_id in [c for c, _ in ranked[:2]]
    majority = Counter(p.category_id for p in m["train"]).most_common(1)[0][0]
    names = {c.id: c.path for c in Category.objects.filter(id__in=labels).select_related("parent")}
    return {
        "accuracy": round(core.accuracy(pairs), 4),
        "top2_accuracy": round(top2 / len(test), 4),
        "baseline_majority_accuracy": round(core.accuracy([(t, majority) for t, _ in pairs]), 4),
        "test_products": len(test),
        "labels": [names.get(c, str(c)) for c in labels],
        "confusion": core.confusion(pairs, labels),
    }


def category_flag_metrics(m, test, labels, rng, runner_up_min):
    results = []
    for p in test:
        ranked = core.predict(m["nb"], core.words(p.title, p.description))
        wrong = rng.choice([c for c in labels if c != p.category_id])
        for chosen, is_wrong in ((p.category_id, False), (wrong, True)):
            results.append((is_wrong, core.category_flag(chosen, ranked, settings.CLASSIFY_TOP_N,
                                                         settings.CLASSIFY_MIN_CONFIDENCE, runner_up_min)))
    precision, recall = core.precision_recall(results)
    return {"precision": round(precision, 4), "recall": round(recall, 4), "checks": len(results)}


def price_flag_metrics(m, test):
    factor = settings.CLASSIFY_EVAL_OUTLIER_FACTOR
    results = []
    for i, p in enumerate(test):
        real = float(p.price)
        injected = real * factor if i % 2 == 0 else real / factor
        for price, is_outlier in ((real, False), (injected, True)):
            check = services.price_check(m, p.category_id, price)
            if check is not None:
                results.append((is_outlier, not check["ok"]))
    precision, recall = core.precision_recall(results)
    return {"precision": round(precision, 4), "recall": round(recall, 4), "checks": len(results),
            "false_flags_on_real_prices": sum(1 for o, f in results if not o and f)}


def run():
    """Returns (metrics, params). Raises ValueError without enough live products."""
    items = products()
    if len(items) < MIN_PRODUCTS or len({p.category_id for p in items}) < 2:
        raise ValueError(f"Too few live products to evaluate (need {MIN_PRODUCTS} in 2+ categories). Seed demo data first.")
    seed = settings.CLASSIFY_EVAL_SEED
    train, test = core.split(items, settings.CLASSIFY_EVAL_TEST_SHARE, seed)
    m = services.build(train)
    m["train"] = train
    labels = sorted({p.category_id for p in items})
    metrics = {
        "category": category_metrics(m, test, labels),
        "category_flags": category_flag_metrics(m, test, labels, random.Random(seed), settings.CLASSIFY_RUNNER_UP_MIN),
        "category_flags_top2_rule_only": category_flag_metrics(m, test, labels, random.Random(seed), 0.0),
        "price_flags": price_flag_metrics(m, test),
    }
    params = {
        "products": len(items), "train": len(train), "test": len(test), "categories": len(labels),
        "alpha": settings.CLASSIFY_ALPHA, "top_n": settings.CLASSIFY_TOP_N,
        "min_confidence": settings.CLASSIFY_MIN_CONFIDENCE, "runner_up_min": settings.CLASSIFY_RUNNER_UP_MIN, "price_z": settings.CLASSIFY_PRICE_Z,
        "outlier_factor": settings.CLASSIFY_EVAL_OUTLIER_FACTOR, "seed": seed,
        "vocabulary": len(m["nb"]["vocab"]),
    }
    return metrics, params

"""One runner per algorithm. Each returns (metrics, params); run() stores them as an EvalRun.
A1 shows the latest run of each and the headline numbers below."""
from .models import EvalRun


def search_runner():
    from apps.search.evaluate import run
    return run()


def recommend_runner():
    from apps.recommend.evaluate import run
    return run()


def compare_runner():
    from apps.compare.evaluate import run
    return run()


def classify_runner():
    from apps.classify.evaluate import run
    return run()


RUNNERS = {"search": search_runner, "recommend": recommend_runner, "compare": compare_runner,
           "classify": classify_runner}

# A1 "Algorithm results": (algorithm, label, our number, number to compare with, what that is, format)
# format: share = 0..1 shown as %, number, points (Trust Score points; the comparison is already a %)
HEADLINES = [
    ("recommend", "Recommender Precision@10", "hybrid_precision_at_10", "popularity_precision_at_10", "popularity", "share"),
    ("recommend", "Recommender RMSE (lower is better)", "hybrid_rmse", "popularity_rmse", "popularity", "number"),
    ("search", "Search hit rate@10", "hit_rate_at_10", "baseline_ilike_hit_rate_at_10", "SQL ILIKE", "share"),
    ("compare", "Offer matching accuracy", "matching.at_auto.accuracy", "matching_spec_formula_only.at_auto.accuracy", "without the two rules", "share"),
    ("compare", "Best pick vs cheapest: Trust Score gain", "best_vs_cheapest.trust_gain", "best_vs_cheapest.extra_price_pct", "% extra price", "points"),
    ("classify", "Category accuracy", "category.accuracy", "category.baseline_majority_accuracy", "majority class", "share"),
    ("classify", "Price outlier recall", "price_flags.recall", "price_flags.precision", "precision", "share"),
]


def pick(metrics, path):
    """'a.b.c' -> metrics['a']['b']['c'] or None."""
    value = metrics
    for key in path.split("."):
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value


def latest():
    """{algorithm: newest EvalRun}"""
    out = {}
    for run in EvalRun.objects.all():
        out.setdefault(run.algorithm, run)
    return out


def headlines(runs=None):
    runs = latest() if runs is None else runs
    rows = []
    for algo, label, ours, other, other_label, fmt in HEADLINES:
        r = runs.get(algo)
        rows.append({"algorithm": algo, "label": label, "value": pick(r.metrics, ours) if r else None,
                     "compare_with": pick(r.metrics, other) if r else None, "compare_label": other_label, "format": fmt,
                     "ran_at": r.ran_at if r else None})
    return rows


def run_all(save=True):
    """Every runner; one without enough data is reported, not fatal. Returns {name: error} for those."""
    errors = {}
    for name in sorted(RUNNERS):
        try:
            run(name, save=save)
        except ValueError as e:
            errors[name] = str(e)
    return errors


def run(name, save=True):
    metrics, params = RUNNERS[name]()
    run = EvalRun(algorithm=name, metrics=metrics, params=params)
    if save:
        run.save()
    return run

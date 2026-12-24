"""Evaluation of algorithm 3: hit-rate@10 on typo queries, our search versus plain ILIKE.

1. Take a word that really is in the catalog (title or brand, letters only, 4+ long).
2. Make a typo of it with 1 edit (2 edits for words of 7+ letters, half the time) using
   delete / insert / substitute, checked with levenshtein so the distance is exact.
3. Relevant products = those whose title, brand or category contains the original word.
4. hit@10 = 1 if a relevant product is in the first 10 results; hit-rate@10 = mean over queries.
The random generator is seeded (SEARCH_EVAL_SEED), so the same catalog gives the same queries.
"""
import random
import string
import time

from django.conf import settings

from apps.catalog.views import public_products

from . import core, services

LETTERS = string.ascii_lowercase


def one_edit(word, rng):
    """Delete, insert or substitute one letter at a random position."""
    i = rng.randrange(len(word))
    op = rng.choice(("delete", "insert", "substitute"))
    if op == "delete":
        return word[:i] + word[i + 1:]
    if op == "insert":
        return word[:i] + rng.choice(LETTERS) + word[i:]
    return word[:i] + rng.choice(LETTERS.replace(word[i], "")) + word[i + 1:]


def make_typo(word, rng, edits=1):
    """A misspelling exactly `edits` edits away from `word`."""
    for _ in range(100):
        typo = word
        for _ in range(edits):
            typo = one_edit(typo, rng)
        if core.levenshtein(typo, word) == edits:
            return typo
    raise ValueError(f"could not make a typo of {word!r}")


def typo_queries(ix, n, rng):
    """[(typo, original word, relevant product ids)], typos that are not real words themselves."""
    words = sorted({w for f in ix["docs"].values() for w in f["title"] | f["brand"] if w.isalpha() and len(w) >= 4})
    real = set(ix["vocab"]) | ix["known"]
    out = []
    for _ in range(n * 20):
        if len(out) == n or not words:
            break
        word = rng.choice(words)
        edits = 2 if len(word) >= 7 and rng.random() < 0.5 else 1
        typo = make_typo(word, rng, edits)
        if typo in real:
            continue
        relevant = [pid for pid, f in ix["docs"].items() if word in f["title"] | f["brand"] | f["category"]]
        out.append((typo, word, relevant))
    return out


def ranked(scores):
    """Best-match order used by the API."""
    from .views import ordered_ids
    return ordered_ids(public_products(), scores, "best")


def run(n=None, seed=None, k=10):
    """Returns (metrics, params). Raises ValueError if the catalog has no public products."""
    n = n or settings.SEARCH_EVAL_TYPO_QUERIES
    seed = settings.SEARCH_EVAL_SEED if seed is None else seed
    services.invalidate()
    ix = services.index()
    if not ix["docs"]:
        raise ValueError("No public products to search. Seed the catalog first.")
    queries = typo_queries(ix, n, random.Random(seed))
    ours = base = fixed = 0
    started = time.perf_counter()
    for typo, word, relevant in queries:
        found = services.search(typo)
        ours += core.hit_at_k(ranked(found["scores"] or {}), relevant, k)
        fixed += int(bool(found["corrected"]) and word in found["corrected"].split())
        base += core.hit_at_k(services.ilike_ids(typo, k), relevant, k)
    elapsed = time.perf_counter() - started
    q = len(queries) or 1
    metrics = {
        f"hit_rate_at_{k}": round(ours / q, 3),
        f"baseline_ilike_hit_rate_at_{k}": round(base / q, 3),
        "correction_accuracy": round(fixed / q, 3),
        "queries": len(queries),
        "mean_ms_per_query": round(elapsed * 1000 / q, 1),
    }
    params = {
        "k": k, "seed": seed, "products": len(ix["docs"]), "vocabulary": len(ix["vocab"]),
        "weights": settings.SEARCH_FIELD_WEIGHTS, "short_word": settings.SEARCH_SHORT_WORD,
        "max_edits": [settings.SEARCH_MAX_EDITS_SHORT, settings.SEARCH_MAX_EDITS_LONG],
        "examples": [[t, w] for t, w, _ in queries[:10]],
    }
    return metrics, params

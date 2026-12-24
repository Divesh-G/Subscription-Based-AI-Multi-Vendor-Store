"""Algorithm weights and thresholds (docs/ALGORITHMS.md).

Every weight lives here, never in views. Each algorithm step fills in its own
block. Values can be overridden later from the database or the environment.
"""

# Step 8: search, Step 9: trust, Step 10: recommend,
# Step 11: compare, Step 12: classify.

# ---- Algorithm 3: typo-tolerant search (apps/search) ----
# A query word must match in some field; the best field it matches in adds this weight.
SEARCH_FIELD_WEIGHTS = {"title": 4, "brand": 3, "category": 2, "description": 1}
SEARCH_SHORT_WORD = 4        # words this long or shorter ...
SEARCH_MAX_EDITS_SHORT = 1   # ... may be 1 edit away from a catalog word,
SEARCH_MAX_EDITS_LONG = 2    # longer words 2 edits.
SEARCH_MIN_PREFIX = 3        # "sam" finds "samsung" while typing; shorter prefixes do not count
SEARCH_EVAL_TYPO_QUERIES = 80   # evaluation: typo queries made from catalog words (seeded, reproducible)
SEARCH_EVAL_SEED = 42

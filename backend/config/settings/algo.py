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

# ---- Algorithm 2: Vendor Trust Score (apps/trust) ----
TRUST_WEIGHTS = {"rating": 0.40, "ontime": 0.30, "noncancel": 0.15, "response": 0.15}
TRUST_PRIOR_WEIGHT = 10          # C in the Bayesian rating: worth 10 reviews at the marketplace mean
TRUST_RESPONSE_TARGET_MINUTES = 60   # replying (packing or cancelling) this slowly or slower scores 0
TRUST_NEW_SHOP_ORDERS = 5        # fewer orders than this shows "New shop"
TRUST_BANDS = (80, 60)           # >= 80 good (green), 60-79 warn (amber), below bad (red)
# Used only while the whole marketplace has no data for a part (a brand-new site).
TRUST_START_VALUES = {"rating_mean": 4.0, "ontime": 0.9, "noncancel": 0.95, "response": 0.5}

# ---- Algorithm 1: hybrid recommender (apps/recommend) ----
RECOMMEND_SIGNALS = {"view": 1, "cart": 3, "order": 5}   # implicit score = strongest signal ...
RECOMMEND_RATING_CENTRE = 3      # ... plus (rating - 3) when the customer rated the product
RECOMMEND_ALPHA = 0.6            # hybrid = alpha * CF + (1 - alpha) * content
RECOMMEND_MIN_INTERACTIONS = 5   # fewer products touched: content only (cold start)
RECOMMEND_NEIGHBOURS = 50        # similar products kept per product for item-based CF
RECOMMEND_RAIL_SIZE = 8          # products in a "Picked for you" / "You may also like" rail
RECOMMEND_REBUILD_MINUTES = 30   # the similarity model is rebuilt in memory at most this often
RECOMMEND_EVAL_HOLDOUT = 0.2     # evaluation: each user's last 20% of interactions are hidden
RECOMMEND_EVAL_K = (5, 10)

# ---- Algorithm 4: offer matching, best pick, alternatives (apps/compare) ----
MATCH_ATTRIBUTE_SHARE = 0.90     # spec-field weights are normalised to add up to this ...
MATCH_TITLE_SHARE = 0.10         # ... and the TF-IDF title cosine gets the rest
MATCH_AUTO = 0.85                # at or above: same product, joins the group automatically
MATCH_REVIEW = 0.60              # 0.60 to 0.85: an admin decides (A3); below: different products
# Two rules added after measuring (Step 11 evaluation: 62% -> 93% accuracy on labelled pairs):
MATCH_DIGITS_MUST_MATCH = True   # 'Galaxy A15' vs 'Galaxy A25': numbers in a text field must be equal, else 0
MATCH_REQUIRED_NUMBERS_EXACT = True  # a required number (RAM, storage) that differs = different product
BEST_PICK_WEIGHTS = {
    "balanced": {"price": 0.30, "trust": 0.25, "rating": 0.15, "delivery": 0.10, "fit": 0.20},
    "cheapest": {"price": 0.60, "trust": 0.10, "rating": 0.10, "delivery": 0.10, "fit": 0.10},
    "trusted":  {"price": 0.125, "trust": 0.50, "rating": 0.125, "delivery": 0.125, "fit": 0.125},
}
BEST_PICK_MIN_TRUST = 60         # below: shown, marked "Not eligible for best pick", never chosen
ALTERNATIVES_COUNT = 3
MATCH_EVAL_SEED = 11

# ---- Algorithm 5: Naive Bayes category check and price check (apps/classify) ----
CLASSIFY_ALPHA = 1.0             # Laplace smoothing: P(w|c) = (count + alpha) / (words in c + alpha * |V|)
CLASSIFY_TOP_N = 2               # flag when the vendor's category is not among the top 2 ...
CLASSIFY_MIN_CONFIDENCE = 0.70   # ... and the top category's probability is at least 0.70
CLASSIFY_RUNNER_UP_MIN = 0.10    # added in Step 12: 2nd place counts only with >= 10% (0 = rule as first written)
CLASSIFY_SUGGESTIONS = 3         # categories suggested in V4
CLASSIFY_MIN_DOCS = 20           # fewer live products than this: no category suggestion or flag yet
CLASSIFY_PRICE_Z = 3.0           # flag when |z| of log(price) in its category is above this
CLASSIFY_RANGE_Z = 2.0           # "usually Rs. X to Rs. Y" = mean -/+ 2 std of log(price)
CLASSIFY_MIN_PRICES = 5          # a category needs this many live prices before prices are checked
CLASSIFY_REBUILD_MINUTES = 30    # the counts are rebuilt in memory at most this often
CLASSIFY_EVAL_TEST_SHARE = 0.2   # evaluation: 80% train, 20% test
CLASSIFY_EVAL_OUTLIER_FACTOR = 10   # injected price outliers: x10 or /10 of the real price
CLASSIFY_EVAL_SEED = 12

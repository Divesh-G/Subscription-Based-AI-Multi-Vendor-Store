# Algorithms (all written by us; NumPy allowed)

Each lives in its own app, exposes a small pure-Python core (no Django imports) plus a thin service, and has unit tests. Weights are settings in `config/settings/algo.py` and editable defaults.

## 1. Hybrid recommender (`apps/recommend`)
**Signals:** implicit score per (user, product): view=1, cart=3, order=5, rating adds (rating-3).
**Item-based CF:** build user-item matrix R (sparse). Item similarity = cosine(R[:,i], R[:,j]). Score for user u on item i = sum over items j the user touched of sim(i,j)*r(u,j) / sum |sim|.
**Content (TF-IDF):** text = title + category + brand + description. tf = count/len; idf = ln((1+N)/(1+df)) + 1; vectors L2-normalised; similarity = dot product.
**Blend:** `score = alpha*cf + (1-alpha)*content`, alpha=0.6 when the user has >=5 interactions, else 0 (cold start = content only; brand-new visitor = popularity).
**Evaluate (`evaluation`):** hold out each user's last 20% interactions. Report Precision@5/10 and RMSE (on ratings) for: popularity baseline, CF only, TF-IDF only, hybrid. Store in `EvalRun`.
**Tests:** known 4x4 matrix gives expected cosine; cold-start path; excludes already-bought items.

## 2. Vendor Trust Score (`apps/trust`)
Range 0 to 100. Components for vendor v:
- Bayesian rating: `(C*m + sum_ratings) / (C + n)` with m = marketplace mean rating, C = 10 (prior weight). Scaled `(x-1)/4`.
- On-time fulfilment: delivered within promised days / delivered orders.
- Non-cancellation: `1 - vendor_cancelled / total_orders`.
- Response: `clamp(1 - median_reply_minutes / 60, 0, 1)`. There is no chat, so a "reply" is the shop's first action on an order (Packed, or cancelling it), timed from when it could act: when the order was placed, or for Khalti/eSewa when the payment was verified.
`score = 100 * (0.40*rating + 0.30*ontime + 0.15*noncancel + 0.15*response)`
Bands: >=80 green, 60-79 amber, <60 red. Vendors with fewer than 5 orders show "New shop" and use the marketplace mean for missing parts. Orders the system cancelled because online payment never arrived are not counted; customer cancellations count as orders but not as shop cancellations. Recomputed daily and when an order completes. Store breakdown in `VendorTrust.components` (shown on product page and V6).
**Tests:** shop with one 5-star review does not beat a shop with 100 reviews at 4.8; band boundaries.

## 3. Typo-tolerant search (`apps/search`)
1. Normalise: lowercase, trim, collapse spaces.
2. Synonym table (Romanized Nepali to English), e.g. jutta->shoes, kapada->clothes, mobile/phone, saree/sari; stored in DB, admin-editable later.
3. Build a vocabulary from product titles, brands, categories (refreshed on product change).
4. For each query token not in the vocabulary, find candidates by Levenshtein distance (dynamic programming, two-row) with max distance 1 for length<=4, 2 otherwise; pick the lowest distance, tie-break by document frequency. Show "Did you mean" and search with the corrected term; offer "search exactly".
5. Rank: matches in title > brand > category > description, then user sort (best match, price, trust).
**Evaluate:** 50 to 100 test queries with typos; hit-rate@10 versus plain `ILIKE`. Store results.
**Tests:** `levenshtein("samsng","samsung")==1`, kitten/sitting=3.

## 4. Offer comparison and best pick (`apps/compare`)
**Spec templates (admin, A5):** per category list of fields with `type`, `required`, `match_weight`, `use_in_compare`. Example mobile phones: brand 30, model 30, RAM 15, storage 15, battery 5 (colour is a variant, weight 0).
**Matching (when a vendor adds a product, V4):**
`match = sum(w_f * s_f) + 0.10 * tfidf_cosine(title_a, title_b)` where text fields s_f = 1 if equal after normalisation else Levenshtein ratio; number fields s_f = `1 - |a-b|/max(a,b)`; missing on either side = 0. Weights normalised to 0.90 total for attributes.
**Two rules (Step 11, switchable in `algo.py`):** the formula alone was too generous with variants: "Galaxy A15" vs "Galaxy A25" scores 0.9 on Levenshtein, and 128 GB vs 64 GB still scores 0.5 on storage. So: (1) `MATCH_DIGITS_MUST_MATCH`: a text field whose digits differ (A15 vs A25) scores 0; (2) `MATCH_REQUIRED_NUMBERS_EXACT`: a required number field (RAM, storage) that differs blocks the pair (always "separate", never auto). Measured on 100 labelled phone pairs (`apps/compare/evaluate.py`): accuracy at the auto threshold 0.62 with 31 wrong groupings for the formula alone, 0.93 with the rules, 0 wrong and 18 sent to admin.
Thresholds: >=0.85 auto-join the ProductGroup; 0.60 to 0.85 create `MatchCandidate(status=borderline)` for admin (A3); <0.60 separate. Only categories with a brand or model field take part.
**Best pick (C4):** for offers in a group, with customer needs (budget, min RAM, rank mode):
scale each criterion to 0..1 over the offers: price (lower better), trust/100, listing rating/5, delivery (days and fee; fee 0 for Plus), feature fit (share of stated needs met).
Weights by rank mode: Balanced price .30, trust .25, rating .15, delivery .10, fit .20. Cheapest price .60 rest shared. Most trusted trust .50 rest shared.
Vendors with Trust Score < 60 stay in the table, marked "Not eligible for best pick", never chosen.
Labels: Best overall (top score), Cheapest, Most trusted. Reason sentence is generated from differences vs the cheapest, e.g. "Rs. 1,300 more than the cheapest, but its Trust Score is 19 points higher and delivery is free for Plus members".
**Alternatives:** vector of scaled numeric specs plus one-hot brand for products in the same category; cosine similarity; top 2 or 3 excluding the group; notes list what differs (storage -64 GB, battery +1,000 mAh).
**Evaluate:** (a) matching accuracy/precision/recall on ~100 labelled pairs, with and without the two rules, plus admin-decided pairs when there are any; (b) best pick vs cheapest pick on seeded data: average Trust Score, rating and on-time gain versus extra price.
**Tests:** identical listings score >=0.95; different storage lowers score; low-trust vendor never best pick.

## 5. Naive Bayes category and price check (`apps/classify`)
**Category:** multinomial Naive Bayes on title+description tokens with Laplace smoothing: `P(c|x) ~ P(c) * prod P(w|c)` computed in log space. Suggest the top category with confidence (shown in V4); flag a product if the vendor-chosen category is not in the top 2 and confidence of the top class >= 0.70. Words never seen in training are skipped. No suggestion until there are `CLASSIFY_MIN_DOCS` (20) live products in 2+ categories.
**Runner-up rule (Step 12, `CLASSIFY_RUNNER_UP_MIN = 0.10`, 0 turns it off):** a place below the first counts as "top 2" only with at least 10% probability. Found while testing: a phone listed under Clothing scored 99.8% Mobile phones, 0.1% Clothing; Clothing was second, so the rule as first written let it through. With few categories the second place is almost random. The evaluation reports the flag precision/recall with and without this rule.
**Price:** per category keep mean and standard deviation of log(price); flag if |z| > 3. Show the usual range in V4 as exp(mean -/+ 2 std), rounded to 2 significant digits. The product being checked is left out of its own category's numbers (running sums n, sum x, sum x^2 minus its own x), so an extreme price cannot hide itself. Needs `CLASSIFY_MIN_PRICES` (5) live prices in the category.
**Flow:** checks run when a vendor publishes, or edits a live product's title, description, category or price. Any reason sets `status=flagged` (not public) and creates `ClassifierFlag` rows; the product appears in admin A1 and `/admin/flags`, and in V3 with its reasons. Admin "Looks fine, publish" (flag dismissed; the same category or price is not flagged again) or "Send back to vendor" (product to draft, the vendor sees why). A vendor can fix a flagged product and publish again: the checks run again.
**Evaluate:** train/test split of seeded labelled data; accuracy and confusion matrix; precision/recall of outlier flags on injected outliers.
**Tests:** known tiny corpus; unseen word smoothing.

## Step 13 measurements
Measured on `seed_demo` data; both runs, what changed between them, and the limits are in `docs/RESULTS.md`.
In short: the hybrid recommender did not beat popularity on this generated data (TF-IDF alone did); search, matching and the Naive Bayes checks beat their baselines.

## Evaluation page (A1 "Algorithm results")
`evaluation` app has one runner per algorithm that writes `EvalRun` rows; A1 shows the latest metrics and the "Run all evaluations" button. These numbers go into the final report.

# Measured results (Step 13, and the optional vendor plans module)

These are the numbers for the report. They come from `python manage.py seed_demo --evaluate`
(seed 13) on generated demo data, not on real shoppers. Read the notes under each table before
quoting a number.

## The data

`seed_demo` makes 40 approved shops (plus 3 waiting applications and 1 rejected one), 580 products
in 10 categories, 300 customers (60 with Plus) and about 120 days of activity. Every shop has a
hidden quality (excellent, good, average, poor). That quality sets how fast it packs, how often it
delivers on time, how often it cancels and how its buyers rate it. The algorithms never see it.
Phones, laptops and audio are sold by several shops, each writing the title its own way.
Ten listings with a wrong category or a missing or extra zero in the price are published at the end.

| | Run 1 | Run 2 |
|---|---|---|
| Orders (one per shop) | 1,404 | 1,413 |
| Reviews (verified buyers only) | 793 | 784 |
| Interactions (view, bag, order, rating) | 13,035 | 13,431 |

**Why there are two runs.** In run 1, customers chose by popularity, price and favourite category
only, and stars depended only on the product and the shop. The recommender lost to the popularity
baseline. That is expected on such data: when ratings carry no personal taste, a product's average
rating is the best possible guess. For run 2 we added three ordinary shopper habits: one or two
favourite brands (three times as likely to be viewed, +0.4 stars), a stronger price segment, and a
personal rating habit (some people rate harshly, some generously). We added them **after** seeing
run 1, and report both runs. We did not change any algorithm or setting between the runs.

## Results

| Algorithm | Measure | Run 1 | Run 2 | Compared with (run 2) |
|---|---|---|---|---|
| 1 Recommender (hybrid) | Precision@10 | 0.019 | 0.025 | popularity 0.033 |
| 1 Recommender, TF-IDF only | Precision@10 | 0.038 | 0.051 | popularity 0.033 |
| 1 Recommender, CF only | Precision@10 | 0.010 | 0.008 | popularity 0.033 |
| 1 Recommender (hybrid) | RMSE (stars) | 1.107 | 1.128 | popularity 1.085 |
| 3 Search | Hit rate@10 on 80 typo queries | 96.3% | 96.3% | SQL ILIKE 13.8% |
| 3 Search | "Did you mean" correct | 87.5% | 87.5% | |
| 4 Offer matching | Accuracy at 0.85 on 100 labelled pairs | 93% | 93% | formula without the two rules 62% |
| 4 Offer matching | Wrong without an admin | 0 | 0 | without the rules 31 |
| 4 Best pick vs cheapest | Trust Score gained | +3.3 | +3.0 points | for 4.1% / 4.4% extra price |
| 4 Best pick vs cheapest | Same offer as the cheapest | 88% | 86% | |
| 5 Naive Bayes | Category accuracy (116 test products) | 100% | 100% | majority class 19% |
| 5 Category flag | Precision / recall on wrong categories | 1.00 / 1.00 | 1.00 / 1.00 | top-2 rule alone 1.00 / 0.93 |
| 5 Price flag | Precision / recall on x10 and /10 prices | 1.00 / 0.70 | 1.00 / 0.70 | |
| 5 Injected mistakes | Held for the admin | 8 of 10 | 8 of 10 | missed: t-shirt at Rs. 9,900, slippers at Rs. 4,900 |

Algorithm 2 (Trust Score) has no accuracy number. It is checked by its unit tests and by the
best-pick row above: the best pick comes from shops with higher Trust Scores.

## What the numbers say (and do not say)

- **Recommender.** The hybrid did **not** beat popularity in either run. TF-IDF content alone did
  (0.051 against 0.033 in run 2). Item-based CF is weak here, because there are only about 2.6
  ratings and 45 interactions per customer over 580 products. With the blend at alpha = 0.6, CF pulls
  the hybrid below content alone. Changing alpha now would mean tuning on the test data, so we did
  not. An honest next step is a separate validation split (or a public dataset such as MovieLens)
  to choose alpha.
- **Search** is strong because typo queries are made from catalog words. It shows the method works,
  not how real shoppers type.
- **Matching** uses generated phone pairs whose label comes from how each pair was made. The two
  rules were added in Step 11 after measuring 62%.
- **Category accuracy of 100% is too easy.** Generated titles are clean and every category has its
  own words ("kurta", "laptop", "tea"). Real titles would score lower. The price check misses 30% of
  injected outliers in categories with a wide price spread (phones from Rs. 16,000 to Rs. 140,000),
  where x10 or /10 can still be within 3 standard deviations of log price. The two missed
  mistakes have the same cause: the check compares with the whole category, so a Rs. 9,900
  t-shirt looks normal next to sarees, and Rs. 4,900 slippers look normal next to hiking boots.
- Every number depends on the seed and on how the data is made. Use them to compare methods on the
  same data, not as a claim about real users.

## Optional module: vendor plans (not in the approved proposal)

The latest brief says vendors pay a monthly or yearly plan to sell. That was not in the approved
proposal, so it is built as a separate module and **switched off** (`VENDOR_PLANS_ENABLED=false`)
until the supervisor confirms it. The numbers above were all measured with it off.

**What it does when switched on.** A shop chooses a plan when it applies (V1). It pays the plan fee
with Khalti or eSewa only after the admin approves it (`/vendor/plan`). Only a shop with a paid
period can publish products, up to the plan's listing limit, and only such shops are shown in search,
recommendations, comparison and the cart. When a period ends, a daily job (`expire_vendor_plans`) marks it
expired: the products stay saved but are hidden. Paying early never loses days, the same rule as Plus:

    new_end = max(now, current_end) + period_days

The admin edits price, length, listing limit and on/off in A4. The plans
(Rs. 1,500 for 30 days, Rs. 15,000 for 365 days, 500 listings) are **placeholders** from the design.
The yearly plan saves Rs. 1,500 x 365 / 30 - Rs. 15,000 = Rs. 3,250 against paying monthly.

**How it was checked.** This module is not an algorithm, so it has no accuracy number. It is checked
by 10 unit tests (`apps/vendors/tests/test_plans.py`), which all pass along with the other 390:

| Test | What it shows |
|---|---|
| Off: plan endpoints | all answer 404; the setting is off by default |
| Off: selling | publishing, search visibility and buying work exactly as before, with no plan |
| On: apply | applying without a plan is refused; the chosen plan is saved as "chosen, not paid" |
| On: unpaid shop | cannot publish, and its already-live products are hidden and cannot be bought |
| On: listing limit | a paid shop with limit 1 can publish one product, not a second; editing a live one still works |
| On: payment | a verified Khalti payment makes the plan active for its full length; a repeated callback adds no time |
| On: paying early and expiry | two 30-day payments 10 days apart give 60 days in total; after the end the shop can no longer sell |
| On: who pays | a shop still waiting for approval cannot pay |
| On: admin | the admin can change the price and limit, a negative price is refused, customers are refused, a plan switched off is no longer offered |
| On: seed command | running it again never overwrites an admin's price; `--grant 14` gives 14 days |

We also ran the system with the setting on and looked at every new screen: a paid shop, an unpaid shop, a
new applicant and the admin. All fit a 390 px phone screen and the accessibility check found no problems.

**What this does not show.** The tests use a fake payment gateway, so no real Khalti or eSewa
sandbox payment for a plan was made. There is no data on whether vendors would pay these prices.
Switching the setting on hides every shop without a paid period, including all demo shops, so
`seed_vendor_plans --grant N` must be run first.

## Reproduce

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py seed_demo --reset --evaluate
pytest apps/vendors/tests/test_plans.py   # the optional vendor plans module
```

The admin Overview page (`/admin`) shows the same numbers, stores every run, and has
"Run all evaluations".

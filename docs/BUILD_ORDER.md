# Build order (13 steps) with a done-check

1. **Setup, auth, roles, models.** Done when: register/login returns JWT; role-guarded test endpoint passes; migrations run on PostgreSQL.
2. **Vendor registration and admin approval (V1, A2).** Done when: a vendor applies, admin approves, vendor can log into /vendor.
3. **Catalog (C1 shell, V3, V4 without algorithms, A5).** Categories, spec templates, product CRUD with JSONB specs and images.
4. **Cart, orders, status (C5, C6 without pay, C7, V5, C10).** State machine tested; one checkout splits into per-vendor orders.
5. **Payments (C6).** Khalti and eSewa sandbox, COD. Done when: sandbox payment flips `payment_status` to paid; failed payment leaves order unpaid.
6. **Reviews and ratings (C3).** Only buyers of delivered items can review.
7. **Plus (C8, A4).** Trial, subscription, expiry job, free delivery, member coupons, priority sort. Plan prices read from DB.
8. **Search (C2) and algorithm 3.** Levenshtein + synonyms, "Did you mean". Evaluation vs ILIKE.
9. **Trust Score (V2, V6, C3, C11) and algorithm 2.**
10. **Recommender (C1, C3) and algorithm 1.** Precision@K, RMSE report.
11. **Compare and best pick (C4, A3, V4 match prompt) and algorithm 4.**
12. **Naive Bayes check (V4, V3, A1) and algorithm 5**, then A1 results page with "Run all evaluations".
13. **Seed script and measurements.** `seed_demo`, run evaluations, copy numbers to the report. Then polish: empty states, mobile, accessibility, README.

Optional last: vendor subscription module behind `VENDOR_PLANS_ENABLED`.
Each step: write tests first for the algorithm cores, keep PRs small, update docs if a decision changes.

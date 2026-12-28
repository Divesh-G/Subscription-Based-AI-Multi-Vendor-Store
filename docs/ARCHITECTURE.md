# Architecture

## Stack
- Frontend: React 18 + Vite + Tailwind + React Router + TanStack Query. No UI kit; components follow `DESIGN_SYSTEM.md`.
- Backend: Django 5 + Django REST Framework, SimpleJWT, django-filter, Pillow.
- DB: PostgreSQL 15+. Specs and spec templates are JSONB.
- Jobs: a management command run daily by cron (membership expiry, Trust Score refresh). The recommender needs no job: its similarity model is rebuilt in memory at most every `RECOMMEND_REBUILD_MINUTES`. No Celery needed.
- Payments: Khalti (ePayment v2 sandbox) and eSewa (v2 sandbox), COD.
- Tests: pytest-django; Vitest for React utilities.

## Repository layout
```
sbmvs/
  backend/
    config/                settings, urls, wsgi
    apps/
      accounts/            User (role field), JWT, profile, addresses
      vendors/             Vendor, applications, approval, VendorPlan, VendorSubscription (optional)
      catalog/             Category, SpecTemplate, Product, ProductGroup, Variant, Image
      orders/              Cart, CartItem, Order, OrderItem, status machine, Coupon
      payments/            Khalti, eSewa, COD adapters, callbacks
      membership/          PlusPlan, PlusMembership, trial, expiry job
      reviews/             Review, rating aggregates
      search/              ALGORITHM 3
      trust/               ALGORITHM 2
      recommend/           ALGORITHM 1
      compare/             ALGORITHM 4 (matching, best pick, alternatives)
      classify/            ALGORITHM 5
      evaluation/          stores and runs the measurements for the report
    seed/                  management command `seed_demo`
  frontend/
    src/
      styles/tokens.css    copy from design/tokens.css
      components/          Header, Footer, ProductCard, TrustBadge, ...
      pages/               one folder per screen code (C1..C11, V1..V6, A1..A5)
      lib/api.js
  design/                  prototype, screenshots
  docs/
```

## Data model (main tables)
- `User(id, email, phone, password, role[admin|vendor|customer], name, is_active)`
- `Address(user, label, province, district, municipality, ward, landmark, is_default)`
- `Vendor(user, shop_name, slug, about, pan_no, logo, status[pending|active|rejected|suspended], approved_at, reject_reason)`
- Optional, behind `VENDOR_PLANS_ENABLED`: `VendorPlan(code, name, price, period_days, listing_limit, is_active)`, `VendorSubscription(vendor, plan, status[pending|active|expired], current_period_end)`, `VendorPlanPurchase(number VP-1xxxx, vendor, plan, amount, period_days, status)`; `Payment.vendor_purchase` is the third thing a payment can be for. Paying uses the Plus rule `new_end = max(now, end) + period_days`.
- `Category(parent, name, slug)`; `SpecTemplate(category, fields JSONB)` where fields = list of `{key,label,type[text|number|variant],required,match_weight,use_in_compare,unit}`
- `Product(vendor, category, title, slug, description, price, mrp, stock, specs JSONB, group FK null, status[draft|active|flagged], created_at)`
- `ProductGroup(id, canonical_title, category)`; products in a group are the same item sold by different vendors. `Variant` rows (colour, size) hang off a product.
- `ProductImage(product, image, sort)`
- `Review(product (null if deleted), vendor, user, order_item (the delivered purchase), rating 1..5, text, is_hidden, created_at)`: one per customer and product, only after that product's shop order is Delivered. `vendor` keeps the review for the shop's Trust Score if the product is deleted. `Product.rating_avg` and `rating_count` are kept up to date from visible reviews.
- `Cart(user)`, `CartItem(cart, product, qty)`
- `Checkout(number SB-xxxxx, user, address snapshot, payment_method, payment_status, subtotal, delivery_fee, discount, total, is_plus, created_at, refund_amount, refunded_amount, refunded_at, refunded_by)`: what the customer pays once. Refunds (`orders/refunds.py`): when a shop order paid with Khalti or eSewa is cancelled, or a payment is verified after its order was already cancelled, `refund_amount = sum(total of cancelled shop orders)`; the admin sends it back by hand (sandbox) and marks it done, so `refund due = refund_amount - refunded_amount`. `Order(checkout, vendor, status, subtotal, delivery_fee, total, promised_by, packed/shipped/delivered/cancelled timestamps, cancelled_by)`: one per shop in the checkout, so each vendor moves only its own part. `OrderItem(order, product (kept null if deleted), title, image, options, unit_price, qty)` stores a snapshot. The status the customer sees is the slowest live shop order (all cancelled gives Cancelled).
- `Payment(checkout, provider[khalti|esewa], ref (our id sent to the gateway), pidx, amount, status[initiated|completed|failed], gateway_txn, raw JSONB, verified_at)`: one row per attempt. The checkout becomes paid only when the gateway confirms it (Khalti lookup API, eSewa signed response or status API) and the amount matches. Online orders cannot be packed before that; unpaid ones are cancelled after `PAYMENT_TIMEOUT_MINUTES` by `expire_unpaid`, which asks the gateway first.
- `Coupon(code, description, kind[percent|flat], value, audience[all|plus|new], min_subtotal, max_discount, valid_from, valid_to, per_user_limit, is_active)`. `Cart.coupon` holds the applied code; `Checkout.coupon` and `coupon_code` record it; `Order.discount` is each shop's proportional share (`apps/orders/coupons.py`).
- `PlusPlan(code, name, price, period_days, trial_days, is_active, sort)`; `PlusMembership(user (one row), plan, status[trial|active|cancelled|expired], current_period_end, trial_used, cancelled_at)`; `PlusPurchase(number PL-xxxxx, user, plan, amount, period_days, status[unpaid|paid])`. A purchase is paid through `Payment` like a checkout (a Payment belongs to exactly one checkout or one purchase); a verified payment adds `period_days` after the time left. Nothing renews automatically (the sandboxes have no recurring payments), so Cancelled only means "do not show me as renewing"; `expire_memberships` sets Expired after the end date.
- `Interaction(user, product, kind[view|cart|order|rating], value, ts)` for the recommender. Recorded where it happens: a logged-in customer opening a product page (once a day per product), a bag add, an order item, a review (one rating row kept equal to the stars).
- `VendorTrust(vendor, day, score, band, is_new, components JSONB, stats JSONB, computed_at)`: one row per shop per day (history for the V6 trend). The latest score is copied to `Vendor.trust_score` and `Vendor.trust_is_new` so search can filter and sort on it. Recomputed by signals when an order or review of the shop changes, when a shop is approved, and daily by `refresh_trust`.
- `MatchCandidate(product_a, product_b, score, breakdown JSONB, status[auto|borderline|confirmed|rejected], decided_by, decided_at, created_at)`, one row per pair; an admin-rejected pair is never regrouped
- `ClassifierFlag(product, reason[category|price], detail JSONB, status[open|dismissed|actioned|resolved], decided_by, decided_at, created_at)`; resolved = the vendor changed or withdrew the product
- `Synonym(term, maps_to, is_active)`: search synonyms, both ways (jutta = shoes); starting list in migration `search/0002`, more added in Django admin. `IndexVersion(token)`: one row whose token changes when products, categories, shops or synonyms change, so every server process rebuilds its in-memory search index.
- `EvalRun(algorithm, metrics JSONB, params JSONB, ran_at)`: written by `python manage.py run_evaluations` (`apps/evaluation/runners.py`).

## REST API (prefix /api, JSON, JWT bearer)
Auth: `POST auth/register/`, `POST auth/login/`, `POST auth/refresh/`, `GET/PATCH me/`, `GET/POST me/addresses/`
Catalog: `GET home/`, `GET categories/`, `GET categories/:id/spec-template/`, `GET products/?category=&q=&min_price=&max_price=&min_trust=&delivery=&sort=`, `GET products/:slug/`, `GET products/:slug/reviews/`, `POST products/:slug/reviews/`, `PATCH/DELETE reviews/:id/`, `PATCH admin/reviews/:id/` (hide), `GET vendors/:slug/`
Search: `GET search/?q=&category=&min_price=&max_price=&vendor=&sort=best|price_asc|price_desc|new&exact=1&page=` returns the page (`count, next, previous, results`) plus `query, corrected_query, changes, exact, sort, shop_count, categories`. Also `min_trust=` (shop Trust Score at least this) and `sort=trust` (shop score first, then relevance).
Recommend: `GET recommendations/?for=home|product&product=:slug` returns `{strategy: hybrid|content|popular, results}`. Home leaves out products the customer already touched; product pages leave out the product itself and anything bought, and top up only from the same category.
Compare: `GET products/:slug/compare/?budget=&min_ram=&rank=cheapest|balanced|trusted` returns `product`, `specs`, `offers` (price, trust, rating, delivery, fit, score, labels, eligible), `best_pick`, `reason`, `alternatives` (with differences), `needs_available`, `is_plus`; `GET vendor/products/match/?category=&title=&specs=&exclude=` (V4 match prompt); `GET admin/matches/?status=` and `POST admin/matches/:id/confirm|split/` (A3)
Classify: `POST vendor/classify/` with `{title, description, category, price, product}` returns `{enough_data, suggestions [{id, path, confidence}], category_flag, price {n, z, low, high, position, ok}}`
Cart/Orders: `GET/POST/PATCH/DELETE cart/`, `POST checkout/`, `GET orders/`, `GET orders/:number/`, `POST orders/:number/cancel/`
Payments: `GET payments/methods/`, `POST payments/khalti/initiate/`, `GET payments/khalti/callback/`, `POST payments/esewa/initiate/`, `GET payments/esewa/callback/`, `GET payments/esewa/failed/:ref/` (initiate takes `{number}` of an already placed checkout)
Plus: `GET plus/plans/`, `POST plus/start-trial/`, `POST plus/subscribe/` (`{plan, provider}`), `POST plus/cancel/`, `GET plus/me/`. Coupons in the bag: `POST/DELETE cart/coupon/`
Vendor: `POST vendors/apply/`, `GET vendor/summary/`, `GET/POST vendor/products/`, `PATCH vendor/products/:id/`, `GET vendor/orders/?status=`, `PATCH vendor/orders/:id/status/`, `GET vendor/trust-score/` (score, parts, 12-week trend, tips), optional: `GET vendor-plans/`, `GET vendor/plan/`, `POST vendor/plan/pay/`
Admin: `GET admin/summary/`, `GET admin/vendors/?status=`, `POST admin/vendors/:id/approve|reject/`, `GET admin/matches/?status=borderline`, `POST admin/matches/:id/confirm|split/`, `GET/PATCH admin/plus-plans/`, `GET/PATCH admin/vendor-plans/`, `GET/POST admin/coupons/`, `GET/PATCH admin/coupons/:id/`, `GET admin/refunds/?status=due|done`, `POST admin/refunds/:number/done/`, `PATCH admin/plus-plans/:id/`, `GET/PUT admin/categories/:id/spec-template/`, `GET admin/algorithm-results/`, `POST admin/algorithm-results/run/`, `GET admin/flags/?status=`, `POST admin/flags/:product_id/approve|send-back/`

## Permissions
DRF permission classes `IsAdmin`, `IsVendor`, `IsCustomer`; vendors only see own products and orders; order status changes validated by a small state machine (`Placed->Packed->Shipped->Delivered`, `Placed->Cancelled`).

## Seed data
`python manage.py seed_demo [--small] [--seed 13] [--reset] [--evaluate]` creates 10 categories with spec templates, 40 approved shops (plus 3 waiting and 1 rejected), 580 products (phones, laptops and audio sold by several shops, so comparison is meaningful), 300 customers (60 Plus), about 1,400 orders, 800 reviews from verified buyers and 13,000 interactions, about 50 borderline matches and 8 flagged products. All demo accounts end in `@sbmvs-demo.test` (password `demo-pass-2082`); `--reset` removes only them. How the data is made and the measured numbers (two runs): `docs/RESULTS.md`.

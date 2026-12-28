# SBMVS backend (Django 5 + DRF) and how to run everything

Commands are for **Windows PowerShell** from the repository root (`d:\sbmvs`).
Needs: Python 3.12+ (tested on 3.14), Node 20+, PostgreSQL 15+.

## 1. Database (once)

Open a terminal where `psql` works (PostgreSQL's `bin` folder on PATH) and run:

```powershell
psql -U postgres
```

At the `postgres=#` prompt:

```sql
CREATE USER sbmvs WITH PASSWORD 'sbmvs_dev';
CREATE DATABASE sbmvs OWNER sbmvs;
ALTER USER sbmvs CREATEDB;   -- pytest creates and drops test_sbmvs
\q
```

Check: `psql -U sbmvs -h localhost -d sbmvs -c "select version();"`

## 2. Backend setup (once)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env        # then edit .env: DJANGO_SECRET_KEY and DB_PASSWORD
python manage.py migrate
python manage.py seed_catalog      # sub-categories and starting spec templates (safe to re-run)
python manage.py createsuperuser   # the ONLY way to create an Admin
```

If `Activate.ps1` is blocked, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## 3. Run the backend

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py runserver          # http://localhost:8000
```

Django admin: http://localhost:8000/django-admin/

## 4. Run the tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pytest
```

Tests run on PostgreSQL (database `test_sbmvs`, created and dropped automatically).

### Optional seller plans

Off by default (`VENDOR_PLANS_ENABLED=false`): the endpoints answer 404 and nothing changes. To try them,
set `VENDOR_PLANS_ENABLED=true` in your own `.env`, then:

```powershell
python manage.py seed_vendor_plans            # placeholder plans: Rs. 1,500 / 30 days, Rs. 15,000 / 365 days, 500 listings
python manage.py seed_vendor_plans --grant 30 # also give approved shops 30 free days, so no shop disappears at once
python manage.py expire_vendor_plans          # daily, next to expire_memberships
```

While on, a shop chooses a plan when applying, pays after approval, and only a shop with a paid period can
publish (up to its listing limit) and be seen or bought from.

## 5. Run the frontend

```powershell
cd frontend
npm install        # once
npm run dev        # http://localhost:5173
```

Vite forwards `/api/...` to `http://localhost:8000`, so run the backend at the same time.

## 6. Try the API by hand

With the backend running, in a second PowerShell window:

```powershell
# register a customer (role can be "customer" or "vendor"; "admin" is rejected)
$body = @{ email="sita@example.com"; password="Kathmandu#2082"; name="Sita"; role="customer" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/auth/register/ -ContentType "application/json" -Body $body

# log in and keep the access token
$login = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/auth/login/ -ContentType "application/json" `
  -Body (@{ email="sita@example.com"; password="Kathmandu#2082" } | ConvertTo-Json)
$h = @{ Authorization = "Bearer $($login.access)" }

Invoke-RestMethod -Uri http://localhost:8000/api/me/ -Headers $h                    # your profile
Invoke-RestMethod -Uri http://localhost:8000/api/auth/check/customer/ -Headers $h   # 200
Invoke-RestMethod -Uri http://localhost:8000/api/auth/check/admin/ -Headers $h      # 403 Forbidden
```

## API so far (prefix `/api/`)

| Method | Path | Who | Notes |
|---|---|---|---|
| POST | `auth/register/` | anyone | `{email, password, name, phone, role: customer\|vendor}` returns user + `access` + `refresh` |
| POST | `auth/login/` | anyone | `{email, password}` returns `access`, `refresh`, `user` |
| POST | `auth/refresh/` | anyone | `{refresh}` returns a new `access` |
| GET/PATCH | `me/` | logged in | name and phone can be changed; email and role cannot |
| GET/POST | `me/addresses/` | logged in | own addresses only; first one becomes the default |
| GET | `locations/` | anyone | the 7 provinces and 77 districts used to check addresses |
| GET | `auth/check/admin\|vendor\|customer/` | that role | test endpoints for the role guards (200 / 403) |
| GET | `vendors/apply/` | vendor | form options (categories), own application, `can_apply` |
| POST | `vendors/apply/` | vendor | multipart: `shop_name, main_category, about, pan_no, contact_mobile, logo?, registration_doc`; becomes `pending` |
| GET | `vendor/summary/` | approved vendor | V2: `stats` (sales this month, orders to pack, Plus to pack, live products), `low_stock` and `trust` |
| GET | `admin/vendors/?status=pending\|active\|rejected` | admin | A2 table + `counts` per status |
| GET | `admin/vendors/:id/` | admin | application detail |
| GET | `admin/vendors/:id/document/` | admin | private registration document |
| POST | `admin/vendors/:id/approve/` | admin | pending to active |
| POST | `admin/vendors/:id/reject/` | admin | `{reason}` required; pending to rejected (vendor can re-apply) |
| GET | `home/` | anyone | C1 data: top-level categories, newest products, shops |
| GET | `categories/` | anyone | active categories as a two-level tree |
| GET | `categories/:id/spec-template/` | anyone | spec fields for that category (own or inherited from parent) |
| GET | `products/?category=&q=&min_price=&max_price=&vendor=&sort=new\|price_asc\|price_desc` | anyone | active products of approved shops (paginated) |
| GET | `products/:slug/` | anyone | detail with labelled specs, variants, images |
| GET/POST | `vendor/products/` | approved vendor | own products (`?status=`, `counts`); create as JSON with `specs` and `variants` |
| GET/PATCH/DELETE | `vendor/products/:id/` | approved vendor | publish with `{"status": "active"}` (needs at least one photo) |
| POST | `vendor/products/:id/images/` | approved vendor | multipart `images` (one or more, max 6 per product) |
| DELETE | `vendor/products/:id/images/:image_id/` | approved vendor | a published product keeps at least one photo |
| GET/POST | `admin/categories/` | admin | tree incl. inactive; create `{name, parent?}` (two levels) |
| PATCH | `admin/categories/:id/` | admin | rename, sort, activate/deactivate |
| GET/PUT | `admin/categories/:id/spec-template/` | admin | `{fields: [...]}`, rules in `apps/catalog/specs.py` |
| GET | `products/:slug/reviews/` | anyone | `summary` (average, count, stars 5..1), visible reviews newest first, `me.state` = can / reviewed / cannot |
| POST | `products/:slug/reviews/` | customer | `{rating 1..5, text?}`; only after the shop order with this product is Delivered; one per product (403 / 400 otherwise) |
| PATCH/DELETE | `reviews/:id/` | author | edit or remove own review; the product average is recomputed |
| PATCH | `admin/reviews/:id/` | admin | `{is_hidden}`; hidden reviews are kept but not shown or counted |
| GET | `recommendations/?for=home` or `?for=product&product=:slug` | anyone (personal when logged in) | `strategy` (hybrid / content / popular) and `results` (product cards) |
| GET | `vendors/:slug/` | anyone | C11 shop page: about, product count, review average, `trust` (score, band, is_new, parts) |
| GET | `vendor/trust-score/` | approved vendor | V6: score, band, parts (`value` 0..1, `shown`, `weight`, `from_market`), 12-week `trend`, `tips` |
| GET | `search/?q=&category=&min_price=&max_price=&vendor=&min_trust=&sort=&exact=1&page=` | anyone | C2, algorithm 3: `corrected_query` and `changes` for "Did you mean", `exact=1` searches the words as typed; `sort` best (default with q) / trust / price_asc / price_desc / new; `min_trust` 0..100; `categories` counts and `shop_count` for the filter panel |
| POST/DELETE | `cart/coupon/` | customer | `{code}`: apply (checked now and again at checkout) or remove; the bag shows `discount`, per-shop shares and `coupon.error` if it stops applying |
| GET | `plus/plans/` | anyone | plans on offer (prices from the database) |
| GET | `plus/me/` | customer | `is_member`, `status` (free / trial / active / cancelled), `period_end`, `days_left`, `can_start_trial` |
| POST | `plus/start-trial/` | customer | `{plan}`; once per account |
| POST | `plus/subscribe/` | customer | `{plan, provider: khalti\|esewa}`; returns the payment step; time is added only after the payment is verified |
| POST | `plus/cancel/` | customer | benefits stay until the period ends; nothing renews by itself |
| GET, PATCH | `admin/plus-plans/`, `admin/plus-plans/:id/` | admin | price, trial_days, period_days, is_active |
| GET | `vendor-plans/` | anyone | optional seller plans; **404 while `VENDOR_PLANS_ENABLED` is off** (as are the next three) |
| GET | `vendor/plan/` | approved vendor | plan, `status` (none / unpaid / active / expired), `days_left`, `listings_used`, `can_sell`, plans, paid periods |
| POST | `vendor/plan/pay/` | approved vendor | `{plan, provider: khalti\|esewa}`; returns the payment step; time is added after verification; callback goes to `/vendor/plan` |
| GET, PATCH | `admin/vendor-plans/`, `admin/vendor-plans/:id/` | admin | price, period_days, listing_limit, is_active |
| GET/POST, GET/PATCH | `admin/coupons/`, `admin/coupons/:id/` | admin | percent or flat, audience all / plus / new, min spend, cap, dates, uses per customer |
| GET | `admin/refunds/?status=due\|done` | admin | checkouts paid online with cancelled shop orders: `refund_due`, cancelled shops, gateway ref |
| POST | `admin/refunds/:number/done/` | admin | the money was sent back by hand (sandbox); the customer's order then shows "sent back" |
| GET/POST | `cart/` | customer | bag grouped by shop with totals; add `{product, qty, options}` (same product and options merge) |
| PATCH/DELETE | `cart/items/:id/` | customer | change `{qty}` (1 to `MAX_QTY_PER_ITEM`, within stock) or remove |
| POST | `checkout/` | customer | `{address, payment_method: cod, save_address?}`; one Checkout `SB-2xxxx`, one Order per shop, stock taken |
| GET | `orders/?status=active\|delivered\|cancelled` | customer | own checkouts with a summary status and per-shop status |
| GET | `orders/:number/` | customer | C7 detail: shops, items, timeline |
| POST | `orders/:number/cancel/` | customer | `{order?}` cancels one shop's order or all; only while `placed`; stock goes back |
| GET | `vendor/orders/?status=` | approved vendor | own orders: open first, then Plus, then oldest; `counts` and `next_actions` |
| GET | `payments/methods/` | anyone | Khalti, eSewa, COD with `available` (Khalti needs `KHALTI_SECRET_KEY`) |
| POST | `payments/khalti\|esewa/initiate/` | customer | `{number}`; Khalti gives `{type: redirect, url}`, eSewa gives `{type: form, url, fields}` to POST |
| GET | `payments/khalti/callback/?pidx=` | gateway redirect | checks with Khalti lookup (status and amount), then redirects to `/orders/:number?payment=paid\|failed\|pending` |
| GET | `payments/esewa/callback/?data=` | gateway redirect | checks the HMAC signature, uuid and amount, then redirects the same way |
| GET | `payments/esewa/failed/:ref/` | gateway redirect | asks the eSewa status API; otherwise the attempt is failed and the customer can retry |
| GET | `products/:slug/compare/?budget=&min_ram=&rank=cheapest\|balanced\|trusted` | anyone | C4, algorithm 4: offers of the product group with scores and labels, `best_pick`, `reason`, `alternatives` |
| GET | `vendor/products/match/?category=&title=&specs=&exclude=` | approved vendor | V4 match prompt: best existing listing, decision, per-attribute parts |
| GET | `admin/matches/?status=borderline\|auto\|confirmed\|rejected` | admin | A3 pairs with breakdown and `counts` |
| POST | `admin/matches/:id/confirm/`, `admin/matches/:id/split/` | admin | group the pair, or keep (or make) them separate |
| POST | `vendor/classify/` | approved vendor | V4, algorithm 5: `{title, description?, category?, price?, product?}` returns `suggestions`, `category_flag`, `price` (usual range, z, ok) |
| GET | `admin/flags/?status=open\|dismissed\|actioned` | admin | products held by the category or price check, with the evidence and `counts` |
| POST | `admin/flags/:product_id/approve/`, `admin/flags/:product_id/send-back/` | admin | publish it (same values not flagged again) or back to draft for the vendor |
| GET | `admin/summary/` | admin | A1: vendors waiting, active vendors, orders today, Plus members; "Needs your decision" list |
| GET | `admin/algorithm-results/` | admin | newest EvalRun of each algorithm and the headline numbers |
| POST | `admin/algorithm-results/run/` | admin | run every evaluation now and store it; `errors` lists the ones without enough data |
| PATCH | `vendor/orders/:id/status/` | approved vendor | `{status}`; rules in `apps/orders/status.py` (placed→packed→shipped→delivered, placed→cancelled) |

## Layout

```
backend/
  config/settings/base.py   settings, all secrets from .env
  config/settings/algo.py   every algorithm weight, threshold and limit
  apps/common/permissions.py  IsAdmin, IsVendor, IsCustomer
  apps/accounts/            User (email login, role), Address, auth endpoints, tests
  apps/vendors/             Vendor (shop), apply, admin approve/reject (services.py), tests;
                            optional seller plans: VendorPlan, VendorSubscription, VendorPlanPurchase,
                            plans.py = rules, plan_views.py, seed_vendor_plans and expire_vendor_plans
  apps/catalog/             Category, SpecTemplate, Product (JSONB specs), Variant, ProductImage;
                            specs.py = template and spec rules (pure Python); seed_catalog command
  apps/orders/              Cart, Checkout, Order (one per shop), OrderItem (snapshots);
                            status.py = status machine (pure Python), services.py = place and change rules
  apps/membership/          PlusPlan, PlusMembership, PlusPurchase; lifecycle.py = pure rules; seed_plus and
                            expire_memberships commands
  apps/orders/coupons.py    coupon rules: discount formula, split across shops (pure functions)
  apps/reviews/             Review (verified buyers only); services.py = who may review, product average
  apps/payments/            Payment (one row per attempt); gateways.py = Khalti and eSewa calls and the
                            eSewa HMAC signature; services.py = verify and mark paid; expire_unpaid command
  apps/search/              ALGORITHM 3. core.py = normalise, two-row Levenshtein, correction, field-weighted
                            score (pure Python); services.py = index from the catalog; Synonym, IndexVersion;
                            evaluate.py = typo queries and hit-rate@10 versus ILIKE
  apps/evaluation/          EvalRun; runners.py (one per algorithm, A1 headlines); run_evaluations command;
                            views.py = A1 summary, algorithm results, run all
  apps/recommend/           ALGORITHM 1. core.py = implicit scores, cosine, item-based CF, TF-IDF, blend
                            (plain Python, sparse dicts); services.py = model cache and rails; Interaction;
                            signals.py records bag, order and rating; evaluate.py = Precision@K and RMSE
  apps/compare/             ALGORITHM 4. core.py = match score with the two rules, best pick, alternatives
                            (pure Python); services.py = grouping on save, admin decisions, compare page;
                            MatchCandidate; evaluate.py = matching accuracy and best pick versus cheapest
  apps/classify/            ALGORITHM 5. core.py = multinomial Naive Bayes (Laplace, log space), log-price z
                            (pure Python); services.py = checks on publish, admin decisions; ClassifierFlag;
                            evaluate.py = accuracy, confusion matrix, flag precision/recall on injected errors
  apps/trust/               ALGORITHM 2. core.py = Bayesian rating, parts, score, bands (pure Python);
                            services.py = counts from orders and reviews; badge.py; signals.py; refresh_trust command
  private_media/            registration documents, never served publicly (not in Git)
  apps/seed/                seed_demo command: data.py = catalog, names, shop qualities; build.py = how the
                            demo data is made (explained in its docstring) and reset
```

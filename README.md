# SBMVS: Subscription Based Multi-Vendor Store

A marketplace where many independent Nepali shops sell in one place. Customers shop from several
sellers in one bag, pay with Khalti, eSewa or cash on delivery, and can join **Plus** for free
delivery and member offers. Admins approve shops, review product matches and check flagged listings.

TU BCA Project III (CACS452), Nepal Kasthamandap College.
Team: Dibash Giri, Om Prakash Bhat. Supervisor: Shyam Maharjan.

## Five algorithms, written by us

Each one lives in its own Django app with unit tests and an evaluation that stores its numbers.

| # | Algorithm | Where it shows | Code |
|---|---|---|---|
| 1 | Hybrid recommender: item-based collaborative filtering + TF-IDF content, blended | "Picked for you", "You may also like" | `backend/apps/recommend` |
| 2 | Vendor Trust Score: Bayesian rating, on-time delivery, cancellations, reply speed | Shop badges, vendor Trust Score page, best pick | `backend/apps/trust` |
| 3 | Typo-tolerant search: Levenshtein distance, synonyms (Romanized Nepali), field weights | Search, "Did you mean" | `backend/apps/search` |
| 4 | Offer matching and best pick: weighted spec similarity, multi-criteria ranking | Compare sellers page, admin match review | `backend/apps/compare` |
| 5 | Naive Bayes category check and log-price outlier check | Vendor add-product form, flagged products | `backend/apps/classify` |

Formulas and pseudocode: [docs/ALGORITHMS.md](docs/ALGORITHMS.md).
Measured results, with how the demo data was made and what the numbers do and do not show:
[docs/RESULTS.md](docs/RESULTS.md).

## Stack

React 18 + Tailwind (Vite) · Django 5 + Django REST Framework · PostgreSQL (JSONB for product
specifications) · JWT login · Khalti and eSewa sandbox payments.
Three roles only: Admin, Vendor and Customer.

## Run it

Full steps for a new computer are in [START_GUIDE.md](START_GUIDE.md). In short, after setup:

```powershell
# terminal 1
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py seed_demo          # demo shops, products, customers, orders (optional)
python manage.py runserver

# terminal 2
cd frontend
npm install
npm run dev                         # http://localhost:5173
```

Demo accounts made by `seed_demo` end in `@sbmvs-demo.test` and share the password
`demo-pass-2082`; the command prints one shop and one customer to log in with. Make the admin
account yourself with `python manage.py createsuperuser`.

Tests: `cd backend` then `pytest` (406 tests, on PostgreSQL).

## Folders

```
backend/    Django project: config/ (settings, algorithm weights in settings/algo.py), apps/ (one app per area)
frontend/   React app: src/pages (shop, vendor, admin, account), src/components
docs/       project, architecture, algorithms, design system, screens, build order, results
design/     the HTML prototype and screen images (names and prices there are placeholders)
proposal/   the approved project proposal
```

API endpoints: [backend/README.md](backend/README.md). Architecture and data model:
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

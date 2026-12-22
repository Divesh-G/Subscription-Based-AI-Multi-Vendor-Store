# SBMVS: Subscription Based Multi-Vendor Store

TU BCA Project III (CACS452), Nepal Kasthamandap College. Team: Dibash Giri, Om Prakash Bhat. Supervisor: Shyam Maharjan.
You are helping two students build this. Marks depend on going beyond CRUD, so the five algorithms are written by us (NumPy is fine, no library that does the whole job) and measured for the report.

## Read these first (in this order)
1. `docs/PROJECT.md` what and why, roles, Plus membership, scope
2. `docs/ARCHITECTURE.md` stack, folder layout, Django apps, database, REST API
3. `docs/ALGORITHMS.md` the five algorithms with formulas, pseudocode, tests, evaluation
4. `docs/DESIGN_SYSTEM.md` "Atelier" tokens, type, components, rules
5. `docs/SCREENS.md` all 22 screens: route, role, components, API, algorithm
6. `docs/BUILD_ORDER.md` 13 steps with a done-check for each
7. `design/interface-design.html` open in a browser: every screen, toggle Interface / Wireframe. `design/homepage.html` is the homepage. `design/screens/` has PNGs.

## Stack
React + Tailwind (tokens in `design/tailwind.config.js`), Django + DRF, PostgreSQL (JSONB for specs), JWT auth, Khalti and eSewa sandbox + Cash on Delivery.

## Hard rules
- Three roles only: Admin, Vendor, Customer. No riders, no dispatch. Order status: Placed, Packed, Shipped, Delivered, Cancelled.
- Plus prices, vendor plan prices, coupon values and every algorithm weight are DATA or settings, never hard-coded in views.
- Each algorithm lives in its own Django app with unit tests (`apps/search`, `apps/trust`, `apps/recommend`, `apps/compare`, `apps/classify`).
- All names, prices and scores in `design/` are placeholders. Do not ship them as real data. The seed script makes the realistic sample data.
- The prototype is plain HTML/CSS. Port it to React components; copy the tokens, do not copy the markup blindly.
- Follow the design rules: no gradients on surfaces, no glassmorphism, corners 0 to 4 px, almost no shadows, terracotta only for actions and one-word emphasis, hairline rules instead of card boxes.
- Vendor subscription (vendors pay to sell) is an OPTIONAL module that is not in the approved proposal. Build it last and behind a setting `VENDOR_PLANS_ENABLED=false` until the supervisor confirms.
- Keep code explainable in a viva: small functions, docstrings stating the formula.

## Working style
Build in the order of `docs/BUILD_ORDER.md`. After each step run the tests, then summarise what changed in two lines. Ask before adding a dependency.

# Project overview

**Name:** Subscription Based Multi-Vendor Store (working brand **SBMVS**, tagline सबै पसल, एउटै बजार).
**Idea:** An online marketplace for Nepal. Many independent vendors run shops, customers buy from several shops in one cart, and can join a paid **Plus** membership.

## Problem it solves
Customers cannot tell which seller to trust, cannot compare the same product across sellers, find generic recommendations, and lose results to spelling mistakes (including Romanized Nepali). Small vendors lack a trusted place to sell. See `proposal/SBMVS_Project_Proposal_v3.docx` for objectives and literature.

## Roles
| Role | Can do |
|---|---|
| Admin | approve or reject vendors, manage users, plans, coupons, category spec templates, review borderline product matches and flagged products, view algorithm results |
| Vendor | apply to sell, manage products and category specs, handle orders (Placed to Delivered), see sales and own Trust Score |
| Customer | search, view products and Trust Score, get recommendations, compare offers and alternatives, cart, checkout, pay, join Plus, track or cancel orders, rate and review |
All roles sign up and log in. Login screen offers "I want to shop / I want to sell".

## Plus membership (customer)
7-day free trial, then paid monthly or yearly. Benefits: free delivery, member coupons (e.g. PLUS10), priority order processing (Plus orders sort first in the vendor queue). When trial or paid period ends the account returns to Free automatically (a daily job). Prices are undecided: admin-editable. Placeholders used in the design: Rs. 250/month, Rs. 2,500/year.

## Vendor plans (optional, NOT in proposal, confirm with supervisor)
The latest brief says vendors pay a monthly or yearly subscription to sell. Design shows V1 "Apply to sell" with plan choice and admin A4 plan table. Placeholders: Rs. 1,500/month, Rs. 15,000/year, 500 listing limit. Gate behind a setting.
Built behind `VENDOR_PLANS_ENABLED=false`: plan choice at apply, payment after approval (`/vendor/plan`), publishing and visibility only with a paid period, A4 seller plan table. Switching it on hides every shop without a paid period, so run `seed_vendor_plans --grant N` first.

## Payments
Khalti and eSewa in sandbox mode, plus Cash on Delivery. Order is created as Placed; online payments mark `payment_status=paid` on verified callback.

## Order status
Placed, Packed, Shipped, Delivered, Cancelled. Vendor moves status. Customer can cancel only while Placed. Plus orders sort first.

## Out of scope
Riders, dispatch, live GPS, multi-currency, mobile apps, real ML training pipelines.

## Open items
- Confirm vendor subscription with supervisor.
- Confirm Plus prices.
- Verify references [3] to [11] in the proposal.
- Confirm TU "BCA New Syllabus 2082" report format with the coordinator.

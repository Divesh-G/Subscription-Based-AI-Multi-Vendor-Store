# SBMVS start guide

How to install, set up and run SBMVS on Windows. Do part 1 once per computer and part 2 once per copy of the project. After that, part 3 is all you need each day.

Run every command in **PowerShell** (VS Code: Terminal > New Terminal).

---

## Part 1. Install the tools (once per computer)

| Tool | Version | Download | Check it worked |
|---|---|---|---|
| Git | any recent | https://git-scm.com/download/win | `git --version` |
| Python | 3.12 or newer | https://www.python.org/downloads/ (tick **"Add python.exe to PATH"**) | `python --version` |
| Node.js | 20 or newer (LTS) | https://nodejs.org/ | `node --version` and `npm --version` |
| PostgreSQL | 16 or newer | https://www.postgresql.org/download/windows/ (the EDB installer) | see below |

### Installing PostgreSQL
1. Run the installer and keep these components: **PostgreSQL Server, pgAdmin 4, Command Line Tools**. Stack Builder can be unticked.
2. Set a password for the `postgres` superuser. **Write it down.**
3. Keep port **5432** and the default locale, then click Next until it finishes.
4. Add `psql` to PATH so you can type `psql` anywhere:
   - Start menu, search for "Edit the system environment variables", then **Environment Variables**.
   - Under *System variables* select **Path**, click **Edit**, click **New** and add
     `C:\Program Files\PostgreSQL\<version>\bin`, for example `C:\Program Files\PostgreSQL\19\bin`.
   - Click OK and **close and reopen VS Code / PowerShell**.
5. Check it:
   ```powershell
   Get-Service *postgre*     # Status should be Running
   psql --version
   ```

---

## Part 2. Set up the project (once per copy)

### 2.1 Get the code
```powershell
git clone <repository-url> sbmvs
cd sbmvs
```
(Skip this step if the folder is already on your computer.)

### 2.2 Create the database
```powershell
psql -U postgres
```
Enter the `postgres` password from Part 1. At the `postgres=#` prompt type:
```sql
CREATE USER sbmvs WITH PASSWORD 'sbmvs_dev';
CREATE DATABASE sbmvs OWNER sbmvs;
ALTER USER sbmvs CREATEDB;
\q
```
`CREATEDB` lets the tests create and delete their own `test_sbmvs` database.

Check that the new user can connect:
```powershell
psql -U sbmvs -h localhost -d sbmvs -c "select version();"
```
Password: `sbmvs_dev`.

### 2.3 Backend setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```
If `Activate.ps1` is blocked ("running scripts is disabled"), run this once and try again:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Open `backend\.env` in VS Code and set:
- `DJANGO_SECRET_KEY` to a long random string. You can make one with:
  ```powershell
  python -c "import secrets; print(secrets.token_urlsafe(50))"
  ```
- `DB_PASSWORD` to the password you gave the `sbmvs` user (`sbmvs_dev` if you used the one above).

Never commit `.env`. It is already listed in `.gitignore`.

Create the tables and your admin account:
```powershell
python manage.py migrate
python manage.py seed_catalog
python manage.py seed_plus
python manage.py createsuperuser
```
`seed_catalog` adds sub-categories (Mobile phones, Laptops, Clothing, ...) and their starting spec templates. It is safe to run again.
`seed_plus` adds the Plus plans (Monthly, Yearly) and the coupons PLUS10 and WELCOME. The prices (Rs. 250 / Rs. 2,500) are **placeholders** until they are confirmed: change them in the admin area under Plans and coupons. Running it again never overwrites your prices.
`createsuperuser` asks for an email and password. This is the **only** way to make an Admin; the sign-up form only allows Customer or Vendor.

Run the tests:
```powershell
pytest
```
Expected result: `400 passed` (about 45 seconds).

### 2.4 Frontend setup
Open a second terminal:
```powershell
cd frontend
npm install
```

---

## Part 3. Run the system (every day)

You need **two terminals** running at the same time.

### Terminal 1: backend (Django, port 8000)
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py runserver
```
Leave it running. Wait for: `Starting development server at http://127.0.0.1:8000/`

### Terminal 2: frontend (React, port 5173)
```powershell
cd frontend
npm run dev
```
Leave it running. Wait for: `Local: http://localhost:5173/`

PostgreSQL runs as a Windows service, so it starts by itself when the computer starts.

### Open in your browser

| URL | What it is |
|---|---|
| http://localhost:5173 | The React website (shop, vendor area, admin area) |
| http://localhost:8000/api/auth/register/ | Sign-up form (role: `customer` or `vendor`) |
| http://localhost:8000/api/auth/login/ | Log in and get `access` and `refresh` tokens |
| http://localhost:8000/django-admin/ | Django admin: log in with your superuser to see Users and Addresses |

The two API pages are DRF's built-in forms. Scroll down, fill in the JSON or the form, and press **POST**.

### Test payments (sandbox, no real money)
- **eSewa** works without setup (eSewa's public test merchant `EPAYTEST`). On the eSewa page log in with a test eSewa ID `9806800001` to `9806800005`, password `Nepal@123`, token `123456`. If these stop working, check the current test accounts on developer.esewa.com.np.
- **Khalti** is hidden until you add a key. Sign up as a merchant at https://develop-admin.khalti.com (login OTP `987654`), copy the **live_secret_key** of that sandbox account into `backend\.env` as `KHALTI_SECRET_KEY=...` and restart the backend. Pay with test Khalti ID `9800000000` to `9800000005`, MPIN `1111`, OTP `987654`.
- **Cash on delivery** is marked paid when every shop has delivered.
- Online orders that stay unpaid for `PAYMENT_TIMEOUT_MINUTES` (60) are cancelled by `python manage.py expire_unpaid`. Run it by hand, or schedule it in Windows Task Scheduler every 15 minutes.

### Plus membership
- Customers open **Plus** (top right of the category bar) to start the 7-day trial or pay for a plan with Khalti or eSewa.
- `python manage.py expire_memberships` returns ended trials and periods to Free. Schedule it once a day. (Benefits already stop at the end date on their own; the job just updates the status.)

### Search (algorithm 3)
- The search box understands typos ("samsng" finds Samsung and shows **Did you mean**), Romanized Nepali words ("jutta" finds shoes, "kapada" finds clothing) and ranks title matches above brand, category and description matches.
- Add your own synonyms in Django admin (`/django-admin/`, Search > Synonyms). They work at once, no restart.
- The weights and the typo limits are in `backend\config\settings\algo.py`.
- Measure it: `python manage.py run_evaluations --only search` stores hit-rate@10 against the old plain match (ILIKE) as an EvalRun row. It needs products, so run it after the sample data is seeded (Step 13). Add `--no-save` to only print the numbers.

### Trust Score (algorithm 2)
- Every approved shop gets a Trust Score from 0 to 100: rating (40%), on-time delivery (30%), not cancelling (15%) and reply speed (15%). Customers see it next to the shop on product pages, in the bag, on the home page and on the shop page `/vendors/<shop-slug>`. Search can filter by it (60+, 80+, 90+) and sort by it.
- Vendors see the details and tips at **Trust Score** in their dashboard.
- The score updates by itself when an order or review changes. Once a day, also run `python manage.py refresh_trust`, because the marketplace averages move for every shop.
- Weights and limits are in `backend\config\settings\algo.py`.

### Recommendations (algorithm 1)
- The home page shows **Picked for you** to logged-in customers and **Popular now** to visitors. Product pages show **You may also like**.
- It learns from what customers do: viewing a product (logged in), adding it to the bag, ordering it and rating it. Nothing to run by hand: the model refreshes itself every 30 minutes, and each customer's own actions count at once.
- Measure it: `python manage.py run_evaluations --only recommend` stores Precision@5, Precision@10 and RMSE for popularity, CF only, TF-IDF only and the hybrid. It needs the demo data (Step 13) for meaningful numbers.

### Compare sellers (algorithm 4)
- When a vendor publishes a listing, it is matched against other shops' listings by its specifications (brand, model, RAM, storage...) and title. At 85% or more it joins the same product group; 60 to 85% goes to the admin at **Match review**; below 60% it stays separate. While adding a product, the vendor sees "Looks like an existing product" and can copy its specifications.
- On a product sold by more than one shop, customers see **Compare sellers**. That page ranks the offers by price, Trust Score, rating, delivery and the needs they pick (budget, minimum RAM), explains the best pick in one sentence and lists similar products. Shops below Trust Score 60 are shown but never the best pick.
- Thresholds, weights and the two matching rules are in `backend\config\settings\algo.py`.
- Measure it: `python manage.py run_evaluations --only compare` (matching accuracy with and without the rules, best pick versus cheapest).

### Category and price check (algorithm 5)
- While a vendor types a title, **Suggested** shows the category a Naive Bayes model thinks fits, and **Price** shows the usual price range of the chosen category.
- When a product is published and its category looks wrong (the model is at least 70% sure of another one) or its price is far outside the usual range, it is held as **Flagged** instead of going live. The admin decides at **Flagged products**: publish it, or send it back to the vendor with the reason.
- It needs live products to learn from (at least 20 in 2 or more categories; 5 prices per category for the price check). Until then nothing is suggested or flagged.
- Settings are in `backend\config\settings\algo.py`. Measure it: `python manage.py run_evaluations --only classify`.

### Algorithm results (admin overview)
- Log in as admin: the **Overview** page shows the numbers to decide on and **Algorithm results**. **Run all evaluations** measures every algorithm and stores the numbers (EvalRun rows) for the report. Algorithms without enough data say "needs data"; seed the demo data first (Step 13).

### Demo data and the numbers for the report (Step 13)
- `python manage.py seed_demo` fills an empty database with a realistic marketplace: 40 shops, 580 products, 300 customers, about 1,400 orders, 800 reviews. Every demo account ends in `@sbmvs-demo.test` and uses the password `demo-pass-2082`. The command prints one shop and one customer email to try.
- `python manage.py seed_demo --reset` removes the demo accounts and everything that belongs to them and makes them again. Your own accounts are not touched. `--small` makes a quick, small version. `--evaluate` also runs all evaluations.
- The numbers for the report, with how the data was made and what the numbers mean, are in `docs\RESULTS.md`.

### Seller plans (optional, off until the supervisor confirms)
- Vendors paying a monthly or yearly plan to sell is not in the approved proposal, so it is off: `VENDOR_PLANS_ENABLED=false` in `backend\.env`. While it is off nothing about it shows anywhere.
- To try it: run `python manage.py seed_vendor_plans` (adds placeholder plans, Rs. 1,500 a month and Rs. 15,000 a year, 500 listings; never overwrites your prices) and `python manage.py seed_vendor_plans --grant 30` (30 free days for every approved shop). Then set `VENDOR_PLANS_ENABLED=true` and restart the backend. **Without `--grant`, every shop disappears from the store until it pays.**
- Shops then choose a plan when applying and pay under **Seller plan** (`/vendor/plan`, linked from the dashboard). The admin edits plans under **Plans and coupons**.
- `python manage.py expire_vendor_plans` marks ended periods. Schedule it once a day next to `expire_memberships`.

### Stop everything
Press `Ctrl + C` in each terminal. PostgreSQL can keep running.

---

## Part 4. Test the API from PowerShell (optional)

With the backend running, open a third terminal:
```powershell
# 1. Register a customer
$body = @{ email="sita@example.com"; password="Kathmandu#2082"; name="Sita"; role="customer" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/auth/register/ -ContentType "application/json" -Body $body

# 2. Log in and keep the token
$login = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/auth/login/ -ContentType "application/json" -Body (@{ email="sita@example.com"; password="Kathmandu#2082" } | ConvertTo-Json)
$h = @{ Authorization = "Bearer $($login.access)" }

# 3. Use the token
Invoke-RestMethod -Uri http://localhost:8000/api/me/ -Headers $h                    # your profile
Invoke-RestMethod -Uri http://localhost:8000/api/auth/check/customer/ -Headers $h   # ok
Invoke-RestMethod -Uri http://localhost:8000/api/auth/check/admin/ -Headers $h      # error 403 Forbidden (correct)
```
The access token lasts 30 minutes. After that, log in again or send the refresh token to `/api/auth/refresh/`.

---

## Part 5. After pulling new code from Git

```powershell
git pull

cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt   # in case a package was added
python manage.py migrate              # in case a model changed
python manage.py seed_catalog         # in case new starting categories were added
python manage.py seed_plus            # in case Plus plans are missing (never overwrites prices)
python manage.py seed_vendor_plans    # optional seller plans (never overwrites prices)
python manage.py refresh_trust        # recompute every shop's Trust Score
pytest

cd ..\frontend
npm install                           # in case a package was added
```

---

## Part 6. Common problems

| Problem | Fix |
|---|---|
| `psql` is not recognized | PostgreSQL's `bin` folder is not on PATH (Part 1, step 4), or reopen the terminal. You can also run it directly: `& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -U postgres` |
| `connection refused` / `could not connect to server` on migrate | PostgreSQL is not running. Run `Get-Service *postgre*`; if Stopped: `Start-Service postgresql-x64-19` as Administrator (the number is your version) |
| `password authentication failed for user "sbmvs"` | `DB_PASSWORD` in `backend\.env` does not match the password in `CREATE USER` |
| `database "sbmvs" does not exist` | Do Part 2.2 again |
| `permission denied to create database` when running `pytest` | Run in `psql -U postgres`: `ALTER USER sbmvs CREATEDB;` |
| `running scripts is disabled on this system` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `No module named django` | The virtual environment is not active. Run `.\.venv\Scripts\Activate.ps1`; you should see `(.venv)` at the start of the prompt |
| `Port 5173 is in use` | Another `npm run dev` is still open. Close it with `Ctrl + C`, or find it: `Get-NetTCPConnection -LocalPort 5173` |
| `That port is already in use` (8000) | Another `runserver` is open. Close it, or use `python manage.py runserver 8001` (the frontend proxy expects 8000) |
| `DJANGO_SECRET_KEY must be set` | `backend\.env` is missing or `DJANGO_SECRET_KEY` is empty (Part 2.3) |
| Fonts look plain on the React page | The page loads Google Fonts from the internet; check your connection |

---

## Where things are

| Path | What |
|---|---|
| `backend/.env` | Your local secrets and database settings (not in Git) |
| `backend/config/settings/base.py` | Django settings |
| `backend/apps/accounts/` | Users, roles, addresses, login |
| `backend/apps/common/permissions.py` | IsAdmin, IsVendor, IsCustomer |
| `backend/README.md` | Backend details and the API table |
| `frontend/src/` | React code |
| `docs/BUILD_ORDER.md` | What gets built next |

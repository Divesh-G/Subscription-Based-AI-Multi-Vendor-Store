"""seed_demo: a realistic marketplace for demos and honest evaluation numbers.

How the data is made (so the numbers can be explained in the viva):
- Every shop has a hidden quality (excellent / good / average / poor). It sets how fast the shop
  packs, how often it delivers on time, how often it cancels and how its buyers rate it. The Trust
  Score algorithm never sees the quality; it has to find it from the orders and reviews.
- Every product has a hidden quality and popularity. Every customer has favourite categories,
  one or two favourite brands, a budget (price segment), an activity level and a personal rating
  habit (some people rate harshly, some generously). Customers browse in sessions: view a few
  products from a favourite (sometimes a related) category, sometimes add one to the bag and order it.
  Stars = 3.9 + product quality + shop quality + the person's habit + 0.4 for a favourite brand
  - 0.6 if late + noise.
- Run 1 had no favourite brands and no rating habit; there the recommender lost to popularity
  (ratings then depended only on product and shop, so a product's average was the best guess).
  The habits were added after that run; both runs are reported (docs/ALGORITHMS.md, Step 13).
- Orders then move through Placed, Packed, Shipped, Delivered (or Cancelled) with times drawn from
  the shop's quality; only delivered items can be reviewed (verified buyers, as in the app).
- Phones, laptops and audio are sold by several shops with differently written titles, so offer
  matching (algorithm 4) has real work. A few listings with a wrong category or a missing or extra
  zero in the price are published at the end, so the Naive Bayes and price checks (algorithm 5) can
  catch them.
Everything comes from one random seed, so the same command gives the same data.
"""
import math
import random
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.db.models import Avg, Count
from django.utils import timezone

from apps.accounts.models import Address, User
from apps.catalog.models import Category, Product, Variant
from apps.membership.models import PlusMembership, PlusPlan
from apps.orders.models import Checkout, Order, OrderItem
from apps.payments.models import Payment
from apps.recommend.models import Interaction
from apps.reviews.models import Review
from apps.vendors.models import Vendor
from apps.vendors.storage import PrivateStorage

from . import data as D

DOMAIN = "sbmvs-demo.test"
PASSWORD = "demo-pass-2082"
DOC_NAME = "vendors/docs/demo-registration.pdf"
SIZES = {
    "full": {"customers": 300, "mult": 1.0, "sessions": 9, "days": 120},
    "small": {"customers": 30, "mult": 0.3, "sessions": 5, "days": 60},
}


def is_demo_email(email):
    return email.endswith("@" + DOMAIN)


def price_round(x):
    """Rs. 25,437 -> 25,499 (shop-style price); small prices to the nearest 10."""
    if x >= 5000:
        return int(round(x / 500.0) * 500) - 1
    return int(round(x / 10.0) * 10)


class Seeder:
    def __init__(self, seed=13, size="full", log=print):
        self.rng = random.Random(seed)
        self.size = SIZES[size]
        self.log = log
        self.now = timezone.now()
        self.start = self.now - timedelta(days=self.size["days"])
        self.counts = defaultdict(int)

    # ---------- small helpers ----------
    def between(self, a, b):
        return a + (b - a) * self.rng.random()

    def when(self, a, b):
        """A random moment between two datetimes."""
        return a + timedelta(seconds=self.between(0, max((b - a).total_seconds(), 1)))

    def n(self, x):
        return max(1, int(round(x * self.size["mult"])))

    # ---------- run ----------
    def run(self):
        call_command("seed_catalog", stdout=_Quiet())
        call_command("seed_plus", stdout=_Quiet())
        self.cats = {c.name: c for c in Category.objects.select_related("parent")}
        self.top = {c.slug: c for c in Category.objects.filter(parent=None)}
        self.doc = self.registration_doc()
        self.shops()
        self.catalog()
        self.customers()
        self.activity()
        self.save_orders()
        self.reviews()
        self.finish()
        return dict(self.counts)

    # ---------- shops ----------
    def registration_doc(self):
        storage = PrivateStorage()
        if not storage.exists(DOC_NAME):
            storage.save(DOC_NAME, ContentFile(b"%PDF-1.4\n% demo registration document\n"))
        return DOC_NAME

    def quality(self):
        r, acc = self.rng.random(), 0.0
        for name, (share, *_rest) in D.QUALITY.items():
            acc += share
            if r <= acc:
                return name
        return "good"

    def shops(self):
        hashed = make_password(PASSWORD)
        towns = self.rng.sample(D.TOWNS, len(D.TOWNS))
        self.shop_list, i = [], 0
        for slug, count, endings in D.SHOP_KINDS:
            for k in range(max(2, self.n(count)) if slug == "electronics" else self.n(count)):
                name = f"{towns[i % len(towns)]} {endings[k % len(endings)]}"
                i += 1
                self.shop_list.append(self.make_shop(name, slug, "active", hashed, k))
        # applications waiting for the admin, and one rejected
        for status in ("pending", "pending", "pending", "rejected"):
            name = f"{towns[i % len(towns)]} {self.rng.choice(['Traders', 'Collection', 'Mart'])}"
            i += 1
            self.make_shop(name, self.rng.choice(list(self.top)), status, hashed, 0)
        self.by_kind = defaultdict(list)
        for s in self.shop_list:
            self.by_kind[s["kind"]].append(s)

    def make_shop(self, name, kind, status, hashed, k):
        first, last = self.rng.choice(D.FIRST), self.rng.choice(D.LAST)
        self.shop_no = getattr(self, "shop_no", 0) + 1
        email = f"shop{self.shop_no}.{name.split()[0].lower()}@{DOMAIN}"
        user = User.objects.create(email=email, password=hashed, role="vendor", name=f"{first} {last}",
                                   phone=f"98{self.rng.randint(10000000, 49999999)}",
                                   date_joined=self.when(self.start - timedelta(days=200), self.start))
        quality = self.quality()
        new = status == "active" and k == 1 and kind in ("electronics", "fashion")  # a few young shops
        v = Vendor.objects.create(
            user=user, shop_name=name, main_category=self.top[kind], status=status,
            about=f"{name} sells {self.top[kind].name.lower()} with delivery across Nepal. Family run, honest prices.",
            pan_no=str(self.rng.randint(100000000, 999999999)), contact_mobile=f"98{self.rng.randint(10000000, 49999999)}",
            registration_doc=self.doc, reject_reason="Registration document is not readable." if status == "rejected" else "",
            reviewed_at=self.start - timedelta(days=5) if status in ("active", "rejected") else None,
        )
        applied = self.now - timedelta(days=self.rng.randint(1, 4)) if status == "pending" else user.date_joined
        Vendor.objects.filter(pk=v.pk).update(applied_at=applied)
        self.counts["shops" if status == "active" else f"shops_{status}"] += 1
        return {"vendor": v, "kind": kind, "quality": "good" if new else quality, "new": new}

    # ---------- catalog ----------
    def add(self, shop, category, title, price, specs, variants=(), popularity=None):
        p = Product.objects.create(
            vendor=shop["vendor"], category=category, title=title[:160], price=Decimal(price),
            mrp=Decimal(price_round(price * self.between(1.05, 1.25))) if self.rng.random() < 0.4 else None,
            stock=self.rng.choice([0, 2, 4] + [self.rng.randint(6, 60)] * 6), specs=specs,
            description=D.DESCRIPTIONS.get(category.name) or D.DESCRIPTIONS.get(category.slug, ""),
            status="active",
        )
        for i, (key, value) in enumerate(variants):
            Variant.objects.create(product=p, key=key, value=value, sort=i)
        shop_q = D.QUALITY[shop["quality"]][1]
        brand = str(specs.get("brand") or title.split()[0])
        self.products.append({"p": p, "shop": shop, "cat": category.name if category.parent_id else category.slug, "brand": brand,
                              "quality": self.rng.gauss(0, 0.5) + 0.3 * shop_q,
                              "pop": popularity or math.exp(self.rng.gauss(0, 0.8)), "price": float(price)})
        self.counts["products"] += 1
        return p

    def sellers(self, kind, low, high):
        shops = [s for s in self.by_kind[kind] if not s["new"] or self.rng.random() < 0.3]
        return self.rng.sample(shops, min(len(shops), self.rng.randint(low, high)))

    def catalog(self):
        self.products = []
        phones, laptops, audio = self.cats["Mobile phones"], self.cats["Laptops"], self.cats["Audio"]
        colours = ["Black", "Blue", "Silver", "Green", "Graphite"]
        for brand, model, battery, camera, skus in D.PHONES[: self.n(len(D.PHONES))]:
            pop = math.exp(self.rng.gauss(0.3, 0.7))
            for ram, storage, base in skus:
                for shop in self.sellers("electronics", 2, 6):
                    short = self.rng.random() < 0.12
                    shown_model = model.split(" ", 1)[1] if short and " " in model else model
                    title = self.rng.choice(D.PHONE_TITLES).format(brand=brand, model=shown_model, ram=ram, storage=storage)
                    specs = {"brand": brand, "model": shown_model, "ram": ram, "storage": storage}
                    if self.rng.random() < 0.8:
                        specs["battery"] = battery
                    if self.rng.random() < 0.6:
                        specs["camera"] = camera
                    cols = self.rng.sample(colours, 2)
                    self.add(shop, phones, title, price_round(base * self.between(0.95, 1.06)), specs,
                             [("colour", c) for c in cols], pop)
        for brand, model, cpu, ram, storage, screen, base in D.LAPTOPS[: self.n(len(D.LAPTOPS))]:
            for shop in self.sellers("electronics", 1, 3):
                title = self.rng.choice(D.LAPTOP_TITLES).format(brand=brand, model=model, processor=cpu, ram=ram, storage=storage, screen=screen)
                self.add(shop, laptops, title, price_round(base * self.between(0.96, 1.05)),
                         {"brand": brand, "model": model, "processor": cpu, "ram": ram, "storage": storage, "screen": screen})
        for brand, model, kind, hours, base in D.AUDIO[: self.n(len(D.AUDIO))]:
            for shop in self.sellers("electronics", 1, 3):
                specs = {"brand": brand, "model": model}
                if hours:
                    specs["battery_hours"] = hours
                self.add(shop, audio, f"{brand} {model} {kind}", price_round(base * self.between(0.95, 1.06)), specs)
        self.single_seller()
        self.log(f"  products: {self.counts['products']}")

    def unique_titles(self, make, count):
        seen, out, tries = set(), [], 0
        while len(out) < count and tries < count * 20:
            tries += 1
            item = make()
            if item[0] not in seen:
                seen.add(item[0])
                out.append(item)
        return out

    def single_seller(self):
        r = self.rng
        fashion = self.by_kind["fashion"]
        clothing_shops, shoe_shops = fashion[: max(1, len(fashion) * 2 // 3)], fashion[max(1, len(fashion) * 2 // 3) - 1:]

        def clothing():
            noun, mats, aud, lo, hi = r.choice(D.CLOTHING)
            mat = r.choice(mats)
            title = " ".join(x for x in [r.choice(D.CLOTHING_WORDS), mat, noun, r.choice(aud)] if x)
            return title, {"material": mat}, price_round(self.between(lo, hi)), [("size", s) for s in ("S", "M", "L", "XL")]

        def shoes():
            noun, mats, brands, lo, hi = r.choice(D.SHOES)
            brand, mat = r.choice(brands), r.choice(mats)
            return f"{brand} {mat} {noun}", {"brand": brand, "material": mat}, price_round(self.between(lo, hi)), [("size", str(s)) for s in range(38, 44)]

        def kitchen():
            noun, mats, caps, lo, hi = r.choice(D.KITCHEN)
            mat, cap = r.choice(mats), r.choice(caps)
            title = f"{r.choice(D.KITCHEN_WORDS)} {mat} {noun}" + (f" {cap / 1000:g} litre" if cap >= 1000 else f" {cap} ml" if cap else "")
            specs = {"material": mat, **({"capacity": cap} if cap else {})}
            return title, specs, price_round(self.between(lo, hi)), []

        def tea():
            noun, weights, lo, hi = r.choice(D.TEA)
            w, brand = r.choice(weights), r.choice(D.TEA_BRANDS)
            return f"{brand} {r.choice(D.TEA_PLACES)} {noun} {w} g", {"brand": brand, "weight": w}, price_round(self.between(lo, hi) * w / weights[0]), []

        def simple(table):
            def make():
                noun, brands, lo, hi = r.choice(table)
                brand = r.choice(brands)
                return f"{brand} {noun}", {}, price_round(self.between(lo, hi)), []
            return make

        plan = [
            ("Clothing", clothing, 120, clothing_shops), ("Shoes", shoes, 70, shoe_shops),
            ("Kitchen", kitchen, 70, self.by_kind["home"]), ("Tea and coffee", tea, 55, self.by_kind["groceries"]),
            ("beauty", simple(D.BEAUTY), 40, self.by_kind["beauty"]), ("sports", simple(D.SPORTS), 40, self.by_kind["sports"]),
            ("accessories", simple(D.ACCESSORIES), 45, self.by_kind["accessories"]),
        ]
        for cat_name, make, count, shops in plan:
            category = self.cats.get(cat_name) or self.top[cat_name]
            for title, specs, price, variants in self.unique_titles(make, self.n(count)):
                self.add(r.choice(shops), category, title, price, specs, variants)

    # ---------- customers ----------
    def customers(self):
        hashed = make_password(PASSWORD)
        cat_names = sorted({x["cat"] for x in self.products})
        weights = {c: sum(x["pop"] for x in self.products if x["cat"] == c) ** 0.6 for c in cat_names}
        users = []
        for i in range(self.size["customers"]):
            first, last = self.rng.choice(D.FIRST), self.rng.choice(D.LAST)
            users.append(User(email=f"{first.lower()}.{last.lower()}.{i + 1}@{DOMAIN}", password=hashed, role="customer",
                              name=f"{first} {last}", phone=f"98{self.rng.randint(10000000, 49999999)}",
                              date_joined=self.when(self.start - timedelta(days=60), self.now - timedelta(days=10))))
        User.objects.bulk_create(users)
        users = list(User.objects.filter(email__endswith="@" + DOMAIN, role="customer").order_by("id"))
        self.people, addresses = [], []
        for u in users:
            province, district, municipality = self.rng.choice(D.PLACES)
            addr = {"recipient_name": u.name, "phone": u.phone, "province": province, "district": district,
                    "municipality": municipality, "ward": self.rng.randint(1, 20), "landmark": ""}
            addresses.append(Address(user=u, label="Home", is_default=True, **addr))
            favs = list(dict.fromkeys(self.rng.choices(cat_names, weights=[weights[c] for c in cat_names], k=self.rng.choice([1, 2, 2, 3]))))
            brands = sorted({x["brand"] for x in self.products if x["cat"] in favs})
            self.people.append({"user": u, "addr": addr, "favs": favs,
                                "brands": set(self.rng.sample(brands, min(len(brands), self.rng.choice([1, 2])))),
                                "budget": math.exp(self.rng.gauss(0, 0.45)), "activity": math.exp(self.rng.gauss(0, 0.6)),
                                "habit": self.rng.gauss(0, 0.5), "plus_from": None})
        Address.objects.bulk_create(addresses)
        self.plus_members()
        self.counts["customers"] = len(users)

    def plus_members(self):
        plans = {p.code: p for p in PlusPlan.objects.filter(is_active=True)}
        rows = []
        for person in self.rng.sample(self.people, len(self.people) // 5):
            start = self.when(self.start, self.now - timedelta(days=3))
            code = self.rng.choice(sorted(plans))
            days = plans[code].period_days
            end = start + timedelta(days=days)
            while end < self.now:          # renewed until now
                end += timedelta(days=days)
            person["plus_from"] = start
            rows.append(PlusMembership(user=person["user"], plan=plans[code], status="active", current_period_end=end, trial_used=True))
        PlusMembership.objects.bulk_create(rows)
        self.counts["plus_members"] = len(rows)

    # ---------- browsing, bags and orders ----------
    def pick(self, pool, person, k):
        """k different products: weight = popularity x price fit x 3 for a favourite brand.
        price fit = exp(-1.5 |log(price / (typical price of the category x the person's budget))|)"""
        if not pool:
            return []
        typical = sorted(x["price"] for x in pool)[len(pool) // 2]
        w = [x["pop"] * math.exp(-abs(math.log(x["price"] / (typical * person["budget"]))) * 1.5)
             * (3.0 if x["brand"] in person["brands"] else 1.0) for x in pool]
        chosen = []
        for _ in range(min(k, len(pool))):
            x = self.rng.choices(pool, weights=w, k=1)[0]
            if x not in chosen:
                chosen.append(x)
        return chosen

    def activity(self):
        by_cat = defaultdict(list)
        for x in self.products:
            by_cat[x["cat"]].append(x)
        self.interactions, self.plans = [], []
        seen_views = set()
        for person in self.people:
            u = person["user"]
            sessions = min(60, max(1, int(round(self.size["sessions"] * person["activity"]))))
            begin = max(u.date_joined, self.start)
            for t in sorted(self.when(begin, self.now) for _ in range(sessions)):
                r = self.rng.random()
                fav = self.rng.choice(person["favs"])
                cat = fav if r < 0.75 else self.rng.choice(D.COMPLEMENTS.get(fav, [fav])) if r < 0.92 else self.rng.choice(list(by_cat))
                viewed = self.pick(by_cat.get(cat, []), person, self.rng.randint(2, 4))
                for j, x in enumerate(viewed):
                    key = (u.pk, x["p"].pk, (t + timedelta(minutes=j)).date())
                    if key not in seen_views:
                        seen_views.add(key)
                        self.interactions.append(Interaction(user=u, product=x["p"], kind="view", ts=t + timedelta(minutes=2 * j)))
                if not viewed or self.rng.random() > 0.5:
                    continue
                # the better (hidden quality) of what was viewed is likelier to go in the bag
                best = max(viewed, key=lambda x: x["quality"] + self.rng.gauss(0, 0.6))
                t_cart = t + timedelta(minutes=self.rng.randint(3, 20))
                self.interactions.append(Interaction(user=u, product=best["p"], kind="cart", ts=t_cart))
                if self.rng.random() > 0.72:
                    continue
                items = [best]
                if self.rng.random() < 0.15:  # a second item from a related category, often another shop
                    extra = self.pick(by_cat.get(self.rng.choice(D.COMPLEMENTS.get(best["cat"], [best["cat"]])), []), person, 1)
                    items += [x for x in extra if x is not best]
                placed = t_cart + timedelta(minutes=self.rng.randint(2, 60))
                if placed < self.now:
                    self.plans.append({"person": person, "items": items, "placed": placed})
        self.log(f"  checkouts: {len(self.plans)}")

    def lifecycle(self, shop, placed):
        """Times of each step for one shop order, from the shop's hidden quality."""
        _, _, ontime, cancel, reply = D.QUALITY[shop["quality"]]
        promise = timezone.localdate(placed) + timedelta(days=settings.DELIVERY_PROMISE_DAYS)
        out = {"status": "placed", "promised_by": promise}
        if self.rng.random() < 0.03:                     # customer changed their mind
            t = placed + timedelta(minutes=self.rng.randint(5, 120))
            if t < self.now:
                out.update(status="cancelled", cancelled_at=t, cancelled_by="customer")
            return out
        act = placed + timedelta(minutes=reply * math.exp(self.rng.gauss(0, 0.7)))
        if act > self.now:
            return out
        if self.rng.random() < cancel:
            out.update(status="cancelled", cancelled_at=act, cancelled_by="vendor")
            return out
        out.update(status="packed", packed_at=act)
        shipped = act + timedelta(hours=self.between(2, 20))
        if shipped > self.now:
            return out
        out.update(status="shipped", shipped_at=shipped)
        days = self.between(0.5, settings.DELIVERY_PROMISE_DAYS - 0.2) if self.rng.random() < ontime else self.between(settings.DELIVERY_PROMISE_DAYS + 0.5, 7)
        delivered = placed + timedelta(days=days)
        delivered = max(delivered, shipped + timedelta(hours=3))
        if delivered > self.now:
            return out
        out.update(status="delivered", delivered_at=delivered)
        return out

    def save_orders(self):
        fee = Decimal(settings.DELIVERY_FEE_PER_SHOP)
        checkouts, orders, items, payments = [], [], [], []
        for plan in self.plans:
            person, placed = plan["person"], plan["placed"]
            plus = bool(person["plus_from"] and person["plus_from"] <= placed)
            by_shop = defaultdict(list)
            for x in plan["items"]:
                by_shop[x["shop"]["vendor"].pk].append(x)
            method = self.rng.choices(["cod", "khalti", "esewa"], weights=[5, 3, 2])[0]
            subtotal = sum(Decimal(x["price"]) * 1 for x in plan["items"])
            delivery = Decimal(0) if plus else fee * len(by_shop)
            c = Checkout(user=person["user"], address=person["addr"], payment_method=method, subtotal=subtotal,
                         delivery_fee=delivery, total=subtotal + delivery, is_plus=plus)
            c._placed, c._shops = placed, by_shop
            checkouts.append(c)
        Checkout.objects.bulk_create(checkouts)
        for c in checkouts:
            c.number, c.created_at = f"SB-{20000 + c.pk}", c._placed
            for vendor_id, xs in c._shops.items():
                life = self.lifecycle(xs[0]["shop"], c._placed)
                sub = sum(Decimal(x["price"]) for x in xs)
                o = Order(checkout=c, vendor_id=vendor_id, subtotal=sub, delivery_fee=Decimal(0) if c.is_plus else fee,
                          total=sub + (Decimal(0) if c.is_plus else fee), **life)
                o._placed, o._items = c._placed, xs
                orders.append(o)
            online_ok = c.payment_method != "cod"
            if online_ok:
                payments.append(Payment(checkout=c, provider=c.payment_method, ref=f"DEMO-{c.pk}", amount=c.total,
                                        status="completed", gateway_txn=f"DEMO{c.pk:07d}", verified_at=c._placed + timedelta(minutes=2)))
        Order.objects.bulk_create(orders)
        for o in orders:
            o.placed_at = o._placed
            for x in o._items:
                variants = [v for v in x["p"].variants.all()] if x["cat"] in ("Clothing", "Shoes", "Mobile phones") else []
                options = {variants[0].key: self.rng.choice([v.value for v in variants if v.key == variants[0].key])} if variants else {}
                items.append(OrderItem(order=o, product=x["p"], title=x["p"].title, options=options, unit_price=Decimal(x["price"]), qty=1))
                self.interactions.append(Interaction(user=o.checkout.user, product=x["p"], kind="order", ts=o._placed))
        Order.objects.bulk_update(orders, ["placed_at"], batch_size=500)
        OrderItem.objects.bulk_create(items, batch_size=1000)
        for c in checkouts:
            done = all(o.status == "delivered" for o in orders if o.checkout_id == c.pk)
            c.payment_status = "paid" if c.payment_method != "cod" or done else "unpaid"
        Checkout.objects.bulk_update(checkouts, ["number", "created_at", "payment_status"], batch_size=500)
        Payment.objects.bulk_create(payments, batch_size=500)
        for p in payments:
            p.created_at = p.verified_at - timedelta(minutes=2)
        Payment.objects.bulk_update(payments, ["created_at"], batch_size=500)
        self.orders = orders
        self.counts.update(checkouts=len(checkouts), orders=len(orders), order_items=len(items), payments=len(payments))

    # ---------- reviews ----------
    def reviews(self):
        product_info = {x["p"].pk: x for x in self.products}
        self.person_of = {p["user"].pk: p for p in self.people}
        rows, done = [], set()
        delivered = [o.pk for o in self.orders if o.status == "delivered"]
        for item in OrderItem.objects.filter(order_id__in=delivered).select_related("order__checkout").order_by("id"):
            o = item.order
            user_id = o.checkout.user_id
            if (user_id, item.product_id) in done or self.rng.random() > 0.72:
                continue
            x = product_info[item.product_id]
            late = o.delivered_at and timezone.localdate(o.delivered_at) > o.promised_by
            person = self.person_of[user_id]
            mean = (3.9 + 0.6 * x["quality"] + D.QUALITY[x["shop"]["quality"]][1] + person["habit"]
                    + (0.4 if x["brand"] in person["brands"] else 0) - (0.6 if late else 0))
            stars = min(5, max(1, int(round(self.rng.gauss(mean, 0.8)))))
            ts = o.delivered_at + timedelta(days=self.between(0.2, 10))
            if ts > self.now:
                continue
            done.add((user_id, item.product_id))
            text = self.rng.choice(D.REVIEWS[stars]) if self.rng.random() < 0.7 else ""
            r = Review(product_id=item.product_id, vendor_id=o.vendor_id, user_id=user_id, order_item=item, rating=stars, text=text)
            r._ts = ts
            rows.append(r)
            self.interactions.append(Interaction(user_id=user_id, product_id=item.product_id, kind="rating", value=stars, ts=ts))
        Review.objects.bulk_create(rows, batch_size=1000)
        for r in rows:
            r.created_at = r.updated_at = r._ts
        Review.objects.bulk_update(rows, ["created_at", "updated_at"], batch_size=1000)
        Interaction.objects.bulk_create(self.interactions, batch_size=2000)
        self.counts.update(reviews=len(rows), interactions=len(self.interactions))

    # ---------- after the data is in ----------
    def finish(self):
        from apps.classify import services as classify
        from apps.compare import services as compare
        from apps.recommend import services as recommend
        from apps.search import services as search
        from apps.trust import services as trust

        ratings = {r["product"]: r for r in Review.objects.filter(is_hidden=False, product__in=[x["p"] for x in self.products])
                   .values("product").annotate(avg=Avg("rating"), n=Count("id"))}
        for x in self.products:
            r = ratings.get(x["p"].pk)
            x["p"].rating_avg, x["p"].rating_count = (round(r["avg"], 2), r["n"]) if r else (0, 0)
        Product.objects.bulk_update([x["p"] for x in self.products], ["rating_avg", "rating_count"], batch_size=500)
        for x in self.products:                  # listing dates: before the first orders, a few newer
            x["p"].created_at = self.when(self.start - timedelta(days=40), self.start + timedelta(days=self.size["days"] // 2))
        Product.objects.bulk_update([x["p"] for x in self.products], ["created_at"], batch_size=500)

        # offer matching (algorithm 4), listing by listing as vendors would publish them
        decisions = defaultdict(int)
        for x in sorted(self.products, key=lambda x: x["p"].pk):
            decisions[compare.assign(x["p"])] += 1
        self.counts.update({f"match_{k}": v for k, v in decisions.items()})

        trust.refresh_all()                      # Trust Score (algorithm 2) from the orders and reviews
        classify.reset()
        self.suspicious()                        # Naive Bayes and price checks (algorithm 5)
        recommend.reset()
        search.invalidate()

    def suspicious(self):
        """A few listings with a mistake, published the normal way so the checks can catch them."""
        from apps.classify import services as classify
        shops = [s for s in self.shop_list if s["quality"] in ("average", "poor")] or self.shop_list
        cats, top = self.cats, self.top
        mistakes = [
            ("Samsung Galaxy A15 phone, 8 GB RAM, 128 GB", cats["Clothing"], 25999, {"material": "plastic"}),
            ("Redmi Note 13 smartphone 8/256", cats["Kitchen"], 32999, {"material": "glass"}),
            ("Cotton kurta for women, printed", cats["Mobile phones"], 1800, {"brand": "Local", "model": "Kurta", "ram": 1, "storage": 1}),
            ("Stainless steel pressure cooker 5 litre", top["beauty"], 4200, {}),
            ("JBL Tune 520BT wireless headphones", cats["Tea and coffee"], 7999, {"weight": 200}),
            ("Samsung Galaxy A25, 8 GB RAM, 256 GB", cats["Mobile phones"], 3599, {"brand": "Samsung", "model": "Galaxy A25", "ram": 8, "storage": 256}),
            ("Round neck cotton t-shirt for men", cats["Clothing"], 9900, {"material": "cotton"}),
            ("Paragon rubber slippers", cats["Shoes"], 4900, {"brand": "Paragon", "material": "rubber"}),
            ("Ilam orthodox black tea 100 g", cats["Tea and coffee"], 45, {"weight": 100}),
            ("Lenovo IdeaPad Slim 3 laptop, Intel Core i5, 8GB RAM, 512GB SSD", cats["Laptops"], 7999,
             {"brand": "Lenovo", "model": "IdeaPad Slim 3", "processor": "Intel Core i5", "ram": 8, "storage": 512}),
        ]
        for title, category, price, specs in mistakes[: max(4, self.n(len(mistakes)))]:
            shop = self.rng.choice(shops)
            p = Product.objects.create(vendor=shop["vendor"], category=category, title=title, price=Decimal(price), stock=5,
                                       specs=specs, description="", status="active")
            found = classify.after_save(p, None)
            self.counts["flagged" if found else "mistakes_not_caught"] += 1


class _Quiet:
    def write(self, *args, **kwargs):
        pass

    def flush(self):
        pass


def reset(log=print):
    """Remove every demo account and what belongs to it. Other data is not touched, except orders
    placed in demo shops, which cannot exist without the shop."""
    from apps.compare.models import MatchCandidate
    from apps.catalog.models import ProductGroup
    users = User.objects.filter(email__endswith="@" + DOMAIN)
    vendors = Vendor.objects.filter(user__in=users)
    # Reviews and orders first: deleting them recomputes Trust Scores (signals), and those rows
    # must exist before the shops are deleted so they go with them.
    Review.objects.filter(user__in=users).delete()
    Review.objects.filter(vendor__in=vendors).delete()
    Checkout.objects.filter(user__in=users).delete()
    Order.objects.filter(vendor__in=vendors).delete()
    MatchCandidate.objects.filter(product_a__vendor__in=vendors).delete()
    MatchCandidate.objects.filter(product_b__vendor__in=vendors).delete()
    Product.objects.filter(vendor__in=vendors).delete()
    ProductGroup.objects.filter(products__isnull=True).delete()
    n = users.count()
    users.delete()
    storage = PrivateStorage()
    if storage.exists(DOC_NAME) and not Vendor.objects.filter(registration_doc=DOC_NAME).exists():
        storage.delete(DOC_NAME)
    from apps.classify import services as classify
    from apps.recommend import services as recommend
    from apps.search import services as search
    classify.reset(); recommend.reset(); search.invalidate()
    log(f"  removed {n} demo accounts and their shops, products, orders, reviews and interactions")
    return n

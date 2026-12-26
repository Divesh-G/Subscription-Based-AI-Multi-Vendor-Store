"""Interactions are recorded where they happen; rails for home and product pages; evaluation."""
import io
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product
from apps.catalog.tests.test_catalog_api import make_shop
from apps.evaluation.models import EvalRun
from apps.orders import services as orders
from apps.recommend import services
from apps.recommend.models import Interaction
from apps.reviews.models import Review
from apps.vendors.models import Vendor

pytestmark = pytest.mark.django_db


@pytest.fixture
def shop_world(make_user):
    call_command("seed_catalog", stdout=io.StringIO())
    shop = Vendor.objects.get(user=make_shop(make_user))
    cats = {c.name: c for c in Category.objects.all()}
    items = [
        ("Samsung Galaxy A15 phone", "Mobile phones", "Samsung", "Android phone with big battery."),
        ("Samsung Galaxy M14 phone", "Mobile phones", "Samsung", "Android phone, 5G."),
        ("Redmi Note 13 phone", "Mobile phones", "Xiaomi", "Android phone with fast charging."),
        ("Phone case, clear", "Mobile phones", "", "Case for Samsung Galaxy phones."),
        ("Running shoes, men", "Shoes", "Goldstar", "Light running shoes."),
        ("Leather boots", "Shoes", "Caliber", "Waterproof boots for hills."),
        ("Ilam orthodox tea", "Tea and coffee", "", "First flush black tea leaves."),
        ("Electric kettle", "Kitchen", "Baltra", "Boils water for tea fast."),
    ]
    products = [Product.objects.create(vendor=shop, category=cats[c], title=t, slug=f"p{i}", price=1000 + i, stock=50,
                                       specs={"brand": b} if b else {}, description=d, status="active")
                for i, (t, c, b, d) in enumerate(items)]
    return {"shop": shop, "p": products}


def add(user, product, kind, value=0, days_ago=0):
    return Interaction.objects.create(user=user, product=product, kind=kind, value=value,
                                      ts=timezone.now() - timedelta(days=days_ago))


def test_view_is_recorded_once_a_day_for_customers(shop_world, auth_client):
    api = auth_client("customer")
    api.get("/api/products/p0/")
    api.get("/api/products/p0/")
    assert Interaction.objects.filter(kind="view").count() == 1
    APIClient().get("/api/products/p0/")  # visitor: nothing to record
    vendor = auth_client("vendor", user=shop_world["shop"].user)
    vendor.get("/api/products/p0/")
    assert Interaction.objects.filter(kind="view").count() == 1


def test_cart_order_and_rating_are_recorded(shop_world, make_user):
    buyer = make_user("customer", email="b@example.com")
    p = shop_world["p"][0]
    orders.add_to_cart(buyer, p, 1)
    assert Interaction.objects.filter(user=buyer, product=p, kind="cart").exists()
    review = Review.objects.create(vendor=p.vendor, user=buyer, product=p, rating=4)
    assert Interaction.objects.get(user=buyer, product=p, kind="rating").value == 4
    review.rating = 2
    review.save()
    assert Interaction.objects.get(user=buyer, product=p, kind="rating").value == 2
    review.delete()
    assert not Interaction.objects.filter(user=buyer, kind="rating").exists()


def test_visitor_gets_popular_products(shop_world, make_user):
    others = [make_user("customer", email=f"o{i}@example.com") for i in range(3)]
    for u in others:
        add(u, shop_world["p"][6], "order")
    d = APIClient().get("/api/recommendations/", {"for": "home"}).json()
    assert d["strategy"] == "popular"
    assert d["results"][0]["slug"] == "p6" and len(d["results"]) == 8


def test_cold_start_uses_content(shop_world, auth_client):
    api = auth_client("customer")
    from apps.accounts.models import User
    me = User.objects.get(email="customer@example.com")
    add(me, shop_world["p"][0], "view")
    d = api.get("/api/recommendations/", {"for": "home"}).json()
    assert d["strategy"] == "content"
    slugs = [r["slug"] for r in d["results"]]
    assert slugs[0] in {"p1", "p3", "p2"}  # other phones / Samsung things first
    assert "p0" not in slugs               # already seen: the rail shows new things


def test_hybrid_excludes_already_bought(shop_world, make_user, auth_client):
    p = shop_world["p"]
    # people who bought phone 0 also bought tea (p6): CF should find it
    for i in range(4):
        u = make_user("customer", email=f"x{i}@example.com")
        add(u, p[0], "order")
        add(u, p[6], "order")
    me = make_user("customer", email="me@example.com")
    for j in (0, 1, 2, 3, 4):
        add(me, p[j], "order" if j == 0 else "view")
    strategy, ids = services.for_user(me)
    assert strategy == "hybrid"
    assert p[0].id not in ids           # bought: never recommended
    assert ids[0] == p[6].id            # what similar buyers bought comes first


def test_product_page_similar_items(shop_world):
    d = APIClient().get("/api/recommendations/", {"for": "product", "product": "p0"}).json()
    slugs = [r["slug"] for r in d["results"]]
    assert "p0" not in slugs and d["strategy"] == "content"
    assert slugs[0] in {"p1", "p3"}  # another Samsung phone / Samsung case
    assert "p6" not in slugs  # tea shares no words with this phone, and top-ups stay in Mobile phones


def test_bad_target_and_missing_product(shop_world):
    assert APIClient().get("/api/recommendations/", {"for": "x"}).status_code == 400
    assert APIClient().get("/api/recommendations/", {"for": "product", "product": "nope"}).status_code == 404


def test_hidden_product_never_recommended(shop_world, make_user):
    p = shop_world["p"]
    Product.objects.filter(pk=p[1].pk).update(status="draft")
    services.reset()
    _, ids = services.for_product(p[0])
    assert p[1].id not in ids


def test_evaluation_runs_and_is_stored(shop_world, make_user):
    p = shop_world["p"]
    # two groups of products bought together (phones 0-3, others 4-7). Each user touches three
    # of their group first; the fourth, ordered and rated last, is the held-out part (2 of 10 rows).
    for g, group in enumerate(((0, 1, 2, 3), (4, 5, 6, 7))):
        for i in range(4):
            u = make_user("customer", email=f"g{g}u{i}@example.com")
            new, seen = group[i], [j for j in group if j != group[i]]
            for day, j in enumerate(seen):
                add(u, p[j], "order", days_ago=20 - day)
                add(u, p[j], "view", days_ago=16 - day)
            add(u, p[seen[0]], "rating", value=5, days_ago=12)
            add(u, p[seen[1]], "rating", value=4, days_ago=11)
            add(u, p[new], "order", days_ago=2)
            add(u, p[new], "rating", value=5, days_ago=1)
    call_command("run_evaluations", "--only", "recommend", stdout=io.StringIO())
    run = EvalRun.objects.get(algorithm="recommend")
    m = run.metrics
    for name in ("popularity", "cf", "content", "hybrid"):
        assert f"{name}_precision_at_5" in m and f"{name}_rmse" in m
    assert m["users_evaluated"] > 0 and m["ratings_evaluated"] > 0
    assert m["hybrid_precision_at_5"] >= m["popularity_precision_at_5"]


def test_evaluation_needs_data(db):
    from django.core.management.base import CommandError
    with pytest.raises(CommandError, match="Too few interactions"):
        call_command("run_evaluations", "--only", "recommend", "--no-save", stdout=io.StringIO())


def test_product_rail_is_topped_up_only_from_its_category(shop_world):
    _, ids = services.for_product(shop_world["p"][6])  # tea: shares words only with the kettle
    cats = {p.id: p.category_id for p in shop_world["p"]}
    tea, kettle = shop_world["p"][6], shop_world["p"][7]
    assert kettle.id in ids
    assert all(cats[i] in (tea.category_id, kettle.category_id) for i in ids)

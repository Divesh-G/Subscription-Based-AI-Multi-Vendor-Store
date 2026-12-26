"""Trust Score from real orders and reviews; storefront, V6, search filter, badges."""
import io
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product
from apps.catalog.tests.test_catalog_api import make_shop
from apps.orders.models import Checkout, Order
from apps.payments.models import Payment
from apps.reviews.models import Review
from apps.trust import services
from apps.trust.models import VendorTrust
from apps.vendors.models import Vendor

pytestmark = pytest.mark.django_db


@pytest.fixture
def world(make_user):
    call_command("seed_catalog", stdout=io.StringIO())
    buyer = make_user("customer", email="buyer@example.com")
    shops = {}
    for key, email in (("a", "a@example.com"), ("b", "b@example.com")):
        shops[key] = Vendor.objects.get(user=make_shop(make_user, email=email, name=f"Shop {key.upper()}"))
    phones = Category.objects.get(name="Mobile phones")
    for i, shop in enumerate(shops.values()):
        Product.objects.create(vendor=shop, category=phones, title=f"Phone {i}", slug=f"phone-{i}",
                               price=1000, stock=5, status="active")
    return {"buyer": buyer, **shops}


def order(world, shop, status="placed", method="cod", minutes_to_pack=None, late=False, cancelled_by="", paid_after=None):
    now = timezone.now()
    co = Checkout.objects.create(user=world["buyer"], address={}, payment_method=method, subtotal=1000,
                                 delivery_fee=0, total=1000)
    o = Order(checkout=co, vendor=shop, status=status, subtotal=1000, delivery_fee=0, total=1000,
              promised_by=timezone.localdate() + timedelta(days=3))
    o.save()
    placed = now - timedelta(days=5)
    fields = {"placed_at": placed}
    if paid_after is not None:
        Payment.objects.create(checkout=co, provider="esewa", ref=f"r{co.pk}", amount=1000, status="completed",
                               verified_at=placed + timedelta(minutes=paid_after))
    if minutes_to_pack is not None:
        fields["packed_at"] = placed + timedelta(minutes=(paid_after or 0) + minutes_to_pack)
    if status == "delivered":
        fields["delivered_at"] = now
        fields["promised_by"] = timezone.localdate() - timedelta(days=1) if late else timezone.localdate()
    if status == "cancelled":
        fields["cancelled_at"] = placed + timedelta(minutes=5)
        fields["cancelled_by"] = cancelled_by
    Order.objects.filter(pk=o.pk).update(**fields)
    o.refresh_from_db()
    o.save()  # fire the signal with the final values
    return o


def review(world, shop, rating, hidden=False):
    return Review.objects.create(vendor=shop, user=world["buyer"], product=None, rating=rating, is_hidden=hidden)


def test_stats_follow_the_rules(world):
    a = world["a"]
    order(world, a, "delivered", minutes_to_pack=10)
    order(world, a, "delivered", minutes_to_pack=30, late=True)
    order(world, a, "cancelled", cancelled_by="vendor")
    order(world, a, "cancelled", cancelled_by="customer")
    order(world, a, "cancelled", cancelled_by="system")       # never paid: not counted
    order(world, a, "packed", method="esewa", paid_after=120, minutes_to_pack=20)  # timed from payment
    s = services.vendor_stats(a)
    assert s["orders"] == 5 and s["vendor_cancelled"] == 1
    assert s["delivered"] == 2 and s["ontime"] == 1
    assert sorted(round(m) for m in s["reply_minutes"]) == [5, 10, 20, 30]


def test_hidden_reviews_do_not_count(world):
    review(world, world["a"], 5)
    review(world, world["a"], 1, hidden=True)
    assert services.vendor_stats(world["a"])["ratings_n"] == 1


def test_score_is_kept_up_to_date_by_signals(world):
    a = world["a"]
    services.refresh(a)
    start = Vendor.objects.get(pk=a.pk)
    assert start.trust_score is not None and start.trust_is_new
    for _ in range(5):
        order(world, a, "delivered", minutes_to_pack=5)
    a.refresh_from_db()
    assert a.trust_is_new is False
    before = a.trust_score
    for _ in range(5):
        order(world, a, "cancelled", cancelled_by="vendor")
    a.refresh_from_db()
    assert a.trust_score < before
    assert VendorTrust.objects.filter(vendor=a).count() == 1  # one row per day


def test_new_shop_uses_the_marketplace_mean(world):
    for _ in range(3):
        review(world, world["b"], 5)
    services.refresh(world["a"])
    row = world["a"].trust_history.first()
    assert row.is_new and row.components["rating"]["from_market"]
    assert row.components["rating"]["shown"] == 5.0  # marketplace mean is 5.0 here


def test_approval_gives_a_first_score(make_user, client):
    call_command("seed_catalog", stdout=io.StringIO())
    shop = Vendor.objects.get(user=make_shop(make_user, email="p@example.com", status="pending"))
    admin = make_user("admin", email="admin@example.com")
    from apps.vendors.services import approve
    approve(shop, admin)
    shop.refresh_from_db()
    assert shop.trust_score is not None and shop.trust_is_new


def test_reserved_slug(make_user):
    call_command("seed_catalog", stdout=io.StringIO())
    shop = Vendor.objects.get(user=make_shop(make_user, email="x@example.com", name="Apply"))
    assert shop.slug != "apply"


def test_storefront(world):
    order(world, world["a"], "delivered", minutes_to_pack=5)
    review(world, world["a"], 4)
    d = APIClient().get(f"/api/vendors/{world['a'].slug}/").json()
    assert d["shop_name"] == "Shop A" and d["product_count"] == 1
    assert d["rating"] == {"average": 4.0, "count": 1}
    assert set(d["trust"]["components"]) == {"rating", "ontime", "noncancel", "response"}
    assert APIClient().get("/api/vendors/apply/").status_code in (401, 403)  # still the apply page


def test_storefront_hides_unapproved_shops(world):
    Vendor.objects.filter(pk=world["b"].pk).update(status="suspended")
    assert APIClient().get(f"/api/vendors/{world['b'].slug}/").status_code == 404


def test_vendor_trust_page(world, auth_client):
    a = world["a"]
    for _ in range(6):
        order(world, a, "delivered", minutes_to_pack=45, late=True)
    api = auth_client("vendor", user=a.user)
    d = api.get("/api/vendor/trust-score/").json()
    assert d["is_new"] is False and 0 <= d["score"] <= 100
    assert d["trend"] and d["trend"][-1]["score"] == d["score"]
    assert d["tips"][0]["part"] == "ontime"  # all late: the biggest loss
    assert d["settings"]["bands"] == [80, 60]
    summary = api.get("/api/vendor/summary/").json()
    assert summary["trust"]["score"] == d["score"]


def test_vendor_trust_page_is_for_vendors_only(world, auth_client):
    assert auth_client("customer", user=world["buyer"]).get("/api/vendor/trust-score/").status_code == 403


def test_badges_on_products_and_search_filter(world):
    a, b = world["a"], world["b"]
    Vendor.objects.filter(pk=a.pk).update(trust_score=91, trust_is_new=False)
    Vendor.objects.filter(pk=b.pk).update(trust_score=55, trust_is_new=False)
    card = APIClient().get("/api/search/", {"q": "phone"}).json()
    badges = {r["vendor"]["slug"]: r["vendor"]["trust"] for r in card["results"]}
    assert badges[a.slug] == {"score": 91, "band": "good", "is_new": False}
    assert badges[b.slug]["band"] == "bad"
    assert [r["vendor"]["slug"] for r in APIClient().get("/api/search/", {"q": "phone", "min_trust": 80}).json()["results"]] == [a.slug]
    order_by_trust = APIClient().get("/api/search/", {"q": "phone", "sort": "trust"}).json()["results"]
    assert [r["vendor"]["slug"] for r in order_by_trust] == [a.slug, b.slug]
    assert APIClient().get("/api/search/", {"min_trust": "x"}).status_code == 400
    detail = APIClient().get("/api/products/phone-0/").json()
    assert detail["vendor_trust"]["components"]["rating"]["weight"] == 0.4


def test_refresh_command(world):
    out = io.StringIO()
    call_command("refresh_trust", stdout=out)
    assert "2 shop(s)" in out.getvalue()
    assert VendorTrust.objects.count() == 2

"""Step 6 done-check: only buyers of delivered items can review."""
from decimal import Decimal

import pytest

from apps.catalog.models import Product
from apps.orders import services as order_services
from apps.orders.models import Checkout, Order
from apps.orders.tests.test_orders_api import ADDRESS, phones, shop_with  # noqa: F401 (phones is a fixture)
from apps.reviews import services
from apps.reviews.models import Review

pytestmark = pytest.mark.django_db


@pytest.fixture
def shop(make_user, auth_client, phones):  # noqa: F811
    ua, vendor, (phone, other) = shop_with(make_user, "a@example.com", "Shop A", phones,
                                           [("Phone A1", "1000", 9), ("Phone A2", "500", 9)])
    buyer = make_user("customer", email="sita@example.com")
    buyer.name = "Sita Kumari Sharma"
    buyer.save()
    return {"vendor_user": ua, "vendor": vendor, "phone": phone, "other": other, "buyer": buyer,
            "c": auth_client("customer", user=buyer), "v": auth_client("vendor", user=ua)}


def buy(shop, product, deliver=True, client=None):
    """Place a COD order for `product` and (optionally) move it to Delivered as the shop."""
    c = client or shop["c"]
    c.post("/api/cart/", {"product": product.pk, "qty": 1}, format="json")
    number = c.post("/api/checkout/", {"address": ADDRESS, "payment_method": "cod"}, format="json").data["number"]
    order = Order.objects.get(checkout__number=number)
    if deliver:
        for s in ("packed", "shipped", "delivered"):
            order_services.change_status(order, s, "vendor")
    return Checkout.objects.get(number=number)


def url(product):
    return f"/api/products/{product.slug}/reviews/"


def post(shop, product, rating=5, text="Arrived in two days.", client=None):
    return (client or shop["c"]).post(url(product), {"rating": rating, "text": text}, format="json")


# ---------- who may review ----------

def test_buyer_of_a_delivered_item_can_review(shop):
    buy(shop, shop["phone"])
    res = post(shop, shop["phone"])
    assert res.status_code == 201 and res.data["author"] == "Sita S., Kathmandu" and res.data["is_mine"]
    r = Review.objects.get()
    assert r.vendor == shop["vendor"] and r.order_item.order.status == "delivered"


def test_no_purchase_no_review(shop):
    res = post(shop, shop["phone"])
    assert res.status_code == 403 and Review.objects.count() == 0


@pytest.mark.parametrize("stage", ["placed", "packed", "shipped"])
def test_not_delivered_yet_no_review(shop, stage):
    checkout = buy(shop, shop["phone"], deliver=False)
    order = checkout.orders.get()
    for s in ["packed", "shipped"][: ["placed", "packed", "shipped"].index(stage)]:
        order_services.change_status(order, s, "vendor")
    assert post(shop, shop["phone"]).status_code == 403


def test_cancelled_order_gives_no_review(shop):
    checkout = buy(shop, shop["phone"], deliver=False)
    order_services.change_status(checkout.orders.get(), "cancelled", "customer")
    assert post(shop, shop["phone"]).status_code == 403


def test_buying_one_product_does_not_allow_reviewing_another(shop):
    buy(shop, shop["phone"])
    assert post(shop, shop["other"]).status_code == 403


def test_another_customers_purchase_does_not_count(shop, auth_client, make_user):
    buy(shop, shop["phone"])
    stranger = auth_client("customer", user=make_user("customer", email="x@example.com"))
    assert post(shop, shop["phone"], client=stranger).status_code == 403


def test_vendors_and_guests_cannot_review(shop, client):
    buy(shop, shop["phone"])
    assert post(shop, shop["phone"], client=shop["v"]).status_code == 403
    assert post(shop, shop["phone"], client=client).status_code == 401


def test_one_review_per_customer_and_product(shop):
    buy(shop, shop["phone"])
    buy(shop, shop["phone"])  # bought twice
    assert post(shop, shop["phone"]).status_code == 201
    assert post(shop, shop["phone"], rating=1).status_code == 400
    assert Review.objects.count() == 1


@pytest.mark.parametrize("rating", [0, 6, "five", None])
def test_rating_must_be_1_to_5(shop, rating):
    buy(shop, shop["phone"])
    assert shop["c"].post(url(shop["phone"]), {"rating": rating}, format="json").status_code == 400


def test_text_is_optional_and_limited(shop):
    buy(shop, shop["phone"])
    assert post(shop, shop["phone"], text="x" * 1001).status_code == 400
    assert post(shop, shop["phone"], text="").status_code == 201


# ---------- rating aggregates ----------

def rated(shop, ratings, auth_client, make_user):
    """Several buyers rate the phone."""
    for i, r in enumerate(ratings):
        u = make_user("customer", email=f"b{i}@example.com")
        c = auth_client("customer", user=u)
        buy(shop, shop["phone"], client=c)
        assert post(shop, shop["phone"], rating=r, client=c).status_code == 201


def test_average_and_count_follow_create_edit_delete(shop, auth_client, make_user):
    rated(shop, [5, 4, 3], auth_client, make_user)
    p = Product.objects.get(pk=shop["phone"].pk)
    assert p.rating_avg == Decimal("4.00") and p.rating_count == 3

    r = Review.objects.get(rating=3)
    services.update_review(r, rating=5)
    p.refresh_from_db()
    assert p.rating_avg == Decimal("4.67")

    services.delete_review(Review.objects.get(rating=4))
    p.refresh_from_db()
    assert (p.rating_avg, p.rating_count) == (Decimal("5.00"), 2)


def test_hidden_reviews_are_not_shown_or_counted(shop, auth_client, make_user, client):
    rated(shop, [5, 1], auth_client, make_user)
    admin = auth_client("admin")
    low = Review.objects.get(rating=1)
    assert admin.patch(f"/api/admin/reviews/{low.pk}/", {"is_hidden": True}, format="json").status_code == 200
    data = client.get(url(shop["phone"])).data
    assert data["summary"] == {"average": "5.00", "count": 1, "stars": {5: 1, 4: 0, 3: 0, 2: 0, 1: 0}}
    assert [r["rating"] for r in data["results"]] == [5]
    assert shop["c"].patch(f"/api/admin/reviews/{low.pk}/", {"is_hidden": False}, format="json").status_code == 403


def test_product_card_carries_the_rating(shop, auth_client, make_user, client):
    rated(shop, [4, 5], auth_client, make_user)
    card = next(p for p in client.get("/api/products/").data["results"] if p["id"] == shop["phone"].pk)
    assert (card["rating_avg"], card["rating_count"]) == ("4.50", 2)


def test_review_survives_product_deletion_for_the_shop(shop):
    buy(shop, shop["phone"])
    post(shop, shop["phone"])
    shop["phone"].delete()
    r = Review.objects.get()
    assert r.product is None and r.vendor == shop["vendor"]


# ---------- list, me, edit, delete ----------

def test_list_shows_my_state(shop, client):
    assert shop["c"].get(url(shop["phone"])).data["me"]["state"] == "cannot"
    buy(shop, shop["phone"])
    assert shop["c"].get(url(shop["phone"])).data["me"] == {"state": "can", "review": None}
    post(shop, shop["phone"], rating=4)
    me = shop["c"].get(url(shop["phone"])).data["me"]
    assert me["state"] == "reviewed" and me["review"]["rating"] == 4
    assert client.get(url(shop["phone"])).data["me"]["state"] == "cannot"


def test_list_never_exposes_email_or_phone(shop, client):
    buy(shop, shop["phone"])
    post(shop, shop["phone"])
    body = str(client.get(url(shop["phone"])).data)
    assert "sita@example.com" not in body and ADDRESS["phone"] not in body


def test_only_the_author_can_edit_or_delete(shop, auth_client, make_user):
    buy(shop, shop["phone"])
    rid = post(shop, shop["phone"]).data["id"]
    other = auth_client("customer", user=make_user("customer", email="o@example.com"))
    assert other.patch(f"/api/reviews/{rid}/", {"rating": 1}, format="json").status_code == 404
    assert other.delete(f"/api/reviews/{rid}/").status_code == 404
    res = shop["c"].patch(f"/api/reviews/{rid}/", {"rating": 2, "text": "Battery weaker than expected."}, format="json")
    assert res.status_code == 200 and res.data["rating"] == 2
    assert shop["c"].delete(f"/api/reviews/{rid}/").status_code == 204
    assert Product.objects.get(pk=shop["phone"].pk).rating_count == 0


def test_reviews_of_hidden_products_are_404(shop, client):
    Product.objects.filter(pk=shop["phone"].pk).update(status="draft")
    assert client.get(url(shop["phone"])).status_code == 404


# ---------- order pages show what can be reviewed ----------

def test_order_pages_mark_items_to_review(shop):
    checkout = buy(shop, shop["phone"])
    detail = shop["c"].get(f"/api/orders/{checkout.number}/").data
    assert detail["orders"][0]["items"][0]["review"] == "can" and detail["to_review"] == 1
    post(shop, shop["phone"])
    detail = shop["c"].get(f"/api/orders/{checkout.number}/").data
    assert detail["orders"][0]["items"][0]["review"] == "reviewed" and detail["to_review"] == 0
    pending = buy(shop, shop["other"], deliver=False)
    row = next(r for r in shop["c"].get("/api/orders/").data["results"] if r["number"] == pending.number)
    assert row["to_review"] == 0
    assert shop["c"].get(f"/api/orders/{pending.number}/").data["orders"][0]["items"][0]["review"] is None


def test_reviewer_label_without_last_name_or_order(shop):
    buy(shop, shop["phone"])
    post(shop, shop["phone"])
    r = Review.objects.get()
    r.user.name = "Bikash"
    r.order_item = None
    assert services.reviewer_label(r) == "Bikash"

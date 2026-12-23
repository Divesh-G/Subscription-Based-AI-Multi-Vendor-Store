"""Step 4: bag, checkout split per shop, order tracking, cancel, vendor status changes."""
import io
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command

from apps.accounts.models import Address
from apps.catalog.models import Category, Product, Variant
from apps.orders.models import Checkout, Order
from apps.vendors.models import Vendor

pytestmark = pytest.mark.django_db

ADDRESS = {"full_name": "Sita Sharma", "phone": "9812345678", "province": "Bagmati", "district": "Kathmandu",
           "municipality": "Kathmandu Metropolitan City", "ward": 14, "landmark": "Near the bus park"}


@pytest.fixture
def phones(db):
    call_command("seed_catalog", stdout=io.StringIO())
    return Category.objects.get(name="Mobile phones")


def shop_with(make_user, email, name, category, products):
    """An approved shop with published products: [(title, price, stock), ...]."""
    user = make_user("vendor", email=email)
    vendor = Vendor.objects.create(
        user=user, shop_name=name, main_category=category.parent, about="x", pan_no="123456789",
        contact_mobile="9812345678", registration_doc=SimpleUploadedFile("d.pdf", b"%PDF"), status="active",
    )
    made = [Product.objects.create(vendor=vendor, category=category, title=t, price=Decimal(p), stock=s, status="active")
            for t, p, s in products]
    return user, vendor, made


@pytest.fixture
def world(make_user, auth_client, phones, settings):
    settings.DELIVERY_FEE_PER_SHOP = 100
    ua, va, (a1, a2) = shop_with(make_user, "a@example.com", "Shop A", phones, [("Phone A1", "1000", 5), ("Phone A2", "500", 5)])
    ub, vb, (b1,) = shop_with(make_user, "b@example.com", "Shop B", phones, [("Phone B1", "2000", 3)])
    Variant.objects.create(product=b1, key="colour", value="Black")
    Variant.objects.create(product=b1, key="colour", value="Silver", sort=1)
    return {
        "customer": auth_client("customer"),
        "shop_a": auth_client("vendor", user=ua), "shop_b": auth_client("vendor", user=ub),
        "a1": a1, "a2": a2, "b1": b1,
    }


def add(c, product, qty=1, options=None):
    return c.post("/api/cart/", {"product": product.pk, "qty": qty, "options": options or {}}, format="json")


def fill_bag(w):
    add(w["customer"], w["a1"], 2)
    add(w["customer"], w["a2"], 1)
    add(w["customer"], w["b1"], 1, {"colour": "Black"})


def checkout(c, **overrides):
    body = {"address": ADDRESS, "payment_method": "cod"}
    body.update(overrides)
    return c.post("/api/checkout/", body, format="json")


# ---- bag ---------------------------------------------------------------------------

def test_bag_groups_by_shop_with_delivery_per_shop(world):
    fill_bag(world)
    bag = world["customer"].get("/api/cart/").data
    assert [s["vendor"]["shop_name"] for s in bag["shops"]] == ["Shop A", "Shop B"]
    assert bag["shops"][0]["subtotal"] == "2500.00"
    assert bag["subtotal"] == "4500.00" and bag["delivery_fee"] == "200.00"
    assert bag["total"] == "4700.00" and bag["count"] == 4


def test_adding_same_item_merges(world):
    add(world["customer"], world["a1"])
    res = add(world["customer"], world["a1"], 2)
    assert res.status_code == 201
    assert res.data["shops"][0]["items"][0]["qty"] == 3


def test_cannot_add_more_than_stock(world):
    res = add(world["customer"], world["b1"], 4, {"colour": "Black"})
    assert res.status_code == 400 and "qty" in res.data


def test_variant_choice_required_and_checked(world):
    assert "options" in add(world["customer"], world["b1"]).data
    assert add(world["customer"], world["b1"], 1, {"colour": "Gold"}).status_code == 400
    assert add(world["customer"], world["b1"], 1, {"colour": "Silver"}).status_code == 201


def test_draft_product_cannot_be_added(world):
    Product.objects.filter(pk=world["a1"].pk).update(status="draft")
    assert add(world["customer"], world["a1"]).status_code == 400


def test_update_and_remove_items(world):
    fill_bag(world)
    item_id = world["customer"].get("/api/cart/").data["shops"][0]["items"][0]["id"]
    res = world["customer"].patch(f"/api/cart/items/{item_id}/", {"qty": 4}, format="json")
    assert res.data["shops"][0]["items"][0]["qty"] == 4
    assert world["customer"].patch(f"/api/cart/items/{item_id}/", {"qty": 6}, format="json").status_code == 400
    res = world["customer"].delete(f"/api/cart/items/{item_id}/")
    assert res.data["count"] == 2


@pytest.mark.parametrize("role", ["vendor", "admin"])
def test_only_customers_have_a_bag(auth_client, role):
    assert auth_client(role).get("/api/cart/").status_code == 403


def test_cannot_touch_someone_elses_bag(world, make_user, auth_client):
    fill_bag(world)
    item_id = world["customer"].get("/api/cart/").data["shops"][0]["items"][0]["id"]
    other = auth_client("customer", user=make_user("customer", email="other@example.com"))
    assert other.delete(f"/api/cart/items/{item_id}/").status_code == 404


# ---- checkout ----------------------------------------------------------------------

def test_checkout_splits_into_one_order_per_shop(world):
    fill_bag(world)
    res = checkout(world["customer"])
    assert res.status_code == 201, res.data
    assert res.data["number"].startswith("SB-")
    assert Decimal(res.data["total"]) == Decimal("4700") and res.data["status"] == "placed"
    shops = {o["vendor"]["shop_name"]: o for o in res.data["orders"]}
    assert Decimal(shops["Shop A"]["total"]) == Decimal("2600") and len(shops["Shop A"]["items"]) == 2
    assert shops["Shop B"]["items"][0]["options"] == {"colour": "Black"}
    assert Order.objects.count() == 2 and Checkout.objects.count() == 1


def test_checkout_takes_stock_and_empties_bag(world):
    fill_bag(world)
    checkout(world["customer"])
    world["a1"].refresh_from_db()
    assert world["a1"].stock == 3
    assert world["customer"].get("/api/cart/").data["count"] == 0


def test_prices_are_copied(world):
    fill_bag(world)
    number = checkout(world["customer"]).data["number"]
    Product.objects.filter(pk=world["a1"].pk).update(price=9999, title="Renamed")
    order = world["customer"].get(f"/api/orders/{number}/").data["orders"][0]
    assert order["items"][0]["title"] == "Phone A1" and Decimal(order["items"][0]["unit_price"]) == Decimal("1000")


def test_not_enough_stock_saves_nothing(world):
    fill_bag(world)
    Product.objects.filter(pk=world["b1"].pk).update(stock=0)
    res = checkout(world["customer"])
    assert res.status_code == 400
    assert Checkout.objects.count() == 0
    world["a1"].refresh_from_db()
    assert world["a1"].stock == 5  # nothing taken
    assert world["customer"].get("/api/cart/").data["count"] == 4


def test_empty_bag(world):
    assert checkout(world["customer"]).status_code == 400


def test_only_cash_on_delivery_for_now(world):
    fill_bag(world)
    res = checkout(world["customer"], payment_method="khalti")
    assert res.status_code == 400 and "payment_method" in res.data


@pytest.mark.parametrize("field,value", [("district", "Pokhara"), ("province", "Narnia"), ("phone", "12345"), ("ward", 0)])
def test_address_is_checked(world, field, value):
    fill_bag(world)
    res = checkout(world["customer"], address={**ADDRESS, field: value})
    assert res.status_code == 400 and field in res.data["address"]


def test_save_address(world):
    fill_bag(world)
    checkout(world["customer"], save_address=True)
    assert Address.objects.get().municipality == "Kathmandu Metropolitan City"


# ---- customer orders -----------------------------------------------------------------

def test_my_orders_and_privacy(world, make_user, auth_client):
    fill_bag(world)
    number = checkout(world["customer"]).data["number"]
    rows = world["customer"].get("/api/orders/").data["results"]
    assert rows[0]["number"] == number and rows[0]["shops"] == ["Shop A", "Shop B"]
    other = auth_client("customer", user=make_user("customer", email="x@example.com"))
    assert other.get(f"/api/orders/{number}/").status_code == 404
    assert other.get("/api/orders/").data["results"] == []


def test_customer_cancels_placed_orders_and_stock_returns(world):
    fill_bag(world)
    number = checkout(world["customer"]).data["number"]
    res = world["customer"].post(f"/api/orders/{number}/cancel/")
    assert res.status_code == 200 and res.data["status"] == "cancelled"
    assert {o["cancelled_by"] for o in res.data["orders"]} == {"customer"}
    world["a1"].refresh_from_db()
    assert world["a1"].stock == 5


def test_customer_cannot_cancel_after_packing(world):
    fill_bag(world)
    data = checkout(world["customer"]).data
    order_a = next(o for o in data["orders"] if o["vendor"]["shop_name"] == "Shop A")
    world["shop_a"].patch(f"/api/vendor/orders/{order_a['id']}/status/", {"status": "packed"}, format="json")
    res = world["customer"].post(f"/api/orders/{data['number']}/cancel/", {"order": order_a["id"]}, format="json")
    assert res.status_code == 400
    # cancelling the whole checkout only cancels what is still Placed
    res = world["customer"].post(f"/api/orders/{data['number']}/cancel/")
    statuses = {o["vendor"]["shop_name"]: o["status"] for o in res.data["orders"]}
    assert statuses == {"Shop A": "packed", "Shop B": "cancelled"}
    assert res.data["status"] == "packed"


def test_order_tabs(world):
    fill_bag(world)
    number = checkout(world["customer"]).data["number"]
    assert [r["number"] for r in world["customer"].get("/api/orders/?status=active").data["results"]] == [number]
    assert world["customer"].get("/api/orders/?status=cancelled").data["results"] == []
    world["customer"].post(f"/api/orders/{number}/cancel/")
    assert [r["number"] for r in world["customer"].get("/api/orders/?status=cancelled").data["results"]] == [number]


# ---- vendor orders (V5) -------------------------------------------------------------

def test_vendor_sees_only_own_orders_with_counts(world):
    fill_bag(world)
    checkout(world["customer"])
    res = world["shop_b"].get("/api/vendor/orders/")
    assert len(res.data["results"]) == 1
    assert res.data["results"][0]["items"][0]["title"] == "Phone B1"
    assert res.data["results"][0]["customer"]["district"] == "Kathmandu"
    assert res.data["results"][0]["next_actions"] == ["packed", "cancelled"]
    assert res.data["counts"]["placed"] == 1


def test_full_status_flow_marks_cod_paid(world):
    add(world["customer"], world["a1"])
    data = checkout(world["customer"]).data
    oid = data["orders"][0]["id"]
    for new in ["packed", "shipped", "delivered"]:
        res = world["shop_a"].patch(f"/api/vendor/orders/{oid}/status/", {"status": new}, format="json")
        assert res.status_code == 200 and res.data["status"] == new
    order = world["customer"].get(f"/api/orders/{data['number']}/").data
    assert order["payment_status"] == "paid"
    assert order["orders"][0]["delivered_at"] is not None


def test_cod_paid_only_when_every_shop_delivered(world):
    fill_bag(world)
    data = checkout(world["customer"]).data
    ids = {o["vendor"]["shop_name"]: o["id"] for o in data["orders"]}
    for new in ["packed", "shipped", "delivered"]:
        world["shop_a"].patch(f"/api/vendor/orders/{ids['Shop A']}/status/", {"status": new}, format="json")
    assert world["customer"].get(f"/api/orders/{data['number']}/").data["payment_status"] == "unpaid"


def test_vendor_cannot_skip_steps_or_touch_other_shops(world):
    fill_bag(world)
    data = checkout(world["customer"]).data
    ids = {o["vendor"]["shop_name"]: o["id"] for o in data["orders"]}
    res = world["shop_a"].patch(f"/api/vendor/orders/{ids['Shop A']}/status/", {"status": "delivered"}, format="json")
    assert res.status_code == 400 and "status" in res.data
    assert world["shop_a"].patch(f"/api/vendor/orders/{ids['Shop B']}/status/", {"status": "packed"}, format="json").status_code == 404


def test_vendor_cancel_is_recorded(world):
    add(world["customer"], world["a1"], 2)
    oid = checkout(world["customer"]).data["orders"][0]["id"]
    res = world["shop_a"].patch(f"/api/vendor/orders/{oid}/status/", {"status": "cancelled"}, format="json")
    assert res.data["cancelled_by"] == "vendor"
    world["a1"].refresh_from_db()
    assert world["a1"].stock == 5


def test_plus_orders_listed_first(world):
    add(world["customer"], world["a1"])
    first = checkout(world["customer"]).data["number"]
    add(world["customer"], world["a2"])
    second = checkout(world["customer"]).data["number"]
    Checkout.objects.filter(number=second).update(is_plus=True)
    rows = world["shop_a"].get("/api/vendor/orders/?status=placed").data["results"]
    assert [r["number"] for r in rows] == [second, first]
    assert rows[0]["is_plus"] is True


def test_vendor_summary_stats(world):
    add(world["customer"], world["a1"], 2)
    checkout(world["customer"])
    res = world["shop_a"].get("/api/vendor/summary/").data
    assert res["stats"]["orders_to_pack"] == 1
    assert res["stats"]["sales_this_month"] == Decimal("2000")
    assert res["low_stock"][0]["title"] == "Phone A1" and res["low_stock"][0]["stock"] == 3


def test_locations(client):
    data = client.get("/api/locations/").data
    assert len(data) == 7 and sum(len(p["districts"]) for p in data) == 77

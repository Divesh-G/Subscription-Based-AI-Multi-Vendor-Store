"""Bad input gets a clear 400 or 404, never a 500 (found by the second bug check).

Also: a product held for a check keeps at least one photo, and saved addresses use the
checkout's phone rule.
"""
import pytest
from rest_framework import serializers

from apps.catalog.models import ProductImage
from apps.catalog.tests.test_catalog_api import png
from apps.common.params import number, record_id
from apps.orders.tests.test_orders_api import phones  # noqa: F401 (fixture)
from apps.payments.tests.test_payments_api import place, shop  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db
NOT_FINITE = ["nan", "inf", "-inf", "1e999", "abc"]


# ---------- the helpers ----------

def test_number_accepts_finite_values_only():
    assert number({"p": "1500.5"}, "p") == 1500.5
    assert number({"p": ""}, "p") is None and number({}, "p") is None
    for bad in NOT_FINITE:
        with pytest.raises(serializers.ValidationError):
            number({"p": bad}, "p")


def test_record_id_is_a_whole_number_from_one():
    assert record_id("12") == 12 and record_id(7) == 7
    for bad in ("abc", "1.5", "-1", "0", "", None, "1e3", " "):
        assert record_id(bad) is None


# ---------- the endpoints that crashed ----------

def test_price_filters_refuse_nan_and_infinity(shop):
    c = shop["customer"]
    for bad in NOT_FINITE:
        for url in (f"/api/search/?q=phone&min_price={bad}", f"/api/products/?max_price={bad}",
                    f"/api/products/{shop['phone'].slug}/compare/?budget={bad}"):
            res = c.get(url)
            assert res.status_code == 400, (url, res.status_code)
    assert c.get("/api/search/?q=phone&min_price=500&max_price=5000").status_code == 200


def test_ids_that_are_not_numbers(shop):
    c, v = shop["customer"], shop["vendor"]
    checkout = place(shop, "cod")
    res = c.post(f"/api/orders/{checkout.number}/cancel/", {"order": "abc"}, format="json")
    assert res.status_code == 400 and "order" in res.data
    assert v.get("/api/vendor/products/match/?category=abc&title=Phone").status_code == 404
    res = v.post("/api/vendor/classify/", {"title": "Phone", "category": "abc"}, format="json")
    assert res.status_code == 400 and "category" in res.data
    assert v.post("/api/vendor/classify/", {"title": "Samsung phone", "product": "abc"}, format="json").status_code == 200


# ---------- a held product keeps a photo ----------

def test_held_product_keeps_its_last_photo_and_needs_one_to_go_live(shop, auth_client):
    product = shop["phone"]
    image = ProductImage.objects.create(product=product, image=png())
    product.status = "flagged"
    product.save(update_fields=["status"])
    res = shop["vendor"].delete(f"/api/vendor/products/{product.pk}/images/{image.pk}/")
    assert res.status_code == 400 and ProductImage.objects.filter(pk=image.pk).exists()

    image.delete()  # e.g. a product held before this rule existed
    res = auth_client("admin").post(f"/api/admin/flags/{product.pk}/approve/")
    assert res.status_code == 400 and "no photo" in str(res.data["status"])
    product.refresh_from_db()
    assert product.status == "flagged"


# ---------- saved addresses use the checkout phone rule ----------

def test_saved_address_phone_must_be_a_nepali_mobile(auth_client):
    c = auth_client("customer")
    body = {"label": "Home", "recipient_name": "Sita Sharma", "province": "Bagmati", "district": "Kathmandu",
            "municipality": "Kathmandu Metropolitan City", "ward": 14}
    res = c.post("/api/me/addresses/", {**body, "phone": "12345"}, format="json")
    assert res.status_code == 400 and "phone" in res.data
    assert c.post("/api/me/addresses/", {**body, "phone": "9812345678"}, format="json").status_code == 201
    assert c.post("/api/me/addresses/", {**body, "phone": ""}, format="json").status_code == 201  # phone is optional

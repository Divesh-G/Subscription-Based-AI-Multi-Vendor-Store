"""Step 7 done-check: trial, subscription, expiry job, free delivery, member coupons, priority sort,
plan prices read from the database."""
import base64
import io
import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.membership import services
from apps.membership.models import PlusMembership, PlusPlan, PlusPurchase
from apps.orders.models import Checkout, Coupon, Order
from apps.orders.tests.test_orders_api import ADDRESS, phones, shop_with  # noqa: F401 (phones is a fixture)
from apps.payments import gateways as gw
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db
SECRET = "8gBm/:&EnhH.1/q"


@pytest.fixture
def plans(db):
    call_command("seed_plus", stdout=io.StringIO())
    return {p.code: p for p in PlusPlan.objects.all()}


@pytest.fixture
def world(make_user, auth_client, phones, plans, settings):  # noqa: F811
    settings.DELIVERY_FEE_PER_SHOP = 100
    settings.ESEWA_SECRET_KEY, settings.FRONTEND_URL = SECRET, "http://shop.test"
    ua, va, (a1,) = shop_with(make_user, "a@example.com", "Shop A", phones, [("Phone A1", "6250", 9)])
    ub, vb, (b1,) = shop_with(make_user, "b@example.com", "Shop B", phones, [("Phone B1", "1780", 9)])
    user = make_user("customer", email="sita@example.com")
    return {"user": user, "c": auth_client("customer", user=user), "a1": a1, "b1": b1,
            "vendor_a": auth_client("vendor", user=ua), "plans": plans}


def fill(w):
    w["c"].post("/api/cart/", {"product": w["a1"].pk, "qty": 1}, format="json")
    w["c"].post("/api/cart/", {"product": w["b1"].pk, "qty": 1}, format="json")


def checkout(w, method="cod"):
    res = w["c"].post("/api/checkout/", {"address": ADDRESS, "payment_method": method}, format="json")
    assert res.status_code == 201, res.data
    return Checkout.objects.get(number=res.data["number"])


def make_member(w):
    services.start_trial(w["user"], w["plans"]["monthly"])


# ---------- plans are data ----------

def test_plans_come_from_the_database(client, plans, auth_client):
    data = client.get("/api/plus/plans/").data
    assert [(p["code"], p["price"]) for p in data] == [("yearly", "2500.00"), ("monthly", "250.00")]
    admin = auth_client("admin")
    res = admin.patch(f"/api/admin/plus-plans/{plans['monthly'].pk}/", {"price": "299"}, format="json")
    assert res.status_code == 200
    assert next(p for p in client.get("/api/plus/plans/").data if p["code"] == "monthly")["price"] == "299.00"
    admin.patch(f"/api/admin/plus-plans/{plans['yearly'].pk}/", {"is_active": False}, format="json")
    assert [p["code"] for p in client.get("/api/plus/plans/").data] == ["monthly"]


def test_only_admins_edit_plans(world):
    assert world["c"].patch(f"/api/admin/plus-plans/{world['plans']['monthly'].pk}/", {"price": "1"}, format="json").status_code == 403


def test_seed_plus_never_overwrites_prices(plans):
    PlusPlan.objects.filter(code="monthly").update(price=Decimal("199"))
    call_command("seed_plus", stdout=io.StringIO())
    assert PlusPlan.objects.get(code="monthly").price == Decimal("199")


# ---------- trial ----------

def test_trial_once_per_account(world):
    c, plan = world["c"], world["plans"]["monthly"]
    assert c.get("/api/plus/me/").data["can_start_trial"] is True
    res = c.post("/api/plus/start-trial/", {"plan": plan.pk}, format="json")
    assert res.status_code == 201 and res.data["status"] == "trial" and res.data["days_left"] == 7
    assert c.post("/api/plus/start-trial/", {"plan": plan.pk}, format="json").status_code == 400
    PlusMembership.objects.update(current_period_end=timezone.now() - timedelta(minutes=1))
    call_command("expire_memberships", stdout=io.StringIO())
    assert c.get("/api/plus/me/").data["status"] == "free"
    assert c.post("/api/plus/start-trial/", {"plan": plan.pk}, format="json").status_code == 400  # used already


def test_trial_needs_an_active_plan(world):
    plan = world["plans"]["monthly"]
    PlusPlan.objects.filter(pk=plan.pk).update(is_active=False)
    assert world["c"].post("/api/plus/start-trial/", {"plan": plan.pk}, format="json").status_code == 400


# ---------- subscribe (paid through apps/payments) ----------

def esewa_success(fields):
    p = {"transaction_code": "000PLUS", "status": "COMPLETE", "total_amount": fields["total_amount"],
         "transaction_uuid": fields["transaction_uuid"], "product_code": "EPAYTEST",
         "signed_field_names": "transaction_code,status,total_amount,transaction_uuid,product_code,signed_field_names"}
    p["signature"] = gw.esewa_signature(p, p["signed_field_names"], SECRET)
    return base64.b64encode(json.dumps(p).encode()).decode()


def test_subscribe_pays_then_extends_from_the_trial_end(world, client):
    make_member(world)
    trial_end = PlusMembership.objects.get().current_period_end
    res = world["c"].post("/api/plus/subscribe/", {"plan": world["plans"]["yearly"].pk, "provider": "esewa"}, format="json")
    assert res.status_code == 200 and res.data["type"] == "form" and res.data["fields"]["total_amount"] == "2500"
    assert res.data["number"].startswith("PL-")
    assert PlusMembership.objects.get().status == "trial"  # nothing changes before payment

    back = client.get("/api/payments/esewa/callback/", {"data": esewa_success(res.data["fields"])})
    assert back["Location"] == "http://shop.test/plus?payment=paid"
    m = PlusMembership.objects.get()
    assert m.status == "active" and m.plan.code == "yearly"
    assert abs(m.current_period_end - (trial_end + timedelta(days=365))) < timedelta(seconds=5)
    assert PlusPurchase.objects.get().status == "paid"
    client.get("/api/payments/esewa/callback/", {"data": esewa_success(res.data["fields"])})  # replay
    assert PlusMembership.objects.get().current_period_end == m.current_period_end


def test_subscribe_uses_the_price_at_the_time(world):
    PlusPlan.objects.filter(code="monthly").update(price=Decimal("199"))
    res = world["c"].post("/api/plus/subscribe/", {"plan": world["plans"]["monthly"].pk, "provider": "esewa"}, format="json")
    assert res.data["fields"]["total_amount"] == "199" and PlusPurchase.objects.get().amount == Decimal("199")


def test_failed_plus_payment_changes_nothing(world, client, monkeypatch):
    monkeypatch.setattr(gw, "http_json", lambda *a, **k: (200, {"status": "NOT_FOUND"}))
    res = world["c"].post("/api/plus/subscribe/", {"plan": world["plans"]["monthly"].pk, "provider": "esewa"}, format="json")
    ref = res.data["fields"]["transaction_uuid"]
    back = client.get(f"/api/payments/esewa/failed/{ref}/")
    assert back["Location"] == "http://shop.test/plus?payment=failed"
    assert not PlusMembership.objects.exists() and PlusPurchase.objects.get().status == "unpaid"


def test_plus_cannot_be_cash_on_delivery(world):
    res = world["c"].post("/api/plus/subscribe/", {"plan": world["plans"]["monthly"].pk, "provider": "cod"}, format="json")
    assert res.status_code == 400 and Payment.objects.count() == 0


def test_payment_belongs_to_exactly_one_thing(world):
    from django.db import IntegrityError, transaction

    with pytest.raises(IntegrityError), transaction.atomic():
        Payment.objects.create(provider="esewa", amount=1)


# ---------- cancel and expiry ----------

def test_cancel_keeps_benefits_until_the_end_then_expires(world):
    make_member(world)
    res = world["c"].post("/api/plus/cancel/")
    assert res.status_code == 200 and res.data["status"] == "cancelled" and res.data["is_member"]
    assert services.is_plus(world["user"])
    assert world["c"].post("/api/plus/cancel/").status_code == 400
    PlusMembership.objects.update(current_period_end=timezone.now() - timedelta(seconds=1))
    assert not services.is_plus(world["user"])  # benefits stop at the end even before the job runs
    out = io.StringIO()
    call_command("expire_memberships", stdout=out)
    assert "1 membership" in out.getvalue() and PlusMembership.objects.get().status == "expired"


def test_cancel_when_not_member(world):
    assert world["c"].post("/api/plus/cancel/").status_code == 400


# ---------- free delivery and priority ----------

def test_members_get_free_delivery(world):
    fill(world)
    bag = world["c"].get("/api/cart/").data
    assert (bag["delivery_fee"], bag["is_plus"], bag["total"]) == ("200.00", False, "8230.00")
    make_member(world)
    bag = world["c"].get("/api/cart/").data
    assert (bag["delivery_fee"], bag["delivery_saved"], bag["total"]) == ("0.00", "200.00", "8030.00")
    c = checkout(world)
    assert c.is_plus and c.delivery_fee == 0 and all(o.delivery_fee == 0 for o in c.orders.all())


def test_plus_orders_are_listed_first_for_the_vendor(world, auth_client, make_user):
    other = make_user("customer", email="ram@example.com")
    oc = auth_client("customer", user=other)
    oc.post("/api/cart/", {"product": world["a1"].pk, "qty": 1}, format="json")
    oc.post("/api/checkout/", {"address": ADDRESS, "payment_method": "cod"}, format="json")  # older, not Plus
    make_member(world)
    world["c"].post("/api/cart/", {"product": world["a1"].pk, "qty": 1}, format="json")
    plus = checkout(world)
    rows = world["vendor_a"].get("/api/vendor/orders/").data["results"]
    assert rows[0]["number"] == plus.number and rows[0]["is_plus"]


# ---------- coupons ----------

def test_plus10_needs_plus_and_splits_across_shops(world):
    fill(world)
    res = world["c"].post("/api/cart/coupon/", {"code": "plus10"}, format="json")
    assert res.status_code == 400 and "Plus members" in res.data["code"][0]
    make_member(world)
    bag = world["c"].post("/api/cart/coupon/", {"code": "plus10"}, format="json").data
    assert bag["coupon"]["code"] == "PLUS10" and bag["discount"] == "500.00"  # 10% of 8030 = 803, capped at 500
    assert [s["discount"] for s in bag["shops"]] == ["389.17", "110.83"]
    assert bag["total"] == "7530.00"
    c = checkout(world)
    assert (c.discount, c.total, c.coupon_code) == (Decimal("500.00"), Decimal("7530.00"), "PLUS10")
    a, b = c.orders.order_by("id")
    assert (a.discount, a.total) == (Decimal("389.17"), Decimal("5860.83"))
    assert world["c"].get("/api/cart/").data["coupon"] is None  # bag emptied, coupon removed


def test_welcome_is_for_the_first_order_only(world):
    fill(world)
    assert world["c"].post("/api/cart/coupon/", {"code": "WELCOME"}, format="json").data["discount"] == "200.00"
    checkout(world)
    fill(world)
    res = world["c"].post("/api/cart/coupon/", {"code": "WELCOME"}, format="json")
    assert res.status_code == 400 and "first order" in res.data["code"][0]


def test_cancelled_order_gives_the_coupon_back(world):
    fill(world)
    world["c"].post("/api/cart/coupon/", {"code": "WELCOME"}, format="json")
    c = checkout(world)
    world["c"].post(f"/api/orders/{c.number}/cancel/", {}, format="json")
    fill(world)
    assert world["c"].post("/api/cart/coupon/", {"code": "WELCOME"}, format="json").status_code == 200


def test_coupon_checks(world):
    fill(world)
    c = world["c"]
    assert "do not know" in c.post("/api/cart/coupon/", {"code": "NOPE"}, format="json").data["code"][0]
    Coupon.objects.create(code="OLD", kind="flat", value=50, valid_to=timezone.localdate() - timedelta(days=1))
    assert "expired" in c.post("/api/cart/coupon/", {"code": "OLD"}, format="json").data["code"][0]
    Coupon.objects.create(code="BIG", kind="flat", value=50, min_subtotal=100000)
    assert "Spend at least" in c.post("/api/cart/coupon/", {"code": "BIG"}, format="json").data["code"][0]
    Coupon.objects.create(code="OFF", kind="flat", value=50, is_active=False)
    assert "not active" in c.post("/api/cart/coupon/", {"code": "OFF"}, format="json").data["code"][0]


def test_coupon_that_stops_applying_blocks_checkout_until_removed(world):
    fill(world)
    make_member(world)
    world["c"].post("/api/cart/coupon/", {"code": "PLUS10"}, format="json")
    PlusMembership.objects.update(current_period_end=timezone.now() - timedelta(seconds=1))  # Plus ended
    bag = world["c"].get("/api/cart/").data
    assert bag["coupon"]["error"] and bag["discount"] == "0.00"
    res = world["c"].post("/api/checkout/", {"address": ADDRESS, "payment_method": "cod"}, format="json")
    assert res.status_code == 400 and "coupon" in res.data
    world["c"].delete("/api/cart/coupon/")
    assert checkout(world).discount == 0


def test_online_payment_needs_a_minimum(world, settings):
    settings.MIN_ONLINE_PAYMENT = 10
    Coupon.objects.create(code="ALL", kind="percent", value=100)
    make_member(world)
    world["c"].post("/api/cart/", {"product": world["b1"].pk, "qty": 1}, format="json")
    world["c"].post("/api/cart/coupon/", {"code": "ALL"}, format="json")
    res = world["c"].post("/api/checkout/", {"address": ADDRESS, "payment_method": "esewa"}, format="json")
    assert res.status_code == 400 and "payment_method" in res.data


def test_admin_coupon_crud_and_validation(auth_client, world):
    admin = auth_client("admin")
    res = admin.post("/api/admin/coupons/", {"code": "dashain20", "kind": "percent", "value": "20", "audience": "all"}, format="json")
    assert res.status_code == 201 and res.data["code"] == "DASHAIN20" and res.data["used"] == 0
    assert admin.post("/api/admin/coupons/", {"code": "BAD", "kind": "percent", "value": "120"}, format="json").status_code == 400
    assert admin.post("/api/admin/coupons/", {"code": "BAD!", "kind": "flat", "value": "5"}, format="json").status_code == 400
    assert admin.post("/api/admin/coupons/", {"code": "D2", "kind": "flat", "value": "5", "valid_from": "2027-01-10",
                                              "valid_to": "2027-01-01"}, format="json").status_code == 400
    cid = res.data["id"]
    assert admin.patch(f"/api/admin/coupons/{cid}/", {"is_active": False}, format="json").data["is_active"] is False
    assert world["c"].get("/api/admin/coupons/").status_code == 403
    codes = [c["code"] for c in admin.get("/api/admin/coupons/").data]
    assert {"PLUS10", "WELCOME", "DASHAIN20"} <= set(codes)


def test_me_for_free_member_and_guest(world, client):
    me = world["c"].get("/api/plus/me/").data
    assert me == {"is_member": False, "status": "free", "plan": None, "period_end": None, "days_left": 0, "can_start_trial": True}
    assert client.get("/api/plus/me/").status_code == 401

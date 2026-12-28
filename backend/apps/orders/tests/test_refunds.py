"""Refunds: a shop order paid online and then cancelled is owed back (orders/refunds.py).

Covers both bugs found in the check: cancelling after paying online, and a payment verified
after the order was already cancelled by the unpaid-order job.
"""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.orders import refunds
from apps.orders.models import Checkout, Order
from apps.orders.tests.test_orders_api import checkout as place_body, phones, world  # noqa: F401 (fixtures)
from apps.payments import services as payments
from apps.payments.tests.test_payments_api import fake, initiate, paid, place, shop  # noqa: F401 (fixtures)

pytestmark = pytest.mark.django_db
CALLBACK = "/api/payments/khalti/callback/?pidx=PIDX1&status=Completed"


def pay(shop):
    checkout = place(shop, "khalti")
    initiate(shop, checkout)
    shop["customer"].get(CALLBACK)
    assert paid(checkout)
    return checkout


# ---------- the formula ----------

def test_owed_is_the_cancelled_totals_only_when_paid_online():
    assert refunds.owed("khalti", "paid", [Decimal("1100"), Decimal("250.50")]) == Decimal("1350.50")
    assert refunds.owed("esewa", "paid", []) == 0
    assert refunds.owed("khalti", "unpaid", [Decimal("1100")]) == 0  # nothing was taken
    assert refunds.owed("cod", "paid", [Decimal("1100")]) == 0        # cash is never collected for a cancelled order


# ---------- bug 1: cancel after paying online ----------

def test_cancel_after_paying_online_owes_the_total_back(shop, fake, auth_client):
    checkout = pay(shop)
    assert shop["customer"].post(f"/api/orders/{checkout.number}/cancel/", {}, format="json").status_code == 200
    checkout.refresh_from_db()
    assert checkout.payment_status == "paid" and checkout.refund_due == checkout.total
    page = shop["customer"].get(f"/api/orders/{checkout.number}/").data
    assert Decimal(page["refund_due"]) == checkout.total

    admin = auth_client("admin")
    rows = admin.get("/api/admin/refunds/").data
    assert [r["number"] for r in rows] == [checkout.number] and rows[0]["gateway_txn"] == "KTX1"
    assert any(d["type"] == "refund" for d in admin.get("/api/admin/summary/").data["decisions"])
    done = admin.post(f"/api/admin/refunds/{checkout.number}/done/")
    assert done.status_code == 200 and Decimal(done.data["refund_due"]) == 0
    assert admin.get("/api/admin/refunds/").data == []
    assert [r["number"] for r in admin.get("/api/admin/refunds/?status=done").data] == [checkout.number]
    assert admin.post(f"/api/admin/refunds/{checkout.number}/done/").status_code == 400  # nothing left to send
    assert shop["customer"].get("/api/admin/refunds/").status_code == 403


def test_one_shop_cancelling_owes_only_its_order(world, fake):  # noqa: F811
    c = world["customer"]
    c.post("/api/cart/", {"product": world["a1"].pk, "qty": 1}, format="json")
    c.post("/api/cart/", {"product": world["b1"].pk, "qty": 1, "options": {"colour": "Black"}}, format="json")
    res = place_body(c, payment_method="khalti")
    assert res.status_code == 201, res.data
    checkout = Checkout.objects.get(number=res.data["number"])
    c.post("/api/payments/khalti/initiate/", {"number": checkout.number}, format="json")
    c.get(CALLBACK)
    order_b = Order.objects.get(checkout=checkout, vendor=world["b1"].vendor)
    assert world["shop_b"].patch(f"/api/vendor/orders/{order_b.pk}/status/", {"status": "cancelled"}, format="json").status_code == 200
    checkout.refresh_from_db()
    assert checkout.refund_due == order_b.total and order_b.total < checkout.total  # shop A's order is still paid for


def test_cash_on_delivery_cancel_owes_nothing(shop):
    checkout = place(shop, "cod")
    shop["customer"].post(f"/api/orders/{checkout.number}/cancel/", {}, format="json")
    checkout.refresh_from_db()
    assert checkout.refund_due == 0 and not refunds.due().exists()


# ---------- bug 2: payment verified after the order was cancelled ----------

def test_payment_after_the_unpaid_order_was_cancelled_is_owed_back(shop, fake):
    checkout = place(shop, "khalti")
    initiate(shop, checkout)
    fake.khalti = {"status": "Pending", "total_amount": 0, "transaction_id": None}
    Checkout.objects.filter(pk=checkout.pk).update(created_at=timezone.now() - timedelta(hours=3))
    assert payments.expire_unpaid() == [checkout]
    fake.khalti = {"status": "Completed", "total_amount": None, "transaction_id": "KTX9"}
    shop["customer"].get(CALLBACK)
    checkout.refresh_from_db()
    assert checkout.payment_status == "paid" and checkout.refund_due == checkout.total
    assert list(checkout.orders.values_list("status", flat=True)) == ["cancelled"]

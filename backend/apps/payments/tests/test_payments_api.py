"""Step 5 done-check: a verified sandbox payment flips payment_status to paid; a failed one leaves it unpaid.

The gateways are faked (`fake` fixture), so these tests never touch the network.
"""
import base64
import io
import json
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.orders.models import Checkout, Order
from apps.orders.tests.test_orders_api import ADDRESS, phones, shop_with  # noqa: F401 (phones is a fixture)
from apps.payments import gateways as gw
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db
SECRET = "8gBm/:&EnhH.1/q"


@pytest.fixture
def fake(monkeypatch, settings):
    """Replace the HTTP call. Tests set `fake.khalti` / `fake.esewa` to what the gateway should answer."""
    settings.KHALTI_SECRET_KEY = "test-key"
    settings.ESEWA_SECRET_KEY = SECRET
    settings.BACKEND_URL, settings.FRONTEND_URL = "http://api.test", "http://shop.test"

    class Fake:
        khalti = {"status": "Completed", "total_amount": None, "transaction_id": "KTX1"}
        esewa = {"status": "COMPLETE", "ref_id": "ESW1"}
        down = False
        calls = []

    def http_json(method, url, body=None, headers=None):
        Fake.calls.append((method, url, body))
        if Fake.down:
            raise gw.GatewayError("down")
        if url.endswith("epayment/initiate/"):
            return 200, {"pidx": "PIDX1", "payment_url": "https://test-pay.khalti.com/?pidx=PIDX1"}
        if url.endswith("epayment/lookup/"):
            answer = dict(Fake.khalti)
            if answer["total_amount"] is None:
                answer["total_amount"] = gw.to_paisa(Payment.objects.get(pidx=body["pidx"]).amount)
            return (200 if answer["status"] in ("Completed", "Pending", "Initiated") else 400), {"pidx": body["pidx"], **answer}
        if "transaction/status" in url:
            return 200, dict(Fake.esewa)
        raise AssertionError(url)

    monkeypatch.setattr(gw, "http_json", http_json)
    Fake.calls = []
    return Fake


@pytest.fixture
def shop(make_user, auth_client, phones):  # noqa: F811
    ua, vendor, (phone,) = shop_with(make_user, "a@example.com", "Shop A", phones, [("Phone A1", "1000", 5)])
    return {"vendor": auth_client("vendor", user=ua), "phone": phone, "customer": auth_client("customer")}


def place(shop, method, qty=2):
    c = shop["customer"]
    c.post("/api/cart/", {"product": shop["phone"].pk, "qty": qty}, format="json")
    res = c.post("/api/checkout/", {"address": ADDRESS, "payment_method": method}, format="json")
    assert res.status_code == 201, res.data
    return Checkout.objects.get(number=res.data["number"])


def initiate(shop, checkout, provider=None):
    return shop["customer"].post(f"/api/payments/{provider or checkout.payment_method}/initiate/",
                                 {"number": checkout.number}, format="json")


def esewa_data(payment, secret=SECRET, **over):
    p = {"transaction_code": "000AWEO", "status": "COMPLETE", "total_amount": f"{payment.amount:,.1f}",
         "transaction_uuid": payment.ref, "product_code": "EPAYTEST",
         "signed_field_names": "transaction_code,status,total_amount,transaction_uuid,product_code,signed_field_names"}
    p.update(over)
    p["signature"] = gw.esewa_signature(p, p["signed_field_names"], secret)
    return base64.b64encode(json.dumps(p).encode()).decode()


def paid(checkout):
    checkout.refresh_from_db()
    return checkout.payment_status == "paid"


# ---------- methods and initiate ----------

def test_methods_hide_khalti_until_a_key_is_set(client, settings):
    settings.KHALTI_SECRET_KEY = ""
    methods = {m["code"]: m["available"] for m in client.get("/api/payments/methods/").data["methods"]}
    assert methods == {"khalti": False, "esewa": True, "cod": True}


def test_checkout_refuses_khalti_without_a_key(shop, settings):
    settings.KHALTI_SECRET_KEY = ""
    c = shop["customer"]
    c.post("/api/cart/", {"product": shop["phone"].pk, "qty": 1}, format="json")
    res = c.post("/api/checkout/", {"address": ADDRESS, "payment_method": "khalti"}, format="json")
    assert res.status_code == 400 and "payment_method" in res.data


def test_khalti_initiate_sends_paisa_and_returns_the_payment_url(shop, fake):
    checkout = place(shop, "khalti")  # 2 x 1000 + 100 delivery
    res = initiate(shop, checkout)
    assert res.status_code == 200 and res.data == {"type": "redirect", "url": "https://test-pay.khalti.com/?pidx=PIDX1"}
    body = fake.calls[0][2]
    assert body["amount"] == 210000 and body["purchase_order_id"] == Payment.objects.get().ref == f"{checkout.number}-{Payment.objects.get().pk}"
    assert body["return_url"] == "http://api.test/api/payments/khalti/callback/"
    assert not paid(checkout)


def test_esewa_initiate_returns_a_signed_form(shop, fake):
    checkout = place(shop, "esewa")
    res = initiate(shop, checkout)
    f = res.data["fields"]
    assert res.data["type"] == "form" and f["total_amount"] == "2100" and f["product_code"] == "EPAYTEST"
    assert f["failure_url"].endswith(f"/payments/esewa/failed/{f['transaction_uuid']}/")
    assert f["signature"] == gw.esewa_signature(f, f["signed_field_names"], SECRET)


def test_initiate_rejects_cod_and_wrong_provider(shop, fake):
    cod = place(shop, "cod", qty=1)
    assert initiate(shop, cod, "esewa").status_code == 400
    esewa = place(shop, "esewa", qty=1)
    assert initiate(shop, esewa, "khalti").status_code == 400


def test_initiate_is_only_for_the_owner(shop, fake, auth_client, make_user):
    checkout = place(shop, "esewa")
    other = auth_client("customer", user=make_user("customer", email="other@example.com"))
    assert other.post("/api/payments/esewa/initiate/", {"number": checkout.number}, format="json").status_code == 404
    assert shop["vendor"].post("/api/payments/esewa/initiate/", {"number": checkout.number}, format="json").status_code == 403


def test_gateway_down_on_initiate_gives_400_and_a_failed_attempt(shop, fake):
    checkout = place(shop, "khalti")
    fake.down = True
    res = initiate(shop, checkout)
    assert res.status_code == 400 and Payment.objects.get().status == "failed" and not paid(checkout)


# ---------- Khalti callback ----------

def test_khalti_completed_payment_marks_paid(shop, fake):
    checkout = place(shop, "khalti")
    initiate(shop, checkout)
    res = shop["customer"].get("/api/payments/khalti/callback/?pidx=PIDX1&status=Completed")
    assert res.status_code == 302 and res["Location"] == f"http://shop.test/orders/{checkout.number}?payment=paid"
    assert paid(checkout)
    p = Payment.objects.get()
    assert p.status == "completed" and p.gateway_txn == "KTX1" and p.verified_at


def test_khalti_url_saying_completed_is_not_trusted(shop, fake):
    checkout = place(shop, "khalti")
    initiate(shop, checkout)
    fake.khalti = {"status": "User canceled", "total_amount": 0, "transaction_id": None}
    res = shop["customer"].get("/api/payments/khalti/callback/?pidx=PIDX1&status=Completed")
    assert res["Location"].endswith("?payment=failed") and not paid(checkout)


def test_khalti_wrong_amount_leaves_unpaid(shop, fake):
    checkout = place(shop, "khalti")
    initiate(shop, checkout)
    fake.khalti = {"status": "Completed", "total_amount": 1000, "transaction_id": "KTX1"}
    shop["customer"].get("/api/payments/khalti/callback/?pidx=PIDX1")
    assert not paid(checkout) and Payment.objects.get().status == "failed"


def test_khalti_pending_or_unreachable_stays_open(shop, fake):
    checkout = place(shop, "khalti")
    initiate(shop, checkout)
    fake.khalti = {"status": "Pending", "total_amount": 0, "transaction_id": None}
    assert shop["customer"].get("/api/payments/khalti/callback/?pidx=PIDX1")["Location"].endswith("?payment=pending")
    fake.down = True
    assert shop["customer"].get("/api/payments/khalti/callback/?pidx=PIDX1")["Location"].endswith("?payment=pending")
    assert Payment.objects.get().status == "initiated" and not paid(checkout)


def test_khalti_unknown_pidx_goes_to_account(client, fake):
    assert client.get("/api/payments/khalti/callback/?pidx=nope")["Location"] == "http://shop.test/account?payment=failed"


def test_second_callback_changes_nothing(shop, fake):
    checkout = place(shop, "khalti")
    initiate(shop, checkout)
    shop["customer"].get("/api/payments/khalti/callback/?pidx=PIDX1")
    fake.khalti = {"status": "Refunded", "total_amount": 0, "transaction_id": None}
    shop["customer"].get("/api/payments/khalti/callback/?pidx=PIDX1")
    assert paid(checkout) and Payment.objects.get().status == "completed"


# ---------- eSewa callbacks ----------

def test_esewa_signed_success_marks_paid(shop, fake, client):
    checkout = place(shop, "esewa")
    initiate(shop, checkout)
    p = Payment.objects.get()
    res = client.get("/api/payments/esewa/callback/", {"data": esewa_data(p)})
    assert res["Location"] == f"http://shop.test/orders/{checkout.number}?payment=paid"
    assert paid(checkout) and Payment.objects.get().gateway_txn == "000AWEO"


def test_esewa_forged_signature_leaves_unpaid(shop, fake, client):
    checkout = place(shop, "esewa")
    initiate(shop, checkout)
    p = Payment.objects.get()
    data = esewa_data(p, secret="someone-else")  # signed with a key that is not ours
    res = client.get("/api/payments/esewa/callback/", {"data": data})
    assert res["Location"].endswith("/account?payment=failed") and not paid(checkout)


def test_esewa_signed_but_wrong_amount_leaves_unpaid(shop, fake, client):
    checkout = place(shop, "esewa")
    initiate(shop, checkout)
    p = Payment.objects.get()
    client.get("/api/payments/esewa/callback/", {"data": esewa_data(p, total_amount="10.0")})
    assert not paid(checkout) and Payment.objects.get().status == "failed"


def test_esewa_failure_url_marks_attempt_failed_and_customer_can_retry(shop, fake, client):
    checkout = place(shop, "esewa")
    initiate(shop, checkout)
    p = Payment.objects.get()
    fake.esewa = {"status": "NOT_FOUND"}
    res = client.get(f"/api/payments/esewa/failed/{p.ref}/")
    assert res["Location"].endswith("?payment=failed") and not paid(checkout)
    detail = shop["customer"].get(f"/api/orders/{checkout.number}/").data
    assert detail["can_pay"] is True and detail["payment_status"] == "unpaid"
    assert initiate(shop, checkout).status_code == 200 and Payment.objects.count() == 2


# ---------- vendor guard and expiry ----------

def test_vendor_cannot_pack_until_paid(shop, fake):
    checkout = place(shop, "khalti")
    order = checkout.orders.get()
    row = shop["vendor"].get("/api/vendor/orders/").data["results"][0]
    assert "packed" not in row["next_actions"] and "cancelled" in row["next_actions"]
    assert shop["vendor"].patch(f"/api/vendor/orders/{order.pk}/status/", {"status": "packed"}, format="json").status_code == 400
    initiate(shop, checkout)
    shop["customer"].get("/api/payments/khalti/callback/?pidx=PIDX1")
    assert shop["vendor"].patch(f"/api/vendor/orders/{order.pk}/status/", {"status": "packed"}, format="json").status_code == 200


def age(checkout, minutes):
    Checkout.objects.filter(pk=checkout.pk).update(created_at=timezone.now() - timedelta(minutes=minutes))


def test_expiry_cancels_old_unpaid_orders_and_restores_stock(shop, fake, settings):
    settings.PAYMENT_TIMEOUT_MINUTES = 60
    old, new = place(shop, "esewa", qty=2), place(shop, "esewa", qty=1)
    initiate(shop, old)
    fake.esewa = {"status": "NOT_FOUND"}
    age(old, 61)
    call_command("expire_unpaid", stdout=io.StringIO())
    o = Order.objects.get(checkout=old)
    assert o.status == "cancelled" and o.cancelled_by == "system"
    assert Order.objects.get(checkout=new).status == "placed"
    shop["phone"].refresh_from_db()
    assert shop["phone"].stock == 4  # 5 - 2 - 1 + 2


def test_expiry_keeps_an_order_the_gateway_says_is_paid(shop, fake):
    checkout = place(shop, "esewa")
    initiate(shop, checkout)  # redirect never came back
    age(checkout, 120)
    fake.esewa = {"status": "COMPLETE", "ref_id": "ESW9"}
    from apps.payments.services import expire_unpaid
    assert expire_unpaid() == []
    assert paid(checkout) and checkout.orders.get().status == "placed"


def test_expiry_waits_when_gateway_is_down(shop, fake):
    checkout = place(shop, "khalti")
    initiate(shop, checkout)
    age(checkout, 120)
    fake.down = True
    from apps.payments.services import expire_unpaid
    assert expire_unpaid() == [] and checkout.orders.get().status == "placed"


def test_cod_is_unchanged(shop, fake):
    checkout = place(shop, "cod")
    assert not checkout.awaiting_online_payment
    assert Decimal(shop["customer"].get(f"/api/orders/{checkout.number}/").data["total"]) == Decimal("2100")

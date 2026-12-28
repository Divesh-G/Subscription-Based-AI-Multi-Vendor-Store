"""Optional vendor plans (VENDOR_PLANS_ENABLED).

Off (the default): every plan endpoint is 404 and selling works exactly as before.
On: a shop picks a plan when applying, pays after approval, and only then can publish and be seen.
"""
import io
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.catalog.models import Product
from apps.catalog.tests.test_catalog_api import create, make_shop, publish
from apps.catalog.views import public_products
from apps.orders.services import buyable
from apps.payments.tests.test_payments_api import fake  # noqa: F401 (fixture)
from apps.vendors import plans
from apps.vendors.models import Vendor, VendorPlan, VendorPlanPurchase, VendorSubscription
from apps.vendors.tests.test_vendors import apply

pytestmark = pytest.mark.django_db
PLAN_URLS = ["/api/vendor-plans/", "/api/vendor/plan/", "/api/admin/vendor-plans/"]


@pytest.fixture
def catalog(db):
    call_command("seed_catalog", stdout=io.StringIO())
    call_command("seed_vendor_plans", stdout=io.StringIO())
    from apps.catalog.models import Category
    return Category.objects.get(name="Mobile phones")


@pytest.fixture
def on(settings):
    settings.VENDOR_PLANS_ENABLED = True


@pytest.fixture
def shop(make_user, auth_client, catalog):
    user = make_shop(make_user)
    return auth_client("vendor", user=user), user.vendor


def monthly():
    return VendorPlan.objects.get(code="monthly")


# ---------- off: nothing changes ----------

def test_off_by_default_every_plan_endpoint_is_404(settings, auth_client, catalog):
    assert settings.VENDOR_PLANS_ENABLED is False
    admin = auth_client("admin")
    for url in PLAN_URLS:
        assert admin.get(url).status_code == 404


def test_off_selling_works_without_a_plan(shop, catalog):
    client, vendor = shop
    pid = create(client, catalog).data["id"]
    assert publish(client, pid).status_code == 200
    assert public_products().filter(pk=pid).exists() and buyable(Product.objects.get(pk=pid))
    assert client.get("/api/vendor/summary/").data["plan"] is None
    assert client.get("/api/vendors/apply/").data["plans_enabled"] is False


# ---------- on: apply, pay, sell ----------

def test_on_apply_needs_a_plan_and_remembers_it(on, make_user, auth_client, catalog):
    c = auth_client("vendor", user=make_user("vendor"))
    options = c.get("/api/vendors/apply/").data
    assert options["plans_enabled"] and {p["code"] for p in options["plans"]} == {"monthly", "yearly"}
    assert apply(c).status_code == 400  # no plan chosen
    res = apply(c, plan=monthly().pk)
    assert res.status_code == 201
    sub = VendorSubscription.objects.get()
    assert sub.plan.code == "monthly" and sub.status == "pending" and sub.current_period_end is None


def test_on_unpaid_shop_cannot_publish_and_is_hidden(on, shop, catalog):
    client, vendor = shop
    pid = create(client, catalog).data["id"]
    res = publish(client, pid)
    assert res.status_code == 400 and "Pay for your plan" in str(res.data["status"])
    Product.objects.filter(pk=pid).update(status="active")  # was live before the setting was switched on
    assert not public_products().filter(pk=pid).exists() and not buyable(Product.objects.get(pk=pid))
    assert client.get("/api/vendor/plan/").data["status"] == "none"


def test_on_paid_shop_publishes_up_to_the_listing_limit(on, shop, catalog):
    client, vendor = shop
    plan = monthly()
    plan.listing_limit = 1
    plan.save()
    plans.grant(vendor, plan, 30)
    first, second = create(client, catalog).data["id"], create(client, catalog, title="Sample Phone Y").data["id"]
    assert publish(client, first).status_code == 200
    res = publish(client, second)
    assert res.status_code == 400 and "allows 1 live products" in str(res.data["status"])
    assert public_products().filter(pk=first).exists()
    assert client.patch(f"/api/vendor/products/{first}/", {"stock": 3}, format="json").status_code == 200  # editing a live one is fine


def test_on_khalti_payment_activates_the_plan_once(on, shop, fake):  # noqa: F811
    client, vendor = shop
    plan = monthly()
    res = client.post("/api/vendor/plan/pay/", {"plan": plan.pk, "provider": "khalti"}, format="json")
    assert res.status_code == 200 and res.data["number"].startswith("VP-")
    assert VendorPlanPurchase.objects.get().amount == plan.price
    back = client.get("/api/payments/khalti/callback/?pidx=PIDX1&status=Completed")
    assert back["Location"] == "http://shop.test/vendor/plan?payment=paid"
    mine = client.get("/api/vendor/plan/").data
    assert mine["status"] == "active" and mine["days_left"] == plan.period_days and mine["can_sell"]
    client.get("/api/payments/khalti/callback/?pidx=PIDX1&status=Completed")  # a second callback adds nothing
    assert client.get("/api/vendor/plan/").data["days_left"] == plan.period_days
    assert client.get("/api/vendor/summary/").data["plan"]["plan"]["name"] == "Monthly"


def test_on_paying_early_adds_on_top_and_expiry_hides(on, shop):
    _, vendor = shop
    now = timezone.now()
    first = VendorPlanPurchase.objects.create(vendor=vendor, plan=monthly(), amount=Decimal("1"), period_days=30)
    plans.activate_purchase(first.pk, now=now)
    second = VendorPlanPurchase.objects.create(vendor=vendor, plan=monthly(), amount=Decimal("1"), period_days=30)
    plans.activate_purchase(second.pk, now=now + timedelta(days=10))
    sub = VendorSubscription.objects.get(vendor=vendor)
    assert sub.current_period_end == now + timedelta(days=60)  # max(now, end) + 30, twice
    assert plans.expire_due(now=now + timedelta(days=61)) == 1
    assert VendorSubscription.objects.get(vendor=vendor).status == "expired" and not plans.can_sell(vendor)


def test_on_only_approved_shops_pay(on, make_user, auth_client, catalog):
    user = make_shop(make_user, email="wait@example.com", status="pending")
    c = auth_client("vendor", user=user)
    assert c.post("/api/vendor/plan/pay/", {"plan": monthly().pk, "provider": "khalti"}, format="json").status_code == 403
    with pytest.raises(plans.PlanError):
        plans.buy(Vendor.objects.get(user=user), monthly())


def test_on_admin_edits_plan_data_others_cannot(on, auth_client, catalog):
    admin = auth_client("admin")
    plan = monthly()
    res = admin.patch(f"/api/admin/vendor-plans/{plan.pk}/", {"price": "1200", "listing_limit": 300}, format="json")
    assert res.status_code == 200
    plan.refresh_from_db()
    assert plan.price == Decimal("1200") and plan.listing_limit == 300
    assert admin.patch(f"/api/admin/vendor-plans/{plan.pk}/", {"price": "-1"}, format="json").status_code == 400
    assert auth_client("customer").get("/api/admin/vendor-plans/").status_code == 403
    plan.is_active = False
    plan.save()
    assert [p["code"] for p in auth_client("vendor").get("/api/vendor-plans/").data] == ["yearly"]


def test_seed_command_is_safe_to_rerun_and_grants_days(on, shop):
    _, vendor = shop
    VendorPlan.objects.filter(code="monthly").update(price=Decimal("999"))
    call_command("seed_vendor_plans", "--grant", "14", stdout=io.StringIO())
    assert monthly().price == Decimal("999")  # never overwrites an admin's price
    assert plans.summary(vendor)["days_left"] == 14


def test_on_storefront_hides_unpaid_shop_and_counts_only_visible_products(on, shop, catalog, client):
    _, vendor = shop
    Product.objects.create(vendor=vendor, category=catalog, title="Shown phone", price=1000, stock=2, status="active")
    assert client.get(f"/api/vendors/{vendor.slug}/").status_code == 404  # unpaid: hidden like its products
    plans.grant(vendor, monthly(), 30)
    page = client.get(f"/api/vendors/{vendor.slug}/")
    assert page.status_code == 200 and page.data["product_count"] == 1

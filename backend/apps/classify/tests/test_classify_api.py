"""V4 suggestion and price check, flags on publish, admin decisions, A1 summary and results."""
import io

import pytest
from django.core.management import call_command

from apps.catalog.models import Category, Product
from apps.catalog.tests.test_catalog_api import make_shop, png
from apps.classify import services
from apps.classify.models import ClassifierFlag
from apps.evaluation.models import EvalRun
from apps.vendors.models import Vendor

pytestmark = pytest.mark.django_db

PHONES = ["Samsung Galaxy A15 phone", "Redmi Note 13 phone android", "Realme C55 smartphone android",
          "Vivo Y28 phone dual sim", "Oppo A79 smartphone", "Nokia G42 android phone",
          "Samsung Galaxy M14 smartphone", "Redmi 13C phone", "Infinix Hot 40 android phone",
          "Tecno Spark 20 smartphone", "Motorola G54 phone", "Honor X7b android smartphone"]
CLOTHES = ["Cotton kurta for women", "Denim jeans slim fit men", "Dhaka topi handmade",
           "Woollen sweater knit", "Cotton shirt men formal", "Silk saree red", "Linen trousers men",
           "Pashmina shawl women", "Cotton t-shirt round neck", "Kurta suruwal set",
           "Denim jacket women", "Woollen jacket knit warm"]
LAPTOPS = ["Lenovo IdeaPad laptop i5", "HP Pavilion laptop 16GB", "Dell Inspiron notebook i7", "Asus VivoBook laptop",
           "Acer Aspire notebook ryzen", "MacBook Air laptop M2", "Lenovo ThinkPad notebook", "HP Victus gaming laptop",
           "Dell Vostro laptop ssd", "Asus TUF gaming laptop", "Acer Nitro gaming notebook", "MSI Modern laptop ryzen"]
PHONE_SPECS = {"brand": "Samsung", "model": "A15", "ram": 8, "storage": 128}


@pytest.fixture
def market(make_user, auth_client):
    call_command("seed_catalog", stdout=io.StringIO())
    phones, clothing = Category.objects.get(name="Mobile phones"), Category.objects.get(name="Clothing")
    seller = make_shop(make_user, email="seller@example.com", name="Big Shop")
    vendor = Vendor.objects.get(user=seller)
    for i, t in enumerate(PHONES):
        Product.objects.create(vendor=vendor, category=phones, title=t, slug=f"p{i}", price=20000 + 1500 * i,
                               stock=5, status="active", specs=PHONE_SPECS, description="Mobile phone with warranty")
    for i, t in enumerate(CLOTHES):
        Product.objects.create(vendor=vendor, category=clothing, title=t, slug=f"c{i}", price=900 + 150 * i,
                               stock=5, status="active", specs={"material": "cotton"}, description="Clothing, all sizes")
    laptops = Category.objects.get(name="Laptops")
    for i, t in enumerate(LAPTOPS):
        Product.objects.create(vendor=vendor, category=laptops, title=t, slug=f"l{i}", price=60000 + 4000 * i, stock=5,
                               status="active", specs={"brand": "HP", "model": "x", "processor": "i5", "ram": 8, "storage": 512},
                               description="Laptop with charger and warranty")
    me = make_shop(make_user, email="me@example.com", name="My Shop")
    return {"phones": phones, "clothing": clothing, "api": auth_client("vendor", user=me),
            "admin": auth_client("admin")}


def publish(market, title, category, price, specs=None, description=""):
    api = market["api"]
    body = {"title": title, "category": category.pk, "price": str(price), "stock": 3, "description": description,
            "specs": specs or (PHONE_SPECS if category == market["phones"] else {"material": "cotton"})}
    pid = api.post("/api/vendor/products/", body, format="json").data["id"]
    api.post(f"/api/vendor/products/{pid}/images/", {"images": [png()]}, format="multipart")
    res = api.patch(f"/api/vendor/products/{pid}/", {"status": "active"}, format="json")
    assert res.status_code == 200, res.data
    return res.data


def test_suggests_category_and_checks_price(market):
    res = market["api"].post("/api/vendor/classify/", {"title": "Redmi Note 12 android phone", "category": market["phones"].pk,
                                                         "price": "28000"}, format="json")
    assert res.status_code == 200 and res.data["enough_data"]
    top = res.data["suggestions"][0]
    assert top["id"] == market["phones"].pk and top["confidence"] >= 0.7 and "Mobile phones" in top["path"]
    assert res.data["category_flag"] is False
    assert res.data["price"]["ok"] and res.data["price"]["position"] == "inside"
    cheap = market["api"].post("/api/vendor/classify/", {"title": "phone", "category": market["phones"].pk, "price": "90"}, format="json")
    assert cheap.data["price"]["ok"] is False and cheap.data["price"]["position"] == "below"


def test_no_suggestion_without_enough_products(make_user, auth_client):
    call_command("seed_catalog", stdout=io.StringIO())
    api = auth_client("vendor", user=make_shop(make_user))
    res = api.post("/api/vendor/classify/", {"title": "Samsung phone"}, format="json")
    assert res.data["enough_data"] is False and res.data["suggestions"] == [] and res.data["price"] is None


def test_classify_needs_an_approved_vendor(market, auth_client):
    assert auth_client("customer").post("/api/vendor/classify/", {"title": "x"}, format="json").status_code == 403


def test_normal_listing_goes_live(market):
    data = publish(market, "Samsung Galaxy A25 android phone", market["phones"], 31000)
    assert data["status"] == "active" and data["flags"] == []
    assert not ClassifierFlag.objects.exists()


def test_wrong_category_and_odd_price_are_held_for_admin(market):
    data = publish(market, "Samsung Galaxy A25 android phone", market["clothing"], 90000)
    assert data["status"] == "flagged"
    reasons = {f["reason"] for f in data["flags"]}
    assert reasons == {"category", "price"}
    assert any("Mobile phones" in f["text"] for f in data["flags"])
    listed = market["api"].get("/api/vendor/products/?status=flagged").data["results"][0]
    assert listed["flags"] and listed["status"] == "flagged"
    assert not market["api"].get("/api/products/").data["results"] or all(
        p["title"] != data["title"] for p in market["api"].get("/api/products/?q=A25").data["results"])


def test_admin_approves_and_same_values_are_not_flagged_again(market):
    data = publish(market, "Samsung Galaxy A25 android phone", market["phones"], 300)
    assert data["status"] == "flagged"
    listed = market["admin"].get("/api/admin/flags/").data
    assert listed["counts"]["open"] == 1 and listed["results"][0]["flags"][0]["reason"] == "price"
    assert market["admin"].post(f"/api/admin/flags/{data['id']}/approve/").status_code == 200
    assert Product.objects.get(pk=data["id"]).status == "active"
    again = market["api"].patch(f"/api/vendor/products/{data['id']}/", {"description": "Now with case"}, format="json")
    assert again.data["status"] == "active"
    other = market["api"].patch(f"/api/vendor/products/{data['id']}/", {"price": "250"}, format="json")
    assert other.data["status"] == "flagged"   # a different odd price is checked again


def test_admin_sends_back_and_vendor_fixes_it(market):
    data = publish(market, "Samsung Galaxy A25 android phone", market["clothing"], 1200)
    assert {f["reason"] for f in data["flags"]} == {"category"}
    assert market["admin"].post(f"/api/admin/flags/{data['id']}/send-back/").status_code == 200
    back = market["api"].get(f"/api/vendor/products/{data['id']}/").data
    assert back["status"] == "draft" and back["flags"][0]["status"] == "actioned"
    fixed = market["api"].patch(f"/api/vendor/products/{data['id']}/",
                                {"category": market["phones"].pk, "specs": PHONE_SPECS, "price": "31000", "status": "active"},
                                format="json")
    assert fixed.data["status"] == "active" and fixed.data["flags"] == []
    assert set(ClassifierFlag.objects.values_list("status", flat=True)) == {"resolved"}


def test_republishing_a_flagged_product_rechecks_it(market):
    data = publish(market, "Samsung Galaxy A25 android phone", market["phones"], 300)
    still = market["api"].patch(f"/api/vendor/products/{data['id']}/", {"status": "active"}, format="json")
    assert still.data["status"] == "flagged"
    fixed = market["api"].patch(f"/api/vendor/products/{data['id']}/", {"price": "30000", "status": "active"}, format="json")
    assert fixed.data["status"] == "active"


def test_admin_flag_endpoints(market, auth_client):
    data = publish(market, "Samsung Galaxy A25 android phone", market["phones"], 31000)
    assert market["admin"].post(f"/api/admin/flags/{data['id']}/approve/").status_code == 400
    assert market["api"].get("/api/admin/flags/").status_code == 403


def test_admin_summary_lists_flagged_products(market):
    publish(market, "Samsung Galaxy A25 android phone", market["phones"], 300)
    res = market["admin"].get("/api/admin/summary/")
    assert res.status_code == 200
    assert res.data["stats"]["active_vendors"] == 2
    flag = [d for d in res.data["decisions"] if d["type"] == "flag"][0]
    assert "Price" in flag["detail"] and flag["link"] == "/admin/flags"


def test_run_all_evaluations_from_a1(market):
    res = market["admin"].post("/api/admin/algorithm-results/run/")
    assert res.status_code == 200
    assert "recommend" in res.data["errors"]          # no interactions yet: reported, not a crash
    run = EvalRun.objects.get(algorithm="classify")
    assert run.metrics["category"]["accuracy"] >= 0.8
    assert run.metrics["price_flags"]["recall"] >= 0.8
    heads = {h["label"]: h for h in market["admin"].get("/api/admin/algorithm-results/").data["headlines"]}
    assert heads["Category accuracy"]["value"] == run.metrics["category"]["accuracy"]
    assert heads["Recommender RMSE (lower is better)"]["value"] is None


def test_results_are_admin_only(market):
    assert market["api"].get("/api/admin/algorithm-results/").status_code == 403
    assert market["api"].post("/api/admin/algorithm-results/run/").status_code == 403


def test_evaluation_needs_products(db):
    from apps.classify.evaluate import run
    with pytest.raises(ValueError):
        run()


def test_own_price_is_left_out_of_its_category(market):
    """Leave-one-out: an extreme price cannot hide itself by pulling the mean."""
    m = services.model()
    p = Product.objects.get(slug="p0")
    with_self = services.price_stats(m, p.category_id)
    without = services.price_stats(m, p.category_id, exclude_id=p.pk)
    assert without[0] == with_self[0] - 1 and without[1] > with_self[1]


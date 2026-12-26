"""Grouping when vendors save listings, admin review, compare page, match prompt, evaluation."""
import io
import json

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product
from apps.catalog.tests.test_catalog_api import make_shop, png
from apps.compare import services
from apps.compare.models import MatchCandidate
from apps.evaluation.models import EvalRun
from apps.vendors.models import Vendor

pytestmark = pytest.mark.django_db
SPECS = {"brand": "Samsung", "model": "Galaxy A15", "ram": 8, "storage": 128, "battery": 5000}


@pytest.fixture
def market(make_user, auth_client):
    call_command("seed_catalog", stdout=io.StringIO())
    shops = []
    for i, trust in enumerate((91, 72, 96, 48)):
        user = make_shop(make_user, email=f"s{i}@example.com", name=f"Shop {i}")
        Vendor.objects.filter(user=user).update(trust_score=trust, trust_is_new=False)
        shops.append({"vendor": Vendor.objects.get(user=user), "api": auth_client("vendor", user=user)})
    return {"shops": shops, "phones": Category.objects.get(name="Mobile phones")}


def listing(market, i, title="Samsung Galaxy A15, 8 GB RAM, 128 GB", price=28500, specs=None, rating=None):
    """Create through the vendor API (draft, photo, publish) so matching runs like in the app."""
    api = market["shops"][i]["api"]
    body = {"title": title, "category": market["phones"].pk, "price": str(price), "stock": 5,
            "specs": specs or SPECS, "status": "draft"}
    pid = api.post("/api/vendor/products/", body, format="json").data["id"]
    api.post(f"/api/vendor/products/{pid}/images/", {"images": [png()]}, format="multipart")
    assert api.patch(f"/api/vendor/products/{pid}/", {"status": "active"}, format="json").status_code == 200
    p = Product.objects.get(pk=pid)
    if rating:
        Product.objects.filter(pk=pid).update(rating_avg=rating, rating_count=10)
    return p


def test_same_listing_joins_a_group_automatically(market):
    a = listing(market, 0)
    b = listing(market, 1, title="Samsung Galaxy A15 (8GB/128GB)", price=27200)
    a.refresh_from_db(); b.refresh_from_db()
    assert a.group_id and a.group_id == b.group_id
    assert MatchCandidate.objects.get(product_a=b).status == "auto"


def test_different_storage_stays_separate(market):
    a = listing(market, 0)
    b = listing(market, 1, title="Samsung Galaxy A15, 8 GB RAM, 256 GB", specs={**SPECS, "storage": 256})
    a.refresh_from_db(); b.refresh_from_db()
    assert b.group_id is None and not MatchCandidate.objects.exists()


def test_borderline_goes_to_admin_who_confirms(market, auth_client):
    listing(market, 0)
    b = listing(market, 1, title="Samsung A15 phone", specs={**SPECS, "model": "A15"})
    m = MatchCandidate.objects.get(product_a=b)
    assert m.status == "borderline" and 0.60 <= float(m.score) < 0.85
    admin = auth_client("admin")
    d = admin.get("/api/admin/matches/").json()
    assert d["counts"]["borderline"] == 1 and d["results"][0]["a"]["title"] == "Samsung A15 phone"
    assert any(p["key"] == "model" and p["similarity"] < 1 for p in d["results"][0]["breakdown"])
    assert admin.post(f"/api/admin/matches/{m.id}/confirm/").json()["status"] == "confirmed"
    b.refresh_from_db()
    assert b.group_id is not None and b.group.products.count() == 2


def test_admin_split_undoes_an_auto_group_and_is_remembered(market, auth_client):
    listing(market, 0)
    b = listing(market, 1, title="Samsung Galaxy A15 (8GB/128GB)")
    m = MatchCandidate.objects.get(product_a=b)
    admin = auth_client("admin")
    admin.post(f"/api/admin/matches/{m.id}/split/")
    b.refresh_from_db()
    assert b.group_id is None
    services.assign(b)  # saving again must not group them again
    b.refresh_from_db()
    assert b.group_id is None
    assert admin.post(f"/api/admin/matches/{m.id}/split/").status_code == 400


def test_admin_matches_are_admin_only(market):
    assert market["shops"][0]["api"].get("/api/admin/matches/").status_code == 403


def test_compare_page_best_pick(market):
    listing(market, 0, price=28500, rating=4.7)
    listing(market, 1, title="Samsung Galaxy A15 (8GB/128GB)", price=27200, rating=4.2)
    listing(market, 2, title="New Samsung Galaxy A15 128GB storage 8GB RAM official", price=28900, rating=4.8)
    low = listing(market, 3, title="Samsung Galaxy A15, 8 GB RAM, 128 GB (sealed)", price=25900, rating=3.6)
    d = APIClient().get(f"/api/products/{low.slug}/compare/", {"budget": 30000, "min_ram": 8}).json()
    assert len(d["offers"]) == 4
    by_shop = {o["vendor"]["shop_name"]: o for o in d["offers"]}
    assert by_shop["Shop 3"]["eligible"] is False and by_shop["Shop 3"]["labels"] == []
    assert d["best_pick"]["vendor"]["shop_name"] != "Shop 3"
    assert "cheapest" in by_shop["Shop 1"]["labels"] and "trusted" in by_shop["Shop 2"]["labels"]
    assert d["reason"] and d["needs_available"] == {"budget": True, "min_ram": True}
    trusted = APIClient().get(f"/api/products/{low.slug}/compare/", {"rank": "trusted"}).json()
    assert trusted["best_pick"]["vendor"]["shop_name"] == "Shop 2"
    detail = APIClient().get(f"/api/products/{low.slug}/").json()
    assert detail["offers"]["count"] == 4 and float(detail["offers"]["min_price"]) == 25900


def test_compare_alternatives(market):
    p = listing(market, 0)
    listing(market, 1, title="Samsung Galaxy A25, 8 GB RAM, 128 GB", price=31000,
            specs={**SPECS, "model": "Galaxy A25", "battery": 6000})
    listing(market, 2, title="Redmi 13C, 4 GB RAM, 64 GB", price=16000,
            specs={"brand": "Xiaomi", "model": "Redmi 13C", "ram": 4, "storage": 64, "battery": 5000})
    d = APIClient().get(f"/api/products/{p.slug}/compare/").json()
    alts = d["alternatives"]["items"]
    assert [a["product"]["title"][:16] for a in alts] == ["Samsung Galaxy A", "Redmi 13C, 4 GB "]
    assert alts[0]["notes"] == ["Battery +1,000 mAh"] and float(alts[0]["price_diff"]) == 2500
    assert d["best_pick"]["vendor"]["shop_name"] == "Shop 0" and len(d["offers"]) == 1


def test_compare_bad_rank(market):
    p = listing(market, 0)
    assert APIClient().get(f"/api/products/{p.slug}/compare/", {"rank": "x"}).status_code == 400
    assert APIClient().get(f"/api/products/{p.slug}/compare/", {"budget": "x"}).status_code == 400


def test_match_prompt_for_vendor(market):
    listing(market, 0)
    api = market["shops"][1]["api"]
    q = {"category": market["phones"].pk, "title": "Galaxy A15 8/128", "specs": json.dumps(SPECS)}
    m = api.get("/api/vendor/products/match/", q).json()["match"]
    assert m["decision"] == "auto" and m["score"] >= 0.85 and m["shops"] == 1
    q["specs"] = json.dumps({**SPECS, "storage": 256})
    assert api.get("/api/vendor/products/match/", q).json()["match"] is None
    own = market["shops"][0]["api"]
    q["specs"] = json.dumps(SPECS)
    assert own.get("/api/vendor/products/match/", q).json()["match"] is None  # own listings never match
    assert api.get("/api/vendor/products/match/", {**q, "specs": "{bad"}).status_code == 400


def test_unpublishing_leaves_the_group(market):
    listing(market, 0)
    b = listing(market, 1, title="Samsung Galaxy A15 (8GB/128GB)")
    market["shops"][1]["api"].patch(f"/api/vendor/products/{b.id}/", {"status": "draft"}, format="json")
    b.refresh_from_db()
    assert b.group_id is None


def test_evaluation(market):
    listing(market, 0, price=28500, rating=4.7)
    listing(market, 1, title="Samsung Galaxy A15 (8GB/128GB)", price=27200, rating=4.2)
    call_command("run_evaluations", "--only", "compare", stdout=io.StringIO())
    m = EvalRun.objects.get(algorithm="compare").metrics
    assert m["matching"]["pairs"] == 100
    assert m["matching"]["at_auto"]["accuracy"] > m["matching_spec_formula_only"]["at_auto"]["accuracy"]
    assert m["best_vs_cheapest"]["groups"] == 1



def test_product_rail_leaves_out_other_offers_of_the_same_product(market):
    """Grouped listings are the same product, so "You may also like" does not show them."""
    from apps.recommend.services import for_product
    a = listing(market, 0)
    b = listing(market, 1, title="Samsung Galaxy A15 (8GB/128GB)", price=27200)
    c = listing(market, 2, title="Samsung Galaxy A25, 8 GB RAM, 128 GB", specs={**SPECS, "model": "Galaxy A25"})
    a.refresh_from_db()
    _, ids = for_product(a)
    assert b.id not in ids and c.id in ids

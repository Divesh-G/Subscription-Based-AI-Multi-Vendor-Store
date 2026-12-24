"""GET search/ with a small catalog: correction, synonyms, ranking, filters."""
import io

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.catalog.models import Category, Product
from apps.catalog.tests.test_catalog_api import make_shop
from apps.search import services
from apps.search.models import Synonym
from apps.vendors.models import Vendor

pytestmark = pytest.mark.django_db


def add(vendor, category, title, price=1000, brand="", description="", status="active"):
    n = Product.objects.count()
    return Product.objects.create(
        vendor=vendor, category=category, title=title, slug=f"p-{n}", price=price, stock=5,
        specs={"brand": brand} if brand else {}, description=description, status=status,
    )


@pytest.fixture
def catalog(make_user):
    call_command("seed_catalog", stdout=io.StringIO())
    services.invalidate()
    shop = Vendor.objects.get(user=make_shop(make_user))
    other = Vendor.objects.get(user=make_shop(make_user, email="b@example.com", name="Other Shop"))
    phones = Category.objects.get(name="Mobile phones")
    shoes = Category.objects.get(name="Shoes")
    tea = Category.objects.get(name="Tea and coffee")
    return {
        "galaxy": add(shop, phones, "Samsung Galaxy A15, 6 GB RAM", 21000, brand="Samsung"),
        "redmi": add(other, phones, "Redmi Note 13", 24000, brand="Xiaomi", description="A Samsung rival."),
        "runner": add(shop, shoes, "Running shoes, men", 4500, brand="Goldstar"),
        "boots": add(other, shoes, "Leather boots", 6500, description="Waterproof shoes for hills."),
        "ilam": add(shop, tea, "Ilam orthodox tea", 800, brand="Kanchanjangha"),
        "draft": add(shop, phones, "Samsung Galaxy draft", 1, status="draft"),
    }


def get(**params):
    return APIClient().get("/api/search/", params).json()


def titles(data):
    return [r["title"] for r in data["results"]]


def test_typo_is_corrected_with_did_you_mean(catalog):
    d = get(q="samsng")
    assert d["corrected_query"] == "samsung" and d["changes"] == [["samsng", "samsung"]]
    assert titles(d)[0] == "Samsung Galaxy A15, 6 GB RAM"
    assert "Samsung Galaxy draft" not in titles(d)


def test_search_exactly_keeps_the_typo(catalog):
    d = get(q="samsng", exact="1")
    assert d["corrected_query"] is None and d["exact"] is True and d["count"] == 0


def test_title_match_ranks_above_description_match(catalog):
    assert titles(get(q="samsung")) == ["Samsung Galaxy A15, 6 GB RAM", "Redmi Note 13"]
    assert titles(get(q="shoes"))[0] == "Running shoes, men"  # title + category beats category + description


def test_romanized_nepali_synonym(catalog):
    d = get(q="jutta")
    assert set(titles(d)) == {"Running shoes, men", "Leather boots"} and d["corrected_query"] is None


def test_admin_added_synonym_works_without_restart(catalog):
    assert get(q="chiyapatti")["count"] == 0
    Synonym.objects.create(term="chiyapatti", maps_to="tea")
    assert titles(get(q="chiyapatti")) == ["Ilam orthodox tea"]


def test_new_product_is_found_and_its_words_join_the_vocabulary(catalog):
    assert get(q="kettle")["count"] == 0
    add(catalog["galaxy"].vendor, Category.objects.get(name="Kitchen"), "Electric kettle 1.5 L", 2500)
    d = get(q="kettel")
    assert d["corrected_query"] == "kettle" and titles(d) == ["Electric kettle 1.5 L"]


def test_every_word_must_match(catalog):
    assert titles(get(q="samsung galaxy")) == ["Samsung Galaxy A15, 6 GB RAM"]
    assert get(q="samsung boots")["count"] == 0


def test_filters_and_category_counts(catalog):
    d = get(q="shoes", max_price="5000")
    assert titles(d) == ["Running shoes, men"]
    d = get(q="samsung", category="electronics")
    assert d["count"] == 2
    counts = {c["slug"]: c["count"] for c in get(q="samsung", category="shoes")["categories"]}
    assert counts["electronics"] == 2  # counts ignore the chosen category
    assert get(q="samsung", category="shoes")["count"] == 0


def test_sort_by_price(catalog):
    d = get(q="shoes", sort="price_desc")
    assert titles(d) == ["Leather boots", "Running shoes, men"] and d["sort"] == "price_desc"


def test_empty_query_browses_everything_newest_first(catalog):
    d = get()
    assert d["count"] == 5 and d["sort"] == "new" and d["corrected_query"] is None
    assert titles(d)[0] == "Ilam orthodox tea"


def test_hidden_shop_drops_out(catalog):
    Vendor.objects.filter(pk=catalog["ilam"].vendor_id).update(status="suspended")
    services.invalidate()
    assert get(q="tea")["count"] == 0


def test_bad_price_is_a_400(catalog):
    assert APIClient().get("/api/search/", {"q": "tea", "min_price": "x"}).status_code == 400


def test_unknown_word_finds_nothing(catalog):
    d = get(q="xyzzyq")
    assert d["count"] == 0 and d["shop_count"] == 0


def test_change_made_by_another_process_is_seen(catalog):
    from apps.search.models import IndexVersion
    assert get(q="chiyapatti")["count"] == 0
    Synonym.objects.bulk_create([Synonym(term="chiyapatti", maps_to="tea")])  # no signal in this process
    assert get(q="chiyapatti")["count"] == 0  # this process still has its old copy
    IndexVersion.objects.update_or_create(pk=1, defaults={"token": "from-another-worker"})
    assert titles(get(q="chiyapatti")) == ["Ilam orthodox tea"]

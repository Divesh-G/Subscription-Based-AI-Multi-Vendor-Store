"""Step 3: categories, spec templates (A5), vendor products (V3, V4), public browsing (C1)."""
import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from PIL import Image

from apps.catalog.models import Category, Product, SpecTemplate
from apps.vendors.models import Vendor

pytestmark = pytest.mark.django_db


def png(name="photo.png"):
    buf = io.BytesIO()
    Image.new("RGB", (8, 10), "#B6A58A").save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@pytest.fixture
def phones(db):
    call_command("seed_catalog", stdout=io.StringIO())
    return Category.objects.get(name="Mobile phones")


def make_shop(make_user, email="shop@example.com", status="active", name="Test Shop"):
    user = make_user("vendor", email=email)
    Vendor.objects.create(
        user=user, shop_name=name, main_category=Category.objects.get(slug="electronics"), about="x",
        pan_no="123456789", contact_mobile="9812345678",
        registration_doc=SimpleUploadedFile("d.pdf", b"%PDF"), status=status,
    )
    return user


@pytest.fixture
def shop(make_user, auth_client):
    return auth_client("vendor", user=make_shop(make_user))


def phone_body(category, **overrides):
    body = {
        "title": "Sample Phone X, 8 GB RAM, 128 GB", "category": category.pk, "price": "28500",
        "mrp": "30000", "stock": 20, "description": "Unlocked dual-SIM.",
        "specs": {"brand": "Sample", "model": "Phone X", "ram": "8", "storage": "128", "battery": "5000"},
        "variants": [{"key": "colour", "value": "Graphite"}, {"key": "colour", "value": "Silver"}],
    }
    body.update(overrides)
    return body


def create(client, category, **overrides):
    return client.post("/api/vendor/products/", phone_body(category, **overrides), format="json")


def publish(client, product_id):
    client.post(f"/api/vendor/products/{product_id}/images/", {"images": [png()]}, format="multipart")
    return client.patch(f"/api/vendor/products/{product_id}/", {"status": "active"}, format="json")


# ---- categories and templates -------------------------------------------------------

def test_top_level_categories_exist_after_migrate(client):
    slugs = [c["slug"] for c in client.get("/api/categories/").data]
    assert slugs[:2] == ["fashion", "electronics"] and len(slugs) == 8


def test_category_tree_and_inherited_template(client, phones):
    tree = client.get("/api/categories/").data
    electronics = next(c for c in tree if c["slug"] == "electronics")
    assert "Mobile phones" in [c["name"] for c in electronics["children"]]
    res = client.get(f"/api/categories/{phones.pk}/spec-template/")
    assert [f["key"] for f in res.data["fields"]][:2] == ["brand", "model"]


def test_inactive_category_hidden(client, phones):
    phones.is_active = False
    phones.save()
    electronics = next(c for c in client.get("/api/categories/").data if c["slug"] == "electronics")
    assert "Mobile phones" not in [c["name"] for c in electronics["children"]]


def test_admin_saves_template(auth_client, phones):
    admin = auth_client("admin")
    fields = [{"key": "brand", "label": "Brand", "type": "text", "required": True, "match_weight": 40}]
    res = admin.put(f"/api/admin/categories/{phones.pk}/spec-template/", {"fields": fields}, format="json")
    assert res.status_code == 200
    assert SpecTemplate.objects.get(category=phones).fields[0]["match_weight"] == 40


def test_admin_template_errors_by_row(auth_client, phones):
    res = auth_client("admin").put(f"/api/admin/categories/{phones.pk}/spec-template/",
                                   {"fields": [{"key": "ok", "label": "Ok", "type": "text"}, {"key": "1bad", "label": "x", "type": "text"}]},
                                   format="json")
    assert res.status_code == 400 and list(res.data["fields"]) == [1]


def test_admin_creates_subcategory_two_levels_only(auth_client, phones):
    admin = auth_client("admin")
    res = admin.post("/api/admin/categories/", {"name": "Tablets", "parent": phones.parent_id}, format="json")
    assert res.status_code == 201 and res.data["slug"] == "tablets"
    res = admin.post("/api/admin/categories/", {"name": "Too deep", "parent": phones.pk}, format="json")
    assert res.status_code == 400


@pytest.mark.parametrize("role", ["vendor", "customer"])
def test_only_admin_edits_templates(auth_client, phones, role):
    res = auth_client(role).put(f"/api/admin/categories/{phones.pk}/spec-template/", {"fields": []}, format="json")
    assert res.status_code == 403


def test_vendor_apply_uses_category_slug(make_user, auth_client):
    c = auth_client("vendor", user=make_user("vendor", email="v2@example.com"))
    res = c.post("/api/vendors/apply/", {
        "shop_name": "Slug Shop", "main_category": "groceries", "about": "x", "pan_no": "123456789",
        "contact_mobile": "9812345678", "registration_doc": SimpleUploadedFile("d.pdf", b"%PDF"),
    }, format="multipart")
    assert res.status_code == 201 and res.data["main_category"] == "groceries"
    assert res.data["main_category_label"] == "Groceries"


# ---- vendor products (V3, V4) ---------------------------------------------------------

def test_create_product_with_specs_and_variants(shop, phones):
    res = create(shop, phones)
    assert res.status_code == 201, res.data
    assert res.data["status"] == "draft"
    assert res.data["specs"] == {"brand": "Sample", "model": "Phone X", "ram": 8, "storage": 128, "battery": 5000}
    assert [v["value"] for v in res.data["variants"]] == ["Graphite", "Silver"]
    assert res.data["slug"] == "sample-phone-x-8-gb-ram-128-gb"


def test_specs_stored_as_jsonb_numbers(shop, phones):
    create(shop, phones)
    assert Product.objects.filter(specs__ram__gte=8, specs__brand="Sample").count() == 1


def test_missing_required_spec(shop, phones):
    res = create(shop, phones, specs={"brand": "Sample", "ram": "8", "storage": "128"})
    assert res.status_code == 400 and res.data["specs"] == {"model": "Model is required."}


def test_variant_must_be_variant_field(shop, phones):
    res = create(shop, phones, variants=[{"key": "ram", "value": "8"}])
    assert res.status_code == 400 and "variants" in res.data


def test_mrp_below_price_rejected(shop, phones):
    res = create(shop, phones, mrp="1000")
    assert res.status_code == 400 and "mrp" in res.data


def test_cannot_publish_without_photo(shop, phones):
    assert create(shop, phones, status="active").status_code == 400
    pid = create(shop, phones).data["id"]
    res = shop.patch(f"/api/vendor/products/{pid}/", {"status": "active"}, format="json")
    assert res.status_code == 400 and "status" in res.data


def test_publish_after_photo(shop, phones):
    pid = create(shop, phones).data["id"]
    res = publish(shop, pid)
    assert res.status_code == 200 and res.data["status"] == "active"
    assert res.data["image"].startswith("/media/products/")


def test_photo_limit_and_type(shop, phones, settings):
    settings.PRODUCT_MAX_IMAGES = 2
    pid = create(shop, phones).data["id"]
    url = f"/api/vendor/products/{pid}/images/"
    assert shop.post(url, {"images": [png("a.png"), png("b.png"), png("c.png")]}, format="multipart").status_code == 400
    bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
    assert shop.post(url, {"images": [bad]}, format="multipart").status_code == 400
    res = shop.post(url, {"images": [png("a.png"), png("b.png")]}, format="multipart")
    assert res.status_code == 201
    assert len(res.data["images"]) == 2 and res.data["image"] == res.data["images"][0]["url"]


def test_cannot_delete_last_photo_of_published_product(shop, phones):
    pid = create(shop, phones).data["id"]
    publish(shop, pid)
    image_id = shop.get(f"/api/vendor/products/{pid}/").data["images"][0]["id"]
    assert shop.delete(f"/api/vendor/products/{pid}/images/{image_id}/").status_code == 400
    shop.patch(f"/api/vendor/products/{pid}/", {"status": "draft"}, format="json")
    assert shop.delete(f"/api/vendor/products/{pid}/images/{image_id}/").status_code == 204


def test_edit_replaces_variants_and_revalidates_on_category_change(shop, phones):
    pid = create(shop, phones).data["id"]
    res = shop.patch(f"/api/vendor/products/{pid}/", {"variants": [{"key": "colour", "value": "Blue"}]}, format="json")
    assert [v["value"] for v in res.data["variants"]] == ["Blue"]
    laptops = Category.objects.get(name="Laptops")
    res = shop.patch(f"/api/vendor/products/{pid}/", {"category": laptops.pk}, format="json")
    assert res.status_code == 400 and "processor" in res.data["specs"]


def test_vendor_list_counts_and_filter(shop, phones):
    a = create(shop, phones).data["id"]
    create(shop, phones, title="Second phone")
    publish(shop, a)
    res = shop.get("/api/vendor/products/?status=draft")
    assert [p["title"] for p in res.data["results"]] == ["Second phone"]
    assert res.data["counts"] == {"draft": 1, "active": 1, "flagged": 0, "all": 2}


def test_vendor_sees_only_own_products(shop, phones, make_user, auth_client):
    pid = create(shop, phones).data["id"]
    other = auth_client("vendor", user=make_shop(make_user, email="o@example.com", name="Other"))
    assert other.get(f"/api/vendor/products/{pid}/").status_code == 404
    assert other.patch(f"/api/vendor/products/{pid}/", {"title": "Hijack"}, format="json").status_code == 404
    assert other.delete(f"/api/vendor/products/{pid}/").status_code == 404
    assert other.get("/api/vendor/products/").data["results"] == []


def test_pending_vendor_cannot_add_products(make_user, auth_client, phones):
    c = auth_client("vendor", user=make_shop(make_user, email="p@example.com", status="pending", name="Pending"))
    assert create(c, phones).status_code == 403


def test_vendor_deletes_product(shop, phones):
    pid = create(shop, phones).data["id"]
    assert shop.delete(f"/api/vendor/products/{pid}/").status_code == 204
    assert not Product.objects.filter(pk=pid).exists()


# ---- public browsing --------------------------------------------------------------------

def test_public_sees_only_active_products_of_active_shops(client, shop, phones):
    draft = create(shop, phones, title="Draft phone").data
    live = create(shop, phones, title="Live phone").data
    publish(shop, live["id"])
    titles = [p["title"] for p in client.get("/api/products/").data["results"]]
    assert titles == ["Live phone"]
    assert client.get(f"/api/products/{draft['slug']}/").status_code == 404

    Vendor.objects.update(status="suspended")
    assert client.get("/api/products/").data["results"] == []


def test_category_filter_includes_children_and_price_sort(client, shop, phones):
    for title, price in (("Cheap phone", "9000"), ("Dear phone", "90000")):
        publish(shop, create(shop, phones, title=title, price=price, mrp=None).data["id"])
    res = client.get("/api/products/?category=electronics&sort=price_asc")
    assert [p["title"] for p in res.data["results"]] == ["Cheap phone", "Dear phone"]
    assert client.get("/api/products/?category=fashion").data["results"] == []
    assert [p["title"] for p in client.get("/api/products/?max_price=10000").data["results"]] == ["Cheap phone"]
    assert [p["title"] for p in client.get("/api/products/?q=dear").data["results"]] == ["Dear phone"]
    assert client.get("/api/products/?min_price=abc").status_code == 400


def test_product_detail_has_labelled_specs_and_variants(client, shop, phones):
    data = create(shop, phones).data
    publish(shop, data["id"])
    res = client.get(f"/api/products/{data['slug']}/")
    assert res.status_code == 200
    assert res.data["specs"][2] == {"key": "ram", "label": "RAM", "value": 8, "unit": "GB"}
    assert res.data["variants"] == [{"key": "colour", "label": "Colour", "values": ["Graphite", "Silver"]}]
    assert res.data["category"]["path"] == "Electronics / Mobile phones"
    assert res.data["vendor"]["shop_name"] == "Test Shop"


def test_home(client, shop, phones):
    publish(shop, create(shop, phones).data["id"])
    res = client.get("/api/home/")
    assert len(res.data["categories"]) == 8
    assert res.data["new_products"][0]["title"].startswith("Sample Phone X")
    assert res.data["shops"][0]["product_count"] == 1


def test_seed_catalog_is_idempotent(phones):
    before = Category.objects.count()
    call_command("seed_catalog", stdout=io.StringIO())
    assert Category.objects.count() == before

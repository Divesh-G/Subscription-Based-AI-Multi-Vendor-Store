"""Step 2: vendor applies (V1), admin approves or rejects (A2), approved vendor enters /vendor."""
import io

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.conftest import PASSWORD
from apps.vendors import services
from apps.catalog.models import Category
from apps.vendors.models import Vendor

pytestmark = pytest.mark.django_db


def png(name="logo.png"):
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), "#AE563C").save(buf, "PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


def pdf(name="registration.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4 test", content_type="application/pdf")


def form(**overrides):
    data = {
        "shop_name": "Test Loom Co.", "main_category": "fashion",
        "about": "Hand-woven stoles and table linen.", "pan_no": "123456789",
        "contact_mobile": "9812345678", "logo": png(), "registration_doc": pdf(),
    }
    data.update(overrides)
    return data


def apply(client, **overrides):
    return client.post("/api/vendors/apply/", form(**overrides), format="multipart")


@pytest.fixture
def vendor_client(make_user, auth_client):
    user = make_user("vendor")
    return auth_client("vendor", user=user), user


@pytest.fixture
def admin_client(auth_client):
    return auth_client("admin")


# ---- apply (V1) ---------------------------------------------------------------

def test_vendor_can_apply(vendor_client):
    c, user = vendor_client
    res = apply(c)
    assert res.status_code == 201
    assert res.data["status"] == "pending"
    assert res.data["slug"] == "test-loom-co"
    assert res.data["has_document"] is True
    assert "registration_doc" not in res.data  # never expose the private file path


def test_document_is_not_in_public_media(vendor_client, settings):
    c, user = vendor_client
    apply(c)
    doc_path = user.vendor.registration_doc.path
    assert str(settings.PRIVATE_MEDIA_ROOT) in doc_path
    assert str(settings.MEDIA_ROOT) not in doc_path


def test_customer_cannot_apply(auth_client):
    assert apply(auth_client("customer")).status_code == 403


def test_anonymous_cannot_apply(client):
    assert apply(client).status_code == 401


def test_cannot_apply_twice_while_pending(vendor_client):
    c, _ = vendor_client
    apply(c)
    res = apply(c, shop_name="Second Shop")
    assert res.status_code == 400
    assert Vendor.objects.count() == 1


@pytest.mark.parametrize("field,value", [
    ("pan_no", "12345"),
    ("contact_mobile", "12345"),
    ("main_category", "weapons"),
])
def test_invalid_fields_rejected(vendor_client, field, value):
    c, _ = vendor_client
    res = apply(c, **{field: value})
    assert res.status_code == 400
    assert field in res.data


def test_document_required(vendor_client):
    c, _ = vendor_client
    data = form()
    del data["registration_doc"]
    res = c.post("/api/vendors/apply/", data, format="multipart")
    assert res.status_code == 400 and "registration_doc" in res.data


def test_wrong_file_type_rejected(vendor_client):
    c, _ = vendor_client
    res = apply(c, registration_doc=SimpleUploadedFile("run.exe", b"MZ", content_type="application/octet-stream"))
    assert res.status_code == 400 and "registration_doc" in res.data


def test_oversized_file_rejected(vendor_client, settings):
    settings.UPLOAD_MAX_MB = 0
    c, _ = vendor_client
    res = apply(c)
    assert res.status_code == 400 and "registration_doc" in res.data


def test_duplicate_shop_name_rejected(vendor_client, make_user, auth_client):
    c, _ = vendor_client
    apply(c)
    other = auth_client("vendor", user=make_user("vendor", email="other@example.com"))
    res = apply(other, shop_name="test loom co.")
    assert res.status_code == 400 and "shop_name" in res.data


def test_get_apply_returns_options_and_application(vendor_client):
    c, _ = vendor_client
    res = c.get("/api/vendors/apply/")
    assert res.data["application"] is None and res.data["can_apply"] is True
    assert {"value": "fashion", "label": "Fashion and clothing"} in res.data["categories"]
    apply(c)
    res = c.get("/api/vendors/apply/")
    assert res.data["application"]["status"] == "pending" and res.data["can_apply"] is False


def test_me_shows_shop_status(vendor_client):
    c, _ = vendor_client
    assert c.get("/api/me/").data["shop"] is None
    apply(c)
    assert c.get("/api/me/").data["shop"]["status"] == "pending"


# ---- admin review (A2) ------------------------------------------------------------

def test_admin_lists_by_status_with_counts(vendor_client, admin_client):
    c, _ = vendor_client
    apply(c)
    res = admin_client.get("/api/admin/vendors/?status=pending")
    assert res.status_code == 200
    assert [r["shop_name"] for r in res.data["results"]] == ["Test Loom Co."]
    assert res.data["counts"]["pending"] == 1 and res.data["counts"]["active"] == 0
    assert admin_client.get("/api/admin/vendors/?status=active").data["results"] == []


@pytest.mark.parametrize("role", ["vendor", "customer"])
def test_non_admin_cannot_review(auth_client, role):
    c = auth_client(role)
    assert c.get("/api/admin/vendors/").status_code == 403
    assert c.post("/api/admin/vendors/1/approve/").status_code == 403


def test_admin_approves(vendor_client, admin_client):
    c, user = vendor_client
    shop_id = apply(c).data["id"]
    res = admin_client.post(f"/api/admin/vendors/{shop_id}/approve/")
    assert res.status_code == 200
    assert res.data["status"] == "active"
    assert res.data["approved_at"] and res.data["reviewed_by"] == "admin@example.com"


def test_reject_needs_reason(vendor_client, admin_client):
    c, _ = vendor_client
    shop_id = apply(c).data["id"]
    res = admin_client.post(f"/api/admin/vendors/{shop_id}/reject/", {"reason": "  "}, format="json")
    assert res.status_code == 400
    assert Vendor.objects.get(pk=shop_id).status == "pending"


def test_rejected_vendor_can_reapply(vendor_client, admin_client):
    c, _ = vendor_client
    shop_id = apply(c).data["id"]
    res = admin_client.post(f"/api/admin/vendors/{shop_id}/reject/", {"reason": "PAN does not match the document."}, format="json")
    assert res.data["status"] == "rejected"
    assert c.get("/api/me/").data["shop"]["reject_reason"] == "PAN does not match the document."

    res = apply(c, pan_no="987654321")
    assert res.status_code == 201
    assert res.data["id"] == shop_id  # same shop row, back to waiting
    assert res.data["status"] == "pending" and res.data["reject_reason"] == ""


def test_cannot_approve_twice(vendor_client, admin_client):
    c, _ = vendor_client
    shop_id = apply(c).data["id"]
    admin_client.post(f"/api/admin/vendors/{shop_id}/approve/")
    res = admin_client.post(f"/api/admin/vendors/{shop_id}/approve/")
    assert res.status_code == 400
    res = admin_client.post(f"/api/admin/vendors/{shop_id}/reject/", {"reason": "late"}, format="json")
    assert res.status_code == 400


def test_admin_can_download_document_others_cannot(vendor_client, admin_client):
    c, _ = vendor_client
    shop_id = apply(c).data["id"]
    res = admin_client.get(f"/api/admin/vendors/{shop_id}/document/")
    assert res.status_code == 200
    assert b"".join(res.streaming_content).startswith(b"%PDF")
    assert c.get(f"/api/admin/vendors/{shop_id}/document/").status_code == 403


# ---- vendor area (V2 entry) -------------------------------------------------------

def test_only_approved_vendor_enters_vendor_area(vendor_client, admin_client):
    c, _ = vendor_client
    assert c.get("/api/vendor/summary/").status_code == 403  # not applied
    shop_id = apply(c).data["id"]
    assert c.get("/api/vendor/summary/").status_code == 403  # waiting
    admin_client.post(f"/api/admin/vendors/{shop_id}/approve/")
    res = c.get("/api/vendor/summary/")
    assert res.status_code == 200 and res.data["shop"]["shop_name"] == "Test Loom Co."


def test_full_flow_through_login(client, admin_client):
    """Done-check for Step 2: register as vendor, apply, admin approves, log in, open /vendor."""
    reg = client.post("/api/auth/register/", {
        "email": "newshop@example.com", "password": PASSWORD, "name": "New Shop", "role": "vendor",
    }, format="json")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {reg.data['access']}")
    shop_id = apply(client).data["id"]
    admin_client.post(f"/api/admin/vendors/{shop_id}/approve/")

    client.credentials()
    login = client.post("/api/auth/login/", {"email": "newshop@example.com", "password": PASSWORD}, format="json")
    assert login.data["user"]["shop"]["status"] == "active"
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
    assert client.get("/api/vendor/summary/").status_code == 200


# ---- services (pure rules) -------------------------------------------------------

def test_service_rules(make_user):
    admin = make_user("admin")
    shop = Vendor.objects.create(
        user=make_user("vendor"), shop_name="Rule Shop", main_category=Category.objects.get(slug="other"), about="x",
        pan_no="123456789", contact_mobile="9812345678", registration_doc=pdf(),
    )
    with pytest.raises(services.TransitionError):
        services.reject(shop, admin, "")
    services.approve(shop, admin)
    assert shop.status == "active"
    with pytest.raises(services.TransitionError):
        services.approve(shop, admin)


def test_slug_is_unique(make_user):
    a = Vendor.objects.create(user=make_user("vendor", email="a@example.com"), shop_name="Same Name",
                              main_category=Category.objects.get(slug="other"), about="x", pan_no="123456789",
                              contact_mobile="9812345678", registration_doc=pdf())
    b = Vendor(user=make_user("vendor", email="b@example.com"), shop_name="Same Name",
               main_category=Category.objects.get(slug="other"), about="x", pan_no="123456789",
               contact_mobile="9812345678", registration_doc=pdf())
    b.save()
    assert a.slug == "same-name" and b.slug == "same-name-2"

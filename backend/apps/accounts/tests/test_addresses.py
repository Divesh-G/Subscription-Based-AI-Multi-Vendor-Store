"""me/addresses/: own addresses only, one default."""
import pytest

pytestmark = pytest.mark.django_db

ADDRESS = {
    "label": "Home", "province": "Bagmati", "district": "Kathmandu",
    "municipality": "Kathmandu Metropolitan City", "ward": 10, "landmark": "Near Baneshwor chowk",
}


def test_first_address_becomes_default(auth_client):
    c = auth_client("customer")
    res = c.post("/api/me/addresses/", ADDRESS, format="json")
    assert res.status_code == 201
    assert res.data["is_default"] is True


def test_new_default_clears_old_default(auth_client):
    c = auth_client("customer")
    c.post("/api/me/addresses/", ADDRESS, format="json")
    c.post("/api/me/addresses/", {**ADDRESS, "label": "Office", "is_default": True}, format="json")
    rows = c.get("/api/me/addresses/").data
    defaults = [a["label"] for a in rows if a["is_default"]]
    assert defaults == ["Office"]


def test_addresses_are_private(auth_client):
    auth_client("customer").post("/api/me/addresses/", ADDRESS, format="json")
    other = auth_client("vendor")
    assert other.get("/api/me/addresses/").data == []


def test_invalid_ward_rejected(auth_client):
    res = auth_client("customer").post("/api/me/addresses/", {**ADDRESS, "ward": 0}, format="json")
    assert res.status_code == 400

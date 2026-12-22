"""Register, login, refresh and /me/."""
import pytest

from apps.accounts.models import User

from apps.conftest import PASSWORD

pytestmark = pytest.mark.django_db


def register(client, **overrides):
    body = {"email": "sita@example.com", "password": PASSWORD, "name": "Sita", "phone": "9800000000"}
    body.update(overrides)
    return client.post("/api/auth/register/", body, format="json")


def test_register_customer_returns_jwt(client):
    res = register(client)
    assert res.status_code == 201
    assert res.data["user"]["role"] == "customer"
    assert res.data["access"] and res.data["refresh"]


def test_register_vendor(client):
    res = register(client, email="shop@example.com", role="vendor")
    assert res.status_code == 201
    assert User.objects.get(email="shop@example.com").role == "vendor"


def test_register_admin_is_rejected(client):
    res = register(client, role="admin")
    assert res.status_code == 400
    assert "role" in res.data
    assert not User.objects.filter(role="admin").exists()


def test_register_duplicate_email_case_insensitive(client, make_user):
    make_user(email="sita@example.com")
    res = register(client, email="SITA@example.com")
    assert res.status_code == 400
    assert "email" in res.data


def test_register_weak_password_rejected(client):
    res = register(client, password="12345")
    assert res.status_code == 400


def test_login_returns_tokens_and_role(client, make_user):
    make_user("vendor", email="ram@example.com")
    res = client.post("/api/auth/login/", {"email": "ram@example.com", "password": PASSWORD}, format="json")
    assert res.status_code == 200
    assert res.data["access"] and res.data["refresh"]
    assert res.data["user"]["role"] == "vendor"


def test_login_wrong_password_is_401(client, make_user):
    make_user(email="ram@example.com")
    res = client.post("/api/auth/login/", {"email": "ram@example.com", "password": "wrong-pass"}, format="json")
    assert res.status_code == 401
    assert "access" not in res.data


def test_refresh_gives_new_access_token(client, make_user):
    make_user(email="ram@example.com")
    login = client.post("/api/auth/login/", {"email": "ram@example.com", "password": PASSWORD}, format="json")
    res = client.post("/api/auth/refresh/", {"refresh": login.data["refresh"]}, format="json")
    assert res.status_code == 200
    assert res.data["access"]


def test_me_requires_login(client):
    assert client.get("/api/me/").status_code == 401


def test_me_get_and_patch(auth_client):
    c = auth_client("customer")
    assert c.get("/api/me/").data["email"] == "customer@example.com"
    res = c.patch("/api/me/", {"name": "Hari", "role": "admin"}, format="json")
    assert res.status_code == 200
    assert res.data["name"] == "Hari"
    assert res.data["role"] == "customer"  # role is read-only


def test_createsuperuser_is_admin(make_user):
    admin = make_user("admin")
    assert admin.role == "admin" and admin.is_staff and admin.is_superuser

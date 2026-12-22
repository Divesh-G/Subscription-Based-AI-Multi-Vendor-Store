import pytest
from rest_framework.test import APIClient

from apps.accounts.models import User

PASSWORD = "Kathmandu#2082"


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def make_user(db):
    def _make(role="customer", email=None):
        email = email or f"{role}@example.com"
        if role == "admin":
            return User.objects.create_superuser(email=email, password=PASSWORD)
        return User.objects.create_user(email=email, password=PASSWORD, role=role)

    return _make


@pytest.fixture
def auth_client(make_user):
    """APIClient logged in (JWT) as a user of the given role."""

    def _auth(role):
        user = make_user(role)
        c = APIClient()
        res = c.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        return c

    return _auth

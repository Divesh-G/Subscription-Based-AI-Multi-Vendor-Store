"""Role guards: each check endpoint allows its own role and returns 403 for the others."""
import pytest

pytestmark = pytest.mark.django_db

ROLES = ["admin", "vendor", "customer"]


@pytest.mark.parametrize("endpoint_role", ROLES)
@pytest.mark.parametrize("user_role", ROLES)
def test_role_guard(auth_client, endpoint_role, user_role):
    res = auth_client(user_role).get(f"/api/auth/check/{endpoint_role}/")
    expected = 200 if endpoint_role == user_role else 403
    assert res.status_code == expected


@pytest.mark.parametrize("endpoint_role", ROLES)
def test_role_guard_anonymous_is_401(client, endpoint_role):
    assert client.get(f"/api/auth/check/{endpoint_role}/").status_code == 401

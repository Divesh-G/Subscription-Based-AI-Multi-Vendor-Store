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

    def _auth(role, user=None):
        user = user or make_user(role)
        c = APIClient()
        res = c.post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        return c

    return _auth


@pytest.fixture(autouse=True)
def fast_passwords(settings):
    """Tests only: a fast hasher. The real one is slow on purpose (PBKDF2), which made each test user cost ~1 s."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture(autouse=True)
def tmp_media(settings, tmp_path):
    """Uploaded files go to a temporary folder, never into the project."""
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.PRIVATE_MEDIA_ROOT = tmp_path / "private_media"


@pytest.fixture(autouse=True)
def fresh_search_index():
    """Each test starts without a cached search index (the cache lives in the process)."""
    from apps.search import services
    services._INDEX = None
    yield
    services._INDEX = None


@pytest.fixture(autouse=True)
def fresh_recommender():
    """The recommender model is cached in the process; start each test without it."""
    from apps.recommend import services
    services.reset()
    yield
    services.reset()


@pytest.fixture(autouse=True)
def fresh_classifier():
    """The Naive Bayes counts are cached in the process; start each test without them."""
    from apps.classify import services
    services.reset()
    yield
    services.reset()

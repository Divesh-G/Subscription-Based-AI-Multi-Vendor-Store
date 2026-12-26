"""seed_demo makes consistent data (the rules the app enforces still hold) and --reset removes only demo data."""
import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.models import User
from apps.catalog.models import Product
from apps.classify.models import ClassifierFlag
from apps.orders.models import Order
from apps.recommend.models import Interaction
from apps.reviews.models import Review
from apps.seed.build import DOMAIN
from apps.vendors.models import Vendor

pytestmark = pytest.mark.django_db


@pytest.fixture
def seeded():
    out = io.StringIO()
    call_command("seed_demo", "--small", stdout=out)
    return out.getvalue()


def test_small_demo_is_complete_and_consistent(seeded):
    """One seed, every check: parts present, app rules hold, evaluations run."""
    assert "Done:" in seeded
    assert Vendor.objects.filter(status="active").count() >= 10
    assert Vendor.objects.filter(status="pending").count() == 3
    assert Product.objects.filter(status="active").count() > 100
    assert set(Interaction.objects.values_list("kind", flat=True).distinct()) == {"view", "cart", "order", "rating"}
    assert Product.objects.filter(group__isnull=False).count() > 5        # phones grouped across shops
    active = Vendor.objects.filter(status="active")
    assert active.filter(trust_score__isnull=False).count() == active.count()

    for r in Review.objects.select_related("order_item__order__checkout")[:300]:   # verified buyers only
        assert r.order_item.order.status == "delivered"
        assert r.order_item.order.checkout.user_id == r.user_id
        assert r.created_at >= r.order_item.order.delivered_at
    for o in Order.objects.all()[:500]:                                             # status steps in order
        if o.packed_at:
            assert o.packed_at >= o.placed_at
        if o.delivered_at:
            assert o.status == "delivered" and o.shipped_at <= o.delivered_at
        if o.status == "cancelled":
            assert o.cancelled_at and o.cancelled_by in ("customer", "vendor") and not o.delivered_at

    p = Product.objects.filter(rating_count__gt=0).first()                          # averages match reviews
    ratings = list(Review.objects.filter(product=p, is_hidden=False).values_list("rating", flat=True))
    assert p.rating_count == len(ratings) and float(p.rating_avg) == pytest.approx(sum(ratings) / len(ratings), abs=0.01)

    caught = Product.objects.filter(status="flagged").count()                       # injected mistakes checked
    assert caught >= 1 and ClassifierFlag.objects.filter(status="open").count() >= caught

    from apps.evaluation import runners
    assert runners.run_all(save=True) == {}
    values = {h["label"]: h["value"] for h in runners.headlines()}
    assert all(v is not None for v in values.values()), values


def test_same_seed_same_data():
    call_command("seed_demo", "--small", "--seed", "5", stdout=io.StringIO())
    first = list(Product.objects.order_by("id").values_list("title", "price"))
    call_command("seed_demo", "--small", "--seed", "5", "--reset", stdout=io.StringIO())
    assert list(Product.objects.order_by("id").values_list("title", "price")) == first


def test_refuses_twice_and_reset_keeps_other_data(seeded, make_user):
    me = make_user("customer", email="real@example.com")
    with pytest.raises(CommandError):
        call_command("seed_demo", "--small", stdout=io.StringIO())
    from apps.seed.build import reset
    reset(log=lambda *a: None)
    assert not User.objects.filter(email__endswith="@" + DOMAIN).exists()
    assert not Product.objects.exists() and not Order.objects.exists()
    assert User.objects.filter(pk=me.pk).exists()

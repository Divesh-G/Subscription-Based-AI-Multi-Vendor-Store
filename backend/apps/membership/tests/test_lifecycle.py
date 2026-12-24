"""Pure rules: lifecycle.py and coupons.py. No database."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from apps.membership import lifecycle as lc
from apps.orders import coupons

NOW = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc)
DAY = timedelta(days=1)


@pytest.mark.parametrize("status, end, member", [
    ("trial", NOW + DAY, True), ("active", NOW + DAY, True), ("cancelled", NOW + DAY, True),
    ("active", NOW, False), ("active", NOW - DAY, False), ("expired", NOW + DAY, False), ("trial", None, False),
])
def test_is_member(status, end, member):
    assert lc.is_member(status, end, NOW) is member


def test_paying_adds_on_top_of_time_left():
    assert lc.extend(NOW + 3 * DAY, NOW, 30) == NOW + 33 * DAY  # 3 trial days are not lost


def test_paying_after_expiry_starts_today():
    assert lc.extend(NOW - 10 * DAY, NOW, 30) == NOW + 30 * DAY
    assert lc.extend(None, NOW, 365) == NOW + 365 * DAY


def test_trial_once_and_only_for_non_members():
    assert lc.can_start_trial(False, "", None, NOW, 7)
    assert not lc.can_start_trial(True, "expired", NOW - DAY, NOW, 7)       # already used
    assert not lc.can_start_trial(False, "active", NOW + DAY, NOW, 7)       # already a member
    assert not lc.can_start_trial(False, "", None, NOW, 0)                  # plan without trial


def test_due_to_expire():
    assert lc.is_due_to_expire("cancelled", NOW - DAY, NOW)
    assert not lc.is_due_to_expire("active", NOW + DAY, NOW)
    assert not lc.is_due_to_expire("expired", NOW - DAY, NOW)


@pytest.mark.parametrize("end, days", [(NOW + timedelta(hours=3), 1), (NOW + 7 * DAY, 7), (NOW - DAY, 0), (None, 0)])
def test_days_left_rounds_up(end, days):
    assert lc.days_left(end, NOW) == days


# ---------- coupons ----------

@pytest.mark.parametrize("kind, value, subtotal, cap, expected", [
    ("percent", "10", "8030", None, "803.00"),
    ("percent", "10", "8030", "500", "500.00"),      # capped
    ("percent", "15", "99.99", None, "14.99"),       # rounded down to the paisa
    ("flat", "200", "8030", None, "200.00"),
    ("flat", "200", "150", None, "150.00"),          # never more than the subtotal
    ("percent", "10", "0", None, "0.00"),
])
def test_discount_for(kind, value, subtotal, cap, expected):
    d = coupons.discount_for(kind, Decimal(value), Decimal(subtotal), Decimal(cap) if cap else None)
    assert d == Decimal(expected)


def test_split_is_proportional_and_adds_up():
    shares = coupons.split(Decimal("803.00"), [Decimal("6250"), Decimal("1780")])
    assert shares == [Decimal("625.00"), Decimal("178.00")]
    shares = coupons.split(Decimal("100.00"), [Decimal("1"), Decimal("1"), Decimal("1")])
    assert sum(shares) == Decimal("100.00") and max(shares) - min(shares) == Decimal("0.01")


def test_split_of_nothing():
    assert coupons.split(Decimal("0"), [Decimal("5"), Decimal("7")]) == [Decimal("0.00"), Decimal("0.00")]

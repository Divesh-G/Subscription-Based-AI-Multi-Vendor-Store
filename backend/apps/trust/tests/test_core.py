"""Algorithm 2 core, no database."""
import pytest

from apps.trust import core

WEIGHTS = {"rating": 0.40, "ontime": 0.30, "noncancel": 0.15, "response": 0.15}
MARKET = {"rating_mean": 4.0, "ontime": 0.9, "noncancel": 0.95, "response": 0.5}


def stats(**kw):
    base = {"ratings_sum": 0, "ratings_n": 0, "orders": 0, "vendor_cancelled": 0, "delivered": 0, "ontime": 0, "reply_minutes": []}
    base.update(kw)
    return base


def test_one_five_star_review_does_not_beat_a_hundred_at_4_8():
    one = core.bayesian_rating(5, 1, 4.0, 10)
    many = core.bayesian_rating(480, 100, 4.0, 10)
    assert round(one, 3) == 4.091 and round(many, 3) == 4.727
    a = core.compute(stats(ratings_sum=5, ratings_n=1, orders=50, delivered=50, ontime=50), MARKET, WEIGHTS)
    b = core.compute(stats(ratings_sum=480, ratings_n=100, orders=50, delivered=50, ontime=50), MARKET, WEIGHTS)
    assert b["score"] > a["score"]


def test_no_reviews_means_the_marketplace_mean():
    assert core.bayesian_rating(0, 0, 4.2, 10) == 4.2


@pytest.mark.parametrize("stars,scaled", [(1, 0.0), (3, 0.5), (5, 1.0), (0.5, 0.0)])
def test_scale_rating(stars, scaled):
    assert core.scale_rating(stars) == scaled


@pytest.mark.parametrize("score,band", [(100, "good"), (80, "good"), (79, "warn"), (60, "warn"), (59, "bad"), (0, "bad")])
def test_band_boundaries(score, band):
    assert core.band(score) == band


def test_median_and_response():
    assert core.median([]) is None
    assert core.median([30, 10, 20]) == 20
    assert core.median([10, 20, 30, 40]) == 25
    assert core.response_part(0, 60) == 1.0
    assert core.response_part(15, 60) == 0.75
    assert core.response_part(600, 60) == 0.0


def test_full_formula():
    s = stats(ratings_sum=45, ratings_n=10, orders=20, vendor_cancelled=1, delivered=18, ontime=18, reply_minutes=[6, 12, 30])
    r = core.compute(s, MARKET, WEIGHTS)
    rating = ((10 * 4.0 + 45) / 20 - 1) / 4      # 4.25 stars -> 0.8125
    expected = 100 * (0.40 * rating + 0.30 * 1.0 + 0.15 * (1 - 1 / 20) + 0.15 * (1 - 12 / 60))
    assert r["score"] == round(expected) == 89
    assert r["band"] == "good" and r["is_new"] is False
    c = r["components"]
    assert c["rating"]["shown"] == 4.25 and c["ontime"]["shown"] == 100.0
    assert c["noncancel"]["shown"] == 5.0 and c["response"]["shown"] == 12
    assert not any(part["from_market"] for part in c.values())


def test_new_shop_uses_marketplace_values():
    r = core.compute(stats(), MARKET, WEIGHTS)
    assert r["is_new"] is True
    assert all(part["from_market"] for part in r["components"].values())
    assert r["score"] == round(100 * (0.40 * 0.75 + 0.30 * 0.9 + 0.15 * 0.95 + 0.15 * 0.5))
    assert core.compute(stats(orders=4), MARKET, WEIGHTS)["is_new"] is True
    assert core.compute(stats(orders=5), MARKET, WEIGHTS)["is_new"] is False


def test_cancelling_and_slow_replies_lower_the_score():
    good = core.compute(stats(orders=20, delivered=20, ontime=20, reply_minutes=[5]), MARKET, WEIGHTS)["score"]
    cancels = core.compute(stats(orders=20, vendor_cancelled=10, delivered=10, ontime=10, reply_minutes=[5]), MARKET, WEIGHTS)["score"]
    slow = core.compute(stats(orders=20, delivered=20, ontime=20, reply_minutes=[120]), MARKET, WEIGHTS)["score"]
    late = core.compute(stats(orders=20, delivered=20, ontime=5, reply_minutes=[5]), MARKET, WEIGHTS)["score"]
    assert good > cancels and good > slow and good > late


def test_weights_come_from_the_caller():
    s = stats(orders=10, delivered=10, ontime=0, reply_minutes=[0])
    only_ontime = core.compute(s, MARKET, {"rating": 0, "ontime": 1, "noncancel": 0, "response": 0})
    assert only_ontime["score"] == 0

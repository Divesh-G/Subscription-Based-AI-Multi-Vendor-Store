"""Algorithm 4 core, no database."""
import pytest

from apps.compare import core
from apps.compare.evaluate import phone_template

T = phone_template()  # brand 30, model 30, ram 15, storage 15, battery 5
RULES = {"digits_must_match": True, "required_numbers_exact": True}
PHONE = {"brand": "Samsung", "model": "Galaxy A15", "ram": 8, "storage": 128, "battery": 5000}


def score(a, b, cos=1.0, **rules):
    return core.match_score(T, a, b, cos, **rules)


def test_identical_listings_score_at_least_095():
    s, parts, blocked = score(PHONE, dict(PHONE), cos=0.8)
    assert s >= 0.95 and blocked is None
    assert sum(p["weight"] for p in parts) == pytest.approx(1.0)  # 0.90 attributes + 0.10 title


def test_weights_are_normalised_to_090():
    _, parts, _ = score(PHONE, PHONE)
    attrs = [p for p in parts if p["key"] != "title"]
    assert sum(p["weight"] for p in attrs) == pytest.approx(0.90)
    assert {p["key"]: p["weight"] for p in attrs}["brand"] == pytest.approx(0.9 * 30 / 95, abs=1e-4)


def test_different_storage_lowers_score_and_is_a_different_product():
    other = {**PHONE, "storage": 256}
    plain, _, _ = score(PHONE, other)
    assert plain < score(PHONE, PHONE)[0]
    _, _, blocked = score(PHONE, other, **RULES)
    assert blocked == "Storage"
    assert core.decision(0.99, blocked=blocked) == "separate"


def test_number_and_text_similarity():
    assert core.number_similarity(128, 256) == 0.5
    assert core.number_similarity(0, 0) == 1.0
    assert core.number_similarity("x", 4) == 0.0
    assert core.text_similarity("Galaxy-A15", "galaxy a15") == 1.0
    assert core.text_similarity("Galaxy A15", "Galaxy A25") == pytest.approx(0.9)
    assert core.text_similarity("Galaxy A15", "Galaxy A25", digits_must_match=True) == 0.0
    assert core.text_similarity("", "x") == 0.0


def test_missing_field_scores_zero_for_that_field():
    no_ram = {k: v for k, v in PHONE.items() if k != "ram"}
    s, parts, blocked = score(PHONE, no_ram, cos=0.7, **RULES)
    assert {p["key"]: p["similarity"] for p in parts}["ram"] == 0.0
    assert blocked is None and 0.60 <= s < 0.85  # an admin decides


def test_decision_thresholds():
    assert core.decision(0.85) == "auto"
    assert core.decision(0.8499) == "borderline"
    assert core.decision(0.60) == "borderline"
    assert core.decision(0.5999) == "separate"


def test_only_categories_with_brand_or_model_take_part():
    assert core.takes_part(T)
    assert not core.takes_part([{"key": "material", "label": "M", "type": "text", "match_weight": 20}])


def offer(id_, price, trust, rating=4.5, days=3, fee=100, ram=8):
    return {"id": id_, "price": price, "trust": trust, "rating": rating, "days": days, "fee": fee, "ram": ram}


BALANCED = {"price": 0.30, "trust": 0.25, "rating": 0.15, "delivery": 0.10, "fit": 0.20}


def test_low_trust_shop_is_never_best_pick():
    rows = core.best_pick([offer(1, 20000, 45, rating=5.0), offer(2, 30000, 70, rating=3.0)], {}, {"price": 1, "trust": 0, "rating": 0, "delivery": 0, "fit": 0})
    by = {r["id"]: r for r in rows}
    assert by[1]["score"] > by[2]["score"]       # cheaper scores higher on price ...
    assert by[1]["eligible"] is False and by[1]["labels"] == []
    assert "best" in by[2]["labels"]             # ... but is never the best pick


def test_scaling_and_labels():
    rows = core.best_pick([offer(1, 27200, 72, 4.2), offer(2, 28500, 91, 4.7), offer(3, 29900, 96, 4.8)], {}, BALANCED)
    by = {r["id"]: r for r in rows}
    assert by[1]["values"]["price"] == 1.0 and by[3]["values"]["price"] == 0.0
    assert by[2]["values"]["trust"] == 0.91 and by[2]["values"]["rating"] == pytest.approx(0.94)
    assert "cheapest" in by[1]["labels"] and "trusted" in by[3]["labels"]
    assert sum("best" in r["labels"] for r in rows) == 1
    assert rows[0]["labels"][0] == "best"


def test_feature_fit_counts_needs_met():
    o = offer(1, 25000, 80, ram=6)
    assert core.needs_met(o, {}) == 1.0
    assert core.needs_met(o, {"budget": 30000, "min_ram": 8}) == 0.5
    assert core.needs_met(o, {"budget": 20000}) == 0.0


def test_rank_mode_changes_the_winner():
    offers = lambda: [offer(1, 20000, 65, 4.0), offer(2, 26000, 98, 4.9)]  # noqa: E731
    cheap = core.best_pick(offers(), {}, {"price": 0.60, "trust": 0.10, "rating": 0.10, "delivery": 0.10, "fit": 0.10})
    trusted = core.best_pick(offers(), {}, {"price": 0.125, "trust": 0.50, "rating": 0.125, "delivery": 0.125, "fit": 0.125})
    assert cheap[0]["id"] == 1 and trusted[0]["id"] == 2


def test_unrated_offer_gets_the_mean_rating():
    rows = core.best_pick([offer(1, 100, 80, rating=None), offer(2, 100, 80, rating=4.0)], {}, BALANCED)
    assert {r["id"]: r["values"]["rating"] for r in rows}[1] == pytest.approx(0.8)


def test_reason_sentence():
    best, cheap = offer(2, 28500, 91, 4.7, fee=0), offer(1, 27200, 72, 4.2)
    text = core.reason(best, cheap, {"budget": 30000, "min_ram": 8}, plus=True)
    assert text == ("Rs. 1,300 more than the cheapest, but its Trust Score is 19 points higher, its rating is 0.5 higher "
                    "and delivery is free for Plus members. It meets both of your needs.")
    assert core.reason(cheap, cheap, {}).startswith("It is the cheapest offer from a trusted shop")
    assert "no best pick" in core.reason(None, None, {})


def test_alternatives_by_cosine_with_notes():
    target = {"id": 1, "specs": {"brand": "Samsung", "ram": 8, "storage": 128, "battery": 5000}, "price": 28500}
    others = [
        {"id": 2, "specs": {"brand": "Samsung", "ram": 8, "storage": 128, "battery": 6000}, "price": 30000},
        {"id": 3, "specs": {"brand": "Xiaomi", "ram": 4, "storage": 64, "battery": 5000}, "price": 18000},
    ]
    found = core.alternatives(target, others, ["ram", "storage", "battery"], k=2)
    assert [a["id"] for a in found] == [2, 3] and found[0]["similarity"] > found[1]["similarity"]
    assert found[0]["price_diff"] == 1500
    fields = [{"key": "storage", "label": "Storage", "unit": "GB"}, {"key": "battery", "label": "Battery", "unit": "mAh"}]
    assert core.differences(target["specs"], others[0]["specs"], fields) == ["Battery +1,000 mAh"]
    assert core.differences(target["specs"], others[1]["specs"], fields) == ["Storage -64 GB"]


def test_classify_pairs():
    m = core.classify_pairs([(0.9, True), (0.9, False), (0.5, True), (0.4, False)], 0.85)
    assert m == {"accuracy": 0.5, "precision": 0.5, "recall": 0.5, "tp": 1, "fp": 1, "fn": 1, "tn": 1}

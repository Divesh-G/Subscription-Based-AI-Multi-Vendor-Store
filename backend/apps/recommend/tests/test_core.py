"""Algorithm 1 core, no database."""
import math

import pytest

from apps.recommend import core
from apps.search.core import tokens

SIGNALS = {"view": 1, "cart": 3, "order": 5}

# Known 4 x 4 user-item matrix (users u1..u4, items A..D).
R = {
    "u1": {"A": 5, "B": 3},
    "u2": {"A": 4, "B": 0.0001, "C": 5},
    "u3": {"B": 2, "C": 4, "D": 1},
    "u4": {"A": 1, "D": 5},
}


def test_cosine_on_a_known_matrix():
    cols = core.item_vectors(R)
    # A = (5, 4, 0, 1), C = (0, 5, 4, 0): A.C = 20, |A| = sqrt(42), |C| = sqrt(41)
    assert core.cosine(cols["A"], cols["C"]) == pytest.approx(20 / (math.sqrt(42) * math.sqrt(41)))
    # A = (5, 4, 0, 1), D = (0, 0, 1, 5): A.D = 5, |D| = sqrt(26)
    assert core.cosine(cols["A"], cols["D"]) == pytest.approx(5 / (math.sqrt(42) * math.sqrt(26)))
    sims = core.item_similarities(R)
    assert sims["A"]["C"] == pytest.approx(core.cosine(cols["A"], cols["C"]))
    assert sims["C"]["A"] == sims["A"]["C"]  # symmetric
    assert "C" not in sims.get("D", {}) or sims["D"]["C"] == pytest.approx(core.cosine(cols["C"], cols["D"]))


def test_cosine_edge_cases():
    assert core.cosine({}, {"x": 1}) == 0.0
    assert core.cosine({"x": 2}, {"x": 7}) == pytest.approx(1.0)
    assert core.cosine({"x": 1}, {"y": 1}) == 0.0


def test_implicit_score_is_strongest_signal_plus_rating():
    rows = [("u", "p", "view", 0), ("u", "p", "cart", 0), ("u", "p", "order", 0), ("u", "p", "rating", 4),
            ("u", "q", "view", 0), ("u", "q", "view", 0), ("u", "r", "rating", 1)]
    s = core.implicit_scores(rows, SIGNALS, centre=3)
    assert s["u"] == {"p": 5 + 1, "q": 1, "r": -2}


def test_cf_score_formula():
    sims = {"A": {"C": 0.8, "D": 0.2}, "B": {"C": 0.4}}
    user = {"A": 5, "B": 2}
    # cf(C) = (0.8*5 + 0.4*2) / (0.8 + 0.4) = 4.0 ; cf(D) = 0.2*5 / 0.2 = 5.0
    assert core.cf_scores(user, sims) == pytest.approx({"C": 4.0, "D": 5.0})
    assert core.cf_scores(user, sims, candidates={"C"}) == pytest.approx({"C": 4.0})


def test_tfidf_formula_and_normalisation():
    docs = {1: "red phone", 2: "blue phone", 3: "red shoes"}
    v = core.tfidf_vectors(docs, tokens)
    n = 3
    idf_red = math.log((1 + n) / (1 + 2)) + 1
    idf_blue = math.log((1 + n) / (1 + 1)) + 1
    assert core.norm(v[1]) == pytest.approx(1.0)
    raw = {"red": 0.5 * idf_red, "phone": 0.5 * idf_red}  # "phone" also has df 2
    length = math.sqrt(sum(x * x for x in raw.values()))
    assert v[1]["red"] == pytest.approx(raw["red"] / length)
    assert v[2]["blue"] > v[2]["phone"]  # the rarer word weighs more
    assert idf_blue > idf_red
    assert core.dot(v[1], v[2]) > 0 and core.dot(v[2], v[3]) == 0


def test_stop_words_are_ignored():
    v = core.tfidf_vectors({1: "the phone", 2: "a phone"}, tokens)
    assert set(v[1]) == {"phone"}


def test_profile_ignores_disliked_items():
    vectors = {1: {"phone": 1.0}, 2: {"shoes": 1.0}}
    p = core.profile({1: 5, 2: -2}, vectors)
    assert p == {"phone": 1.0}


def test_blend_scales_both_parts():
    cf = {"a": 4.0, "b": 2.0}
    content = {"b": 0.5, "c": 0.25}
    s = core.blend(cf, content, alpha=0.6)
    assert s["a"] == pytest.approx(0.6 * 1.0)
    assert s["b"] == pytest.approx(0.6 * 0.5 + 0.4 * 1.0)
    assert s["c"] == pytest.approx(0.4 * 0.5)


def test_cold_start_uses_content_only():
    assert core.alpha_for(0) == 0.0
    assert core.alpha_for(4) == 0.0
    assert core.alpha_for(5) == 0.6
    s = core.blend({"a": 9.0}, {"b": 1.0}, core.alpha_for(2))
    assert s["a"] == 0.0 and s["b"] == 1.0


def test_top_excludes_and_breaks_ties():
    scores = {"a": 1.0, "b": 1.0, "c": 0.5, "d": 0.0}
    assert core.top(scores, 3, exclude={"c"}, tie={"b": 9}) == ["b", "a"]


def test_popularity():
    assert core.popularity({"u1": {"A": 5}, "u2": {"A": 1, "B": 3}}) == {"A": 6, "B": 3}


def test_metrics():
    assert core.precision_at_k([1, 2, 3, 4, 5], [2, 5, 9], 5) == pytest.approx(0.4)
    assert core.rmse([(4, 5), (2, 2)]) == pytest.approx(math.sqrt(0.5))
    assert core.rmse([]) is None
    assert core.predict_rating({"A": 5, "B": 1}, {"A": 0.9, "B": 0.1}, 3) == pytest.approx(4.6)
    assert core.predict_rating({"A": 5}, {}, 3.5) == 3.5

"""Algorithm 5 core: Naive Bayes on a known tiny corpus, smoothing, price statistics."""
import math

import pytest

from apps.classify import core

CORPUS = [
    (["samsung", "phone", "128gb"], "phones"), (["redmi", "phone", "android"], "phones"),
    (["iphone", "phone", "camera"], "phones"),
    (["cotton", "kurta", "women"], "clothing"), (["denim", "jeans", "men"], "clothing"),
]


def test_counts_and_prior():
    m = core.train(CORPUS)
    assert m["docs"] == 5 and m["doc_count"]["phones"] == 3
    assert math.exp(core.log_prior(m, "phones")) == pytest.approx(3 / 5)
    assert m["word_count"]["phones"]["phone"] == 3 and m["total"]["clothing"] == 6


def test_laplace_formula_by_hand():
    """P(phone | phones) = (3 + 1) / (9 + 1 * 13): 13 different words in the corpus."""
    m = core.train(CORPUS)
    assert len(m["vocab"]) == 13
    assert math.exp(core.log_likelihood(m, "phones", "phone")) == pytest.approx(4 / 22)


def test_word_unseen_in_a_class_is_smoothed_not_zero():
    m = core.train(CORPUS)
    p = math.exp(core.log_likelihood(m, "clothing", "phone"))   # 'phone' never appears in clothing
    assert p == pytest.approx(1 / (6 + 13)) and p > 0


def test_word_never_seen_at_all_is_ignored():
    m = core.train(CORPUS)
    assert core.log_scores(m, ["phone", "zzzz"]) == core.log_scores(m, ["phone"])
    assert core.predict(m, ["zzzz"])[0][0] == "phones"   # only the prior is left: phones has 3 of 5


def test_predict_ranks_and_sums_to_one():
    m = core.train(CORPUS)
    ranked = core.predict(m, ["cotton", "kurta"])
    assert ranked[0][0] == "clothing"
    assert sum(p for _, p in ranked) == pytest.approx(1.0)
    assert core.predict(m, ["samsung", "phone"])[0][0] == "phones"


def test_softmax_is_stable_for_very_negative_logs():
    probs = core.softmax({"a": -1000.0, "b": -1001.0})
    assert probs["a"] == pytest.approx(1 / (1 + math.exp(-1)))


def test_category_flag_rule():
    ranked = [("phones", 0.9), ("laptops", 0.07), ("clothing", 0.03)]
    assert core.category_flag("clothing", ranked) is True       # not in top 2, model is sure
    assert core.category_flag("laptops", ranked) is False       # second choice is fine
    unsure = [("phones", 0.5), ("laptops", 0.3), ("clothing", 0.2)]
    assert core.category_flag("clothing", unsure) is False      # model not sure enough
    assert core.category_flag("x", []) is False


def test_runner_up_needs_a_real_chance():
    ranked = [("phones", 0.998), ("clothing", 0.001), ("laptops", 0.001)]
    assert core.category_flag("clothing", ranked) is False                     # rule as first written
    assert core.category_flag("clothing", ranked, runner_up_min=0.10) is True  # 0.1% is not a real chance
    assert core.category_flag("phones", ranked, runner_up_min=0.10) is False


def test_words_drop_stop_words_and_single_letters():
    assert core.words("The Phone X, with 8 GB", "and a case") == ["phone", "gb", "case"]


def test_price_stats_and_z():
    prices = [1000, 1000, 10000, 10000]
    n, mean, std = core.log_price_stats(prices)
    assert n == 4 and mean == pytest.approx(math.log(math.sqrt(1000 * 10000)))
    assert std == pytest.approx(math.log(10) / 2)
    assert core.z_score(10000, mean, std) == pytest.approx(1.0)
    assert core.z_score(5, mean, 0) == 0.0


def test_sums_give_the_same_stats():
    prices = [500, 800, 1200, 3000]
    logs = [math.log(p) for p in prices]
    assert core.stats_from_sums(4, sum(logs), sum(x * x for x in logs)) == pytest.approx(core.log_price_stats(prices))


def test_outlier_flag_and_usual_range():
    n, mean, std = core.log_price_stats([20000, 25000, 28000, 30000, 35000, 40000])
    assert core.price_flag(core.z_score(90, mean, std)) is True
    assert core.price_flag(core.z_score(29000, mean, std)) is False
    low, high = core.usual_range(mean, std, 2)
    assert low < 20000 and high > 40000


def test_nice_rounding():
    assert core.nice(14873) == 15000 and core.nice(487) == 490 and core.nice(7.4) == 7


def test_split_is_reproducible():
    a = core.split(range(10), 0.2, seed=1)
    assert a == core.split(range(10), 0.2, seed=1)
    assert len(a[0]) == 8 and sorted(a[0] + a[1]) == list(range(10))


def test_confusion_and_precision_recall():
    pairs = [("a", "a"), ("a", "b"), ("b", "b")]
    assert core.accuracy(pairs) == pytest.approx(2 / 3)
    assert core.confusion(pairs, ["a", "b"]) == [[1, 1], [0, 1]]
    assert core.precision_recall([(True, True), (False, True), (True, False), (False, False)]) == (0.5, 0.5)
    assert core.precision_recall([]) == (0.0, 0.0)

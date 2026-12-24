"""Algorithm 3 core, no database."""
import random

import pytest

from apps.search import core
from apps.search.evaluate import make_typo

WEIGHTS = {"title": 4, "brand": 3, "category": 2, "description": 1}


@pytest.mark.parametrize("a,b,d", [
    ("samsng", "samsung", 1), ("kitten", "sitting", 3), ("", "abc", 3), ("abc", "", 3),
    ("same", "same", 0), ("flaw", "lawn", 2), ("jutta", "jutt", 1), ("phone", "fone", 2),
])
def test_levenshtein(a, b, d):
    assert core.levenshtein(a, b) == d
    assert core.levenshtein(b, a) == d


def test_levenshtein_stops_early_above_the_limit():
    assert core.levenshtein("kitten", "sitting", max_dist=1) == 2
    assert core.levenshtein("a", "abcdef", max_dist=2) == 3
    assert core.levenshtein("samsng", "samsung", max_dist=1) == 1


def test_normalise_and_tokens():
    assert core.normalise("  Samsung   GALAXY ") == "samsung galaxy"
    assert core.tokens("Phone X, 8 GB RAM") == ["phone", "x", "8", "gb", "ram"]
    assert core.tokens("जुत्ता shoes") == ["जुत्ता", "shoes"]


def test_max_distance_is_1_for_short_words_and_2_for_long():
    assert core.max_distance("fon") == 1
    assert core.max_distance("fone") == 1
    assert core.max_distance("phonee") == 2


def test_correct_token_picks_the_nearest_word():
    vocab = {"samsung": 3, "phone": 10, "shoes": 4}
    assert core.correct_token("samsng", vocab) == "samsung"
    assert core.correct_token("phome", vocab) == "phone"
    assert core.correct_token("samsung", vocab) is None  # already a word
    assert core.correct_token("zzzzzz", vocab) is None   # nothing close enough


def test_short_words_allow_one_edit_only():
    vocab = {"bag": 5}
    assert core.correct_token("bog", vocab) == "bag"
    assert core.correct_token("bxx", vocab) is None


def test_ties_go_to_the_more_common_word_then_alphabetical():
    assert core.correct_token("cap", {"cup": 2, "cat": 9}) == "cat"
    assert core.correct_token("cap", {"cup": 5, "cat": 5}) == "cat"
    assert core.correct_token("cap", {"cup": 9, "cat": 5}) == "cup"


def test_numbers_are_never_corrected():
    assert core.correct_token("128gb", {"256gb": 3}) is None
    assert core.correct_token("8", {"6": 3}) is None


def test_understand_corrects_and_reports():
    plan = core.understand("Samsng  Phone", {"samsung": 2, "phone": 5}, {})
    assert plan["corrected"] == "samsung phone"
    assert plan["changes"] == [("samsng", "samsung")]
    assert plan["groups"] == [{"samsung"}, {"phone"}]


def test_understand_exact_keeps_the_words_as_typed():
    plan = core.understand("samsng", {"samsung": 2}, {}, exact=True)
    assert plan["corrected"] is None and plan["groups"] == [{"samsng"}]


def test_synonyms_and_known_words_and_prefixes_are_not_corrected():
    synonyms = {"jutta": {"shoes"}, "shoes": {"jutta"}}
    vocab = {"shoes": 3, "jute": 1, "samsung": 2}
    plan = core.understand("jutta", vocab, synonyms)
    assert plan["corrected"] is None and plan["groups"] == [{"jutta", "shoes"}]
    assert core.understand("jutt", vocab, {}, known={"jutt"})["corrected"] is None
    assert core.understand("sams", vocab, {})["corrected"] is None


def test_score_uses_the_best_field_per_word_and_needs_every_word():
    fields = {"title": {"galaxy", "phone"}, "brand": {"samsung"}, "category": {"mobile"}, "description": {"camera"}}
    assert core.score(fields, [{"samsung"}], WEIGHTS) == 3
    assert core.score(fields, [{"phone"}, {"camera"}], WEIGHTS) == 4 + 1
    assert core.score(fields, [{"phone"}, {"laptop"}], WEIGHTS) == 0
    assert core.score(fields, [{"laptop", "phone"}], WEIGHTS) == 4  # any word of a synonym group
    assert core.score(fields, [{"gal"}], WEIGHTS) == 4               # prefix while typing
    assert core.score(fields, [{"ga"}], WEIGHTS) == 0                # too short for a prefix


def test_title_beats_brand_beats_category_beats_description():
    groups = [{"tea"}]
    ranks = [core.score({f: {"tea"}}, groups, WEIGHTS) for f in ("title", "brand", "category", "description")]
    assert ranks == sorted(ranks, reverse=True) and len(set(ranks)) == 4


def test_hit_at_k():
    assert core.hit_at_k([5, 6, 7], [7], k=3) == 1
    assert core.hit_at_k([5, 6, 7], [7], k=2) == 0
    assert core.hit_at_k([], [1]) == 0


def test_make_typo_is_exactly_n_edits_away():
    rng = random.Random(1)
    for word in ("samsung", "shoes", "kettle", "pashmina"):
        for edits in (1, 2):
            typo = make_typo(word, rng, edits)
            assert typo != word and core.levenshtein(typo, word) == edits

import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.evaluation.models import EvalRun
from apps.search.tests.test_search_api import catalog  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db


def test_search_evaluation_beats_ilike_and_is_stored(catalog, settings):  # noqa: F811
    settings.SEARCH_EVAL_TYPO_QUERIES = 30
    out = io.StringIO()
    call_command("run_evaluations", "--only", "search", stdout=out)
    run = EvalRun.objects.get(algorithm="search")
    m = run.metrics
    assert m["queries"] == 30
    assert m["hit_rate_at_10"] > m["baseline_ilike_hit_rate_at_10"]
    assert run.params["products"] == 5 and "hit_rate_at_10=" in out.getvalue()


def test_no_save_and_empty_catalog(db):
    with pytest.raises(CommandError, match="No public products"):
        call_command("run_evaluations", "--only", "search", "--no-save", stdout=io.StringIO())
    assert EvalRun.objects.count() == 0

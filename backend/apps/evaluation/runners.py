"""One runner per algorithm. Each returns (metrics, params); run() stores them as an EvalRun.
Steps 11 and 12 add compare and classify here."""
from .models import EvalRun


def search_runner():
    from apps.search.evaluate import run
    return run()


def recommend_runner():
    from apps.recommend.evaluate import run
    return run()


RUNNERS = {"search": search_runner, "recommend": recommend_runner}


def run(name, save=True):
    metrics, params = RUNNERS[name]()
    run = EvalRun(algorithm=name, metrics=metrics, params=params)
    if save:
        run.save()
    return run

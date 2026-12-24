"""One runner per algorithm. Each returns (metrics, params); run() stores them as an EvalRun.
Steps 9 to 12 add trust, recommend, compare and classify here."""
from .models import EvalRun


def search_runner():
    from apps.search.evaluate import run
    return run()


RUNNERS = {"search": search_runner}


def run(name, save=True):
    metrics, params = RUNNERS[name]()
    run = EvalRun(algorithm=name, metrics=metrics, params=params)
    if save:
        run.save()
    return run

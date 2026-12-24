"""python manage.py run_evaluations [--only search] [--no-save]"""
from django.core.management.base import BaseCommand, CommandError

from apps.evaluation import runners


class Command(BaseCommand):
    help = "Measure the algorithms and store the results as EvalRun rows."

    def add_arguments(self, parser):
        parser.add_argument("--only", choices=sorted(runners.RUNNERS), help="Run one algorithm")
        parser.add_argument("--no-save", action="store_true", help="Print the numbers, store nothing")

    def handle(self, *args, **opts):
        for name in [opts["only"]] if opts["only"] else sorted(runners.RUNNERS):
            try:
                run = runners.run(name, save=not opts["no_save"])
            except ValueError as e:
                raise CommandError(f"{name}: {e}")
            self.stdout.write(f"{name}: " + ", ".join(f"{k}={v}" for k, v in run.metrics.items()))

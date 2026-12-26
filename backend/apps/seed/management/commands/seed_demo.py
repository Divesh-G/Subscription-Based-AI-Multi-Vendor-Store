"""python manage.py seed_demo [--small] [--seed 13] [--reset] [--evaluate]"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.seed import build


class Command(BaseCommand):
    help = "Create a realistic demo marketplace (shops, products, customers, orders, reviews) for demos and evaluation."

    def add_arguments(self, parser):
        parser.add_argument("--small", action="store_true", help="About a tenth of the size, for a quick try")
        parser.add_argument("--seed", type=int, default=13, help="Random seed: the same seed gives the same data")
        parser.add_argument("--reset", action="store_true", help="Remove the demo data first (only accounts @%s)" % build.DOMAIN)
        parser.add_argument("--evaluate", action="store_true", help="Run all evaluations afterwards and store the numbers")

    def handle(self, *args, **opts):
        from apps.accounts.models import User
        exists = User.objects.filter(email__endswith="@" + build.DOMAIN).exists()
        if opts["reset"]:
            with transaction.atomic():
                build.reset(log=self.stdout.write)
        elif exists:
            raise CommandError("Demo data is already there. Use --reset to make it again.")
        size = "small" if opts["small"] else "full"
        self.stdout.write(f"Seeding the {size} demo marketplace (seed {opts['seed']}) ...")
        with transaction.atomic():
            counts = build.Seeder(seed=opts["seed"], size=size, log=self.stdout.write).run()
        self.stdout.write(self.style.SUCCESS("Done: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))))
        self.stdout.write(f"Every demo account uses the password {build.PASSWORD!r}, e.g. a shop: "
                          f"{User.objects.filter(email__endswith='@' + build.DOMAIN, role='vendor', vendor__status='active').order_by('id').values_list('email', flat=True).first()}, "
                          f"a customer: {User.objects.filter(email__endswith='@' + build.DOMAIN, role='customer').order_by('id').values_list('email', flat=True).first()}")
        if opts["evaluate"]:
            from apps.evaluation import runners
            errors = runners.run_all(save=True)
            for h in runners.headlines():
                self.stdout.write(f"  {h['label']}: {h['value']} (vs {h['compare_with']} {h['compare_label']})")
            for name, message in errors.items():
                self.stdout.write(self.style.WARNING(f"  {name}: {message}"))

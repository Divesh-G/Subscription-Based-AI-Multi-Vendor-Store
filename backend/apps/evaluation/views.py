"""A1 admin overview: stats, what needs a decision, and the algorithm results."""
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsAdmin

from . import runners

DECISIONS_SHOWN = 8


def stats():
    from apps.membership.models import PlusMembership
    from apps.orders.models import Order
    from apps.vendors.models import Vendor
    now = timezone.now()
    start = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)
    live = [PlusMembership.Status.TRIAL, PlusMembership.Status.ACTIVE, PlusMembership.Status.CANCELLED]
    return {
        "vendors_waiting": Vendor.objects.filter(status=Vendor.Status.PENDING).count(),
        "active_vendors": Vendor.objects.filter(status=Vendor.Status.ACTIVE).count(),
        "orders_today": Order.objects.filter(placed_at__gte=start).count(),
        "plus_members": PlusMembership.objects.filter(status__in=live, current_period_end__gt=now).count(),
    }


def decisions():
    """Waiting vendors, borderline matches, flagged products and refunds to send, oldest first within each."""
    from apps.catalog.models import Product
    from apps.classify.models import ClassifierFlag
    from apps.classify.services import flag_text
    from apps.compare.models import MatchCandidate
    from apps.vendors.models import Vendor
    rows = [{"type": "vendor", "label": v.shop_name, "detail": "New shop application", "link": "/admin/vendors"}
            for v in Vendor.objects.filter(status=Vendor.Status.PENDING).order_by("id")[:DECISIONS_SHOWN]]
    rows += [{"type": "match", "label": m.product_a.title, "detail": f"Same as {m.product_b.title}? {round(100 * float(m.score))}%",
              "link": "/admin/matches"}
             for m in MatchCandidate.objects.filter(status=MatchCandidate.Status.BORDERLINE)
             .select_related("product_a", "product_b").order_by("created_at")[:DECISIONS_SHOWN]]
    flagged = (Product.objects.filter(status=Product.Status.FLAGGED).select_related("vendor")
               .prefetch_related("flags").order_by("updated_at")[:DECISIONS_SHOWN])
    for p in flagged:
        texts = [flag_text(f) for f in p.flags.all() if f.status == ClassifierFlag.Status.OPEN]
        rows.append({"type": "flag", "label": f"{p.title}, Rs. {p.price:,.0f}", "detail": "; ".join(texts),
                     "link": "/admin/flags"})
    from apps.orders import refunds
    rows += [{"type": "refund", "label": c.number, "detail": f"Rs. {c.refund_due:,.0f} to pay back by {c.get_payment_method_display()}",
              "link": "/admin/refunds"}
             for c in refunds.due()[:DECISIONS_SHOWN]]
    return rows


class AdminSummaryView(APIView):
    """GET admin/summary/: StatStrip numbers and the "Needs your decision" list."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response({"stats": stats(), "decisions": decisions()})


def results_payload(errors=None):
    runs = runners.latest()
    return {
        "headlines": runners.headlines(runs),
        "runs": [{"algorithm": a, "ran_at": r.ran_at, "metrics": r.metrics, "params": r.params}
                 for a, r in sorted(runs.items())],
        "algorithms": sorted(runners.RUNNERS),
        "errors": errors or {},
    }


class AlgorithmResultsView(APIView):
    """GET admin/algorithm-results/: the newest stored run of each algorithm and the headline numbers."""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(results_payload())


class RunEvaluationsView(APIView):
    """POST admin/algorithm-results/run/: run every evaluation now and store the results (EvalRun)."""

    permission_classes = [IsAdmin]

    def post(self, request):
        return Response(results_payload(runners.run_all(save=True)))

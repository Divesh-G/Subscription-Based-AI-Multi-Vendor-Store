"""Vendor application (V1), vendor area entry (V2) and admin approval (A2)."""
from django.db.models import Avg, Count, Sum
from django.utils import timezone
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category
from apps.common.permissions import IsAdmin, IsApprovedVendor, IsVendor
from apps.trust import services as trust_services

from . import plans, services
from .models import Vendor, VendorPlan
from .plan_views import VendorPlanSerializer as PlanSerializer
from .serializers import (
    AdminVendorDetailSerializer,
    AdminVendorListSerializer,
    MyShopSerializer,
    RejectSerializer,
    VendorApplySerializer,
)


class VendorApplyView(APIView):
    """GET vendors/apply/  : form options + the vendor's current application (or null).
    POST vendors/apply/ : submit (or re-submit after rejection). Becomes `pending`.
    """

    permission_classes = [IsVendor]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        shop = getattr(request.user, "vendor", None)
        return Response({
            "application": MyShopSerializer(shop, context={"request": request}).data if shop else None,
            "can_apply": services.can_apply(request.user),
            # optional vendor plans: the apply form shows a plan chooser only when this is true
            "plans_enabled": plans.enabled(),
            "plans": PlanSerializer(VendorPlan.objects.filter(is_active=True), many=True).data if plans.enabled() else [],
            "categories": [
                {"value": c.slug, "label": c.name}
                for c in Category.objects.filter(parent__isnull=True, is_active=True)
            ],
        })

    def post(self, request):
        if not services.can_apply(request.user):
            return Response(
                {"detail": "You already have an application that is waiting or approved."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        existing = getattr(request.user, "vendor", None)  # a rejected one gets reused
        serializer = VendorApplySerializer(existing, data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = None
        if plans.enabled():
            try:
                plan = plans.active_plan(request.data.get("plan"))
            except (plans.PlanError, ValueError, TypeError):
                return Response({"plan": ["Choose one of the plans on offer."]}, status=status.HTTP_400_BAD_REQUEST)
        shop = serializer.save(
            user=request.user, status=Vendor.Status.PENDING, reject_reason="",
            reviewed_at=None, reviewed_by=None,
        )
        if plan:
            plans.choose(shop, plan)
        return Response(MyShopSerializer(shop, context={"request": request}).data, status=status.HTTP_201_CREATED)


class VendorSummaryView(APIView):
    """GET vendor/summary/ : the vendor dashboard (V2). Only approved shops.

    sales_this_month = sum of order subtotals this calendar month, cancelled orders excluded.
    trust = the Trust Score and its parts (apps/trust), for the TrustSummary panel.
    """

    permission_classes = [IsApprovedVendor]
    LOW_STOCK = 5

    def get(self, request):
        from apps.catalog.models import Product
        from apps.orders.models import Order

        shop = request.user.vendor
        month_start = timezone.localdate().replace(day=1)
        orders = Order.objects.filter(vendor=shop)
        sales = orders.filter(placed_at__date__gte=month_start).exclude(status=Order.Status.CANCELLED)
        low = Product.objects.filter(vendor=shop, status=Product.Status.ACTIVE, stock__lte=self.LOW_STOCK).order_by("stock")[:5]
        return Response({
            "shop": MyShopSerializer(shop, context={"request": request}).data,
            "stats": {
                "sales_this_month": sales.aggregate(s=Sum("subtotal"))["s"] or 0,
                "orders_to_pack": orders.filter(status=Order.Status.PLACED).count(),
                "plus_to_pack": orders.filter(status=Order.Status.PLACED, checkout__is_plus=True).count(),
                "active_products": Product.objects.filter(vendor=shop, status=Product.Status.ACTIVE).count(),
            },
            "low_stock": [{"id": p.id, "title": p.title, "stock": p.stock} for p in low],
            "trust": trust_services.breakdown(shop),
            "plan": plans.summary(shop) if plans.enabled() else None,  # optional vendor plans
        })


class StorefrontView(APIView):
    """GET vendors/:slug/ : C11 public shop page (approved shops only). Products come from
    GET search/?vendor=:slug so the grid can sort and page like search."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        from apps.catalog.views import public_products
        from apps.reviews.models import Review

        # optional vendor plans: a shop whose plan is unpaid or ended is hidden like its products
        shops = Vendor.objects.filter(plans.selling_filter(prefix="")).select_related("main_category")
        shop = get_object_or_404(shops, slug=slug, status=Vendor.Status.ACTIVE)
        reviews = Review.objects.filter(vendor=shop, is_hidden=False).aggregate(avg=Avg("rating"), n=Count("id"))
        return Response({
            "shop_name": shop.shop_name, "slug": shop.slug, "about": shop.about,
            "category": shop.main_category.name, "category_slug": shop.main_category.slug,
            "logo": request.build_absolute_uri(shop.logo.url) if shop.logo else None,
            "approved_at": shop.approved_at,
            "product_count": public_products().filter(vendor=shop).count(),  # what customers can actually see
            "rating": {"average": round(reviews["avg"], 2) if reviews["avg"] else None, "count": reviews["n"]},
            "trust": trust_services.breakdown(shop),
        })


class AdminVendorListView(generics.ListAPIView):
    """GET admin/vendors/?status=pending|active|rejected : A2 table plus tab counts."""

    permission_classes = [IsAdmin]
    serializer_class = AdminVendorListSerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        return Vendor.objects.select_related("user", "main_category").order_by("applied_at")

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        rows = Vendor.objects.values("status").annotate(n=Count("id"))
        counts = {s: 0 for s in Vendor.Status.values}
        counts.update({r["status"]: r["n"] for r in rows})
        response.data["counts"] = counts
        return response


class AdminVendorDetailView(generics.RetrieveAPIView):
    """GET admin/vendors/:id/ : the application panel."""

    permission_classes = [IsAdmin]
    serializer_class = AdminVendorDetailSerializer
    queryset = Vendor.objects.select_related("user", "reviewed_by", "main_category")


class AdminVendorDocumentView(APIView):
    """GET admin/vendors/:id/document/ : download the private registration document."""

    permission_classes = [IsAdmin]

    def get(self, request, pk):
        shop = get_object_or_404(Vendor, pk=pk)
        if not shop.registration_doc:
            raise Http404("No document.")
        return FileResponse(shop.registration_doc.open("rb"), as_attachment=False,
                            filename=shop.registration_doc.name.rsplit("/", 1)[-1])


class AdminVendorDecisionView(APIView):
    """POST admin/vendors/:id/approve/ and admin/vendors/:id/reject/ {reason}."""

    permission_classes = [IsAdmin]
    parser_classes = [JSONParser, FormParser]
    decision = None  # "approve" or "reject", set in urls.py

    def post(self, request, pk):
        shop = get_object_or_404(Vendor.objects.select_related("user"), pk=pk)
        try:
            if self.decision == "approve":
                services.approve(shop, request.user)
            else:
                data = RejectSerializer(data=request.data)
                data.is_valid(raise_exception=True)
                services.reject(shop, request.user, data.validated_data["reason"])
        except services.TransitionError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(AdminVendorDetailSerializer(shop, context={"request": request}).data)

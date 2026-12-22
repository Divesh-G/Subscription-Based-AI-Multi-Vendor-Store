"""Vendor application (V1), vendor area entry (V2) and admin approval (A2)."""
from django.db.models import Count
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category
from apps.common.permissions import IsAdmin, IsApprovedVendor, IsVendor

from . import services
from .models import Vendor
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
        shop = serializer.save(
            user=request.user, status=Vendor.Status.PENDING, reject_reason="",
            reviewed_at=None, reviewed_by=None,
        )
        return Response(MyShopSerializer(shop, context={"request": request}).data, status=status.HTTP_201_CREATED)


class VendorSummaryView(APIView):
    """GET vendor/summary/ : entry point of the vendor area (V2). Only approved shops.

    Sales, orders and Trust Score are added in Steps 4 and 9.
    """

    permission_classes = [IsApprovedVendor]

    def get(self, request):
        return Response({"shop": MyShopSerializer(request.user.vendor, context={"request": request}).data})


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

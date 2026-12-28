"""V4 category suggestion and price check, admin flagged products (algorithm 5)."""
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category, Product
from apps.catalog.serializers import cover_url
from apps.common.params import record_id
from apps.common.permissions import IsAdmin, IsApprovedVendor

from . import services
from .models import ClassifierFlag


class ClassifyView(APIView):
    """POST vendor/classify/ {title, description?, category?, price?, product?}
    -> suggestions (category, confidence), whether the chosen category would be flagged, price check."""

    permission_classes = [IsApprovedVendor]

    def post(self, request):
        d = request.data
        title = str(d.get("title") or "").strip()
        category = None
        if d.get("category") not in (None, ""):  # optional, but if given it must be a real category id
            category = record_id(d.get("category"))
            if category is None or not Category.objects.filter(pk=category, is_active=True).exists():
                raise serializers.ValidationError({"category": "Unknown category."})
        own = record_id(d.get("product"))
        if own and not Product.objects.filter(pk=own, vendor=request.user.vendor).exists():
            own = None
        result = services.check(title, str(d.get("description") or ""), category,
                                services.to_decimal(d.get("price")), own)
        m = services.model()
        return Response({
            "enough_data": services.enough(m),
            "suggestions": services.suggestion_rows(result["ranked"]),
            "category_flag": result["category_flag"],
            "price": result["price"],
            "settings": {"min_confidence": services.settings.CLASSIFY_MIN_CONFIDENCE, "top_n": services.settings.CLASSIFY_TOP_N},
        })


class FlagSerializer(serializers.ModelSerializer):
    text = serializers.SerializerMethodField()
    decided_by = serializers.CharField(source="decided_by.email", default=None)

    class Meta:
        model = ClassifierFlag
        fields = ["id", "reason", "status", "detail", "text", "decided_by", "decided_at", "created_at"]

    def get_text(self, obj):
        return services.flag_text(obj)


class FlaggedProductSerializer(serializers.ModelSerializer):
    shop = serializers.CharField(source="vendor.shop_name")
    category_path = serializers.CharField(source="category.path")
    image = serializers.SerializerMethodField()
    flags = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ["id", "slug", "title", "price", "status", "shop", "category_path", "description", "image", "flags"]

    def get_image(self, obj):
        return cover_url(obj)

    def get_flags(self, obj):
        status = self.context["status"]
        return FlagSerializer([f for f in obj.flags.all() if f.status == status], many=True).data


class AdminFlagListView(generics.ListAPIView):
    """GET admin/flags/?status=open|dismissed|actioned (default open): products with such flags, and counts."""

    permission_classes = [IsAdmin]
    serializer_class = FlaggedProductSerializer

    def status(self):
        s = self.request.query_params.get("status", ClassifierFlag.Status.OPEN)
        return s if s in ClassifierFlag.Status.values else ClassifierFlag.Status.OPEN

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "status": self.status()}

    def get_queryset(self):
        return (Product.objects.filter(flags__status=self.status()).distinct()
                .select_related("vendor", "category__parent").prefetch_related("images", "flags__decided_by")
                .order_by("-updated_at", "-id"))

    def list(self, request, *args, **kwargs):
        res = super().list(request, *args, **kwargs)
        counts = ClassifierFlag.objects.aggregate(**{
            s: Count("product", distinct=True, filter=Q(status=s))
            for s in (ClassifierFlag.Status.OPEN, ClassifierFlag.Status.DISMISSED, ClassifierFlag.Status.ACTIONED)})
        res.data["counts"] = counts
        return res


class AdminFlagDecisionView(APIView):
    """POST admin/flags/:product_id/approve/ (publish it) or send-back/ (back to draft for the vendor)."""

    permission_classes = [IsAdmin]
    decision = None

    def post(self, request, pk):
        product = get_object_or_404(Product.objects.select_related("category", "vendor"), pk=pk)
        if product.status != Product.Status.FLAGGED:
            raise serializers.ValidationError({"status": "This product is not waiting for a decision."})
        if self.decision == "approve" and not product.images.exists():  # going live needs a photo, as when publishing
            raise serializers.ValidationError({"status": "This product has no photo. Send it back to the vendor instead."})
        (services.approve if self.decision == "approve" else services.send_back)(product, request.user)
        return Response({"id": product.pk, "status": product.status})

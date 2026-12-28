"""Catalog API: public browsing, vendor product management (V3, V4), admin categories and spec templates (A5)."""
from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q
from django.db.models import Max
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.params import number
from apps.common.permissions import IsAdmin, IsApprovedVendor
from apps.vendors import plans
from apps.vendors.models import Vendor
from apps.trust.badge import badge

from . import specs as spec_rules
from .models import Category, Product, ProductImage, SpecTemplate
from .serializers import (
    CategorySerializer,
    ProductCardSerializer,
    ProductDetailSerializer,
    ProductWriteSerializer,
    VendorProductSerializer,
    category_tree,
    check_image,
)

SORTS = {"new": "-created_at", "price_asc": "price", "price_desc": "-price"}


def public_products():
    """Products a customer may see: active listings from approved shops
    (and, only when the optional VENDOR_PLANS_ENABLED is on, shops with a paid plan)."""
    return (
        Product.objects.filter(plans.selling_filter(), status=Product.Status.ACTIVE, vendor__status=Vendor.Status.ACTIVE)
        .select_related("vendor", "category", "category__parent")
        .prefetch_related("images")
    )


# ---- public -------------------------------------------------------------------------

class CategoryTreeView(APIView):
    """GET categories/ : active categories as a two-level tree."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        cats = Category.objects.filter(is_active=True, parent__is_active=True) | Category.objects.filter(is_active=True, parent__isnull=True)
        return Response(category_tree(cats.select_related("parent", "spec_template").order_by("sort", "name")))


class CategoryTemplateView(APIView):
    """GET categories/:id/spec-template/ : fields a product in this category uses (own or inherited)."""

    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        category = get_object_or_404(Category, pk=pk, is_active=True)
        return Response({"category": category.pk, "path": category.path, "fields": category.template_fields()})


class ProductListView(generics.ListAPIView):
    """GET products/?category=&q=&min_price=&max_price=&vendor=&sort=new|price_asc|price_desc

    `q` is a plain text match for now; typo-tolerant search replaces it in Step 8.
    """

    permission_classes = [permissions.AllowAny]
    serializer_class = ProductCardSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = public_products()
        if p.get("category"):
            category = Category.objects.filter(slug=p["category"]).first()
            qs = qs.filter(category_id__in=category.subtree_ids()) if category else qs.none()
        if p.get("q"):
            qs = qs.filter(Q(title__icontains=p["q"]) | Q(description__icontains=p["q"]))
        for param, lookup in (("min_price", "price__gte"), ("max_price", "price__lte")):
            value = number(p, param)  # 400 for "abc", "nan", "inf"
            if value is not None:
                qs = qs.filter(**{lookup: value})
        if p.get("vendor"):
            qs = qs.filter(vendor__slug=p["vendor"])
        return qs.order_by(SORTS.get(p.get("sort"), "-created_at"), "-id")


class ProductDetailView(generics.RetrieveAPIView):
    """GET products/:slug/"""

    permission_classes = [permissions.AllowAny]
    serializer_class = ProductDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return public_products().prefetch_related("variants")

    def retrieve(self, request, *args, **kwargs):
        """Also records a view for logged-in customers (recommender signal)."""
        response = super().retrieve(request, *args, **kwargs)
        if request.user.is_authenticated:
            from apps.recommend.services import record_view
            record_view(request.user, self.get_object())
        return response


class HomeView(APIView):
    """GET home/ : data for the C1 home page shell.

    Recommendations (Step 10), trending (Step 4+) and Trust Scores (Step 9) are added later.
    """

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        products = public_products()
        shops = (
            Vendor.objects.filter(plans.selling_filter(prefix=""), status=Vendor.Status.ACTIVE)
            .annotate(live=Count("products", filter=Q(products__status=Product.Status.ACTIVE)))
            .filter(live__gt=0).select_related("main_category").order_by("-approved_at")[:4]
        )
        return Response({
            "categories": category_tree(Category.objects.filter(is_active=True, parent__isnull=True)),
            "new_products": ProductCardSerializer(products[:8], many=True).data,
            "shops": [{
                "shop_name": s.shop_name, "slug": s.slug, "about": s.about, "trust": badge(s),
                "category": s.main_category.name, "product_count": s.live,
                "thumbs": [p["image"] for p in ProductCardSerializer(products.filter(vendor=s)[:3], many=True).data],
            } for s in shops],
        })


# ---- vendor (V3, V4) -----------------------------------------------------------------

class VendorProductMixin:
    permission_classes = [IsApprovedVendor]

    def get_queryset(self):
        return (
            Product.objects.filter(vendor=self.request.user.vendor)
            .select_related("category", "category__parent").prefetch_related("images", "variants", "flags")
        )


class VendorProductListView(VendorProductMixin, generics.ListCreateAPIView):
    """GET vendor/products/?status=&q= (with counts per status) · POST vendor/products/"""

    def get_serializer_class(self):
        return ProductWriteSerializer if self.request.method == "POST" else VendorProductSerializer

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "vendor": self.request.user.vendor}

    def filter_queryset(self, qs):
        p = self.request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("q"):
            qs = qs.filter(title__icontains=p["q"])
        return qs

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        rows = Product.objects.filter(vendor=request.user.vendor).values("status").annotate(n=Count("id"))
        counts = {s: 0 for s in Product.Status.values}
        counts.update({r["status"]: r["n"] for r in rows})
        counts["all"] = sum(counts.values())
        response.data["counts"] = counts
        return response


class VendorProductDetailView(VendorProductMixin, generics.RetrieveUpdateDestroyAPIView):
    """GET / PATCH / DELETE vendor/products/:id/ (own products only; others give 404)."""

    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_serializer_class(self):
        return ProductWriteSerializer if self.request.method == "PATCH" else VendorProductSerializer


class VendorProductImagesView(VendorProductMixin, APIView):
    """POST vendor/products/:id/images/ (multipart, field `images`, one or more files)."""

    parser_classes = [MultiPartParser]

    @transaction.atomic
    def post(self, request, pk):
        product = get_object_or_404(self.get_queryset().select_for_update(of=("self",)), pk=pk)
        files = request.FILES.getlist("images")
        if not files:
            return Response({"images": ["Choose at least one photo."]}, status=status.HTTP_400_BAD_REQUEST)
        room = settings.PRODUCT_MAX_IMAGES - product.images.count()
        if len(files) > room:
            return Response(
                {"images": [f"A product can have up to {settings.PRODUCT_MAX_IMAGES} photos ({max(room, 0)} more allowed)."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            for f in files:
                check_image(f)
        except serializers.ValidationError as exc:
            return Response({"images": exc.detail}, status=status.HTTP_400_BAD_REQUEST)
        start = (product.images.aggregate(m=Max("sort"))["m"] or 0) + 1
        for i, f in enumerate(files):
            ProductImage.objects.create(product=product, image=f, sort=start + i)
        fresh = self.get_queryset().get(pk=product.pk)  # reload so the response lists the new photos
        return Response(VendorProductSerializer(fresh).data, status=status.HTTP_201_CREATED)


class VendorProductImageDeleteView(VendorProductMixin, APIView):
    """DELETE vendor/products/:id/images/:image_id/ . A published product, or one held for a check, keeps at least one photo."""

    def delete(self, request, pk, image_id):
        product = get_object_or_404(self.get_queryset(), pk=pk)
        image = get_object_or_404(product.images, pk=image_id)
        if product.status in (Product.Status.ACTIVE, Product.Status.FLAGGED) and product.images.count() == 1:
            # a held product can be approved straight to live, so it must keep a photo too
            return Response({"detail": "A published product needs at least one photo. Unpublish it first."},
                            status=status.HTTP_400_BAD_REQUEST)
        image.image.delete(save=False)
        image.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---- admin (A5) ----------------------------------------------------------------------

class AdminCategoryListView(APIView):
    """GET admin/categories/ (tree incl. inactive) · POST admin/categories/"""

    permission_classes = [IsAdmin]

    def get(self, request):
        return Response(category_tree(Category.objects.select_related("parent", "spec_template").order_by("sort", "name")))

    def post(self, request):
        serializer = CategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class AdminCategoryDetailView(generics.UpdateAPIView):
    """PATCH admin/categories/:id/"""

    permission_classes = [IsAdmin]
    serializer_class = CategorySerializer
    queryset = Category.objects.all()
    http_method_names = ["patch", "options"]


class AdminSpecTemplateView(APIView):
    """GET / PUT admin/categories/:id/spec-template/  body: {"fields": [...]} (format in specs.py)."""

    permission_classes = [IsAdmin]

    def get(self, request, pk):
        category = get_object_or_404(Category, pk=pk)
        own = SpecTemplate.objects.filter(category=category).first()
        return Response({
            "category": category.pk, "path": category.path,
            "fields": own.fields if own else [],
            "inherited": [] if own else category.template_fields(),
        })

    def put(self, request, pk):
        category = get_object_or_404(Category, pk=pk)
        fields, errors = spec_rules.validate_template(request.data.get("fields"))
        if errors:
            return Response({"fields": errors}, status=status.HTTP_400_BAD_REQUEST)
        SpecTemplate.objects.update_or_create(category=category, defaults={"fields": fields, "updated_by": request.user})
        return Response({"category": category.pk, "path": category.path, "fields": fields, "inherited": []})

"""Serializers for categories, spec templates and products."""
import os

from django.conf import settings
from django.db import transaction
from PIL import Image
from rest_framework import serializers

from . import specs as spec_rules
from .models import Category, Product, ProductImage, Variant

IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp"}


def category_tree(categories):
    """Nest a flat list of categories: [{..., children: [...]}, ...] (two levels)."""
    nodes = {c.pk: {
        "id": c.pk, "name": c.name, "name_np": c.name_np, "slug": c.slug, "sort": c.sort,
        "is_active": c.is_active, "parent": c.parent_id, "path": c.path,
        "has_template": hasattr(c, "spec_template"), "children": [],
    } for c in categories}
    roots = []
    for node in nodes.values():
        parent = nodes.get(node["parent"])
        (parent["children"] if parent else roots).append(node)
    return roots


class CategorySerializer(serializers.ModelSerializer):
    """Admin create/edit of a category. Only two levels: a parent must be top-level."""

    class Meta:
        model = Category
        fields = ["id", "name", "name_np", "slug", "parent", "sort", "is_active", "path"]
        read_only_fields = ["id", "slug", "path"]

    def validate_parent(self, parent):
        if parent and parent.parent_id:
            raise serializers.ValidationError("Categories have two levels; choose a top-level parent.")
        if parent and self.instance and parent.pk == self.instance.pk:
            raise serializers.ValidationError("A category cannot be its own parent.")
        return parent


class ImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ["id", "url", "sort"]

    def get_url(self, obj):
        return obj.image.url


def cover_url(product):
    images = list(product.images.all())
    return images[0].image.url if images else None


class VendorBriefSerializer(serializers.Serializer):
    shop_name = serializers.CharField()
    slug = serializers.CharField()
    trust = serializers.SerializerMethodField()

    def get_trust(self, vendor):
        from apps.trust.badge import badge
        return badge(vendor)


class ProductCardSerializer(serializers.ModelSerializer):
    """A product in a grid or rail."""

    image = serializers.SerializerMethodField()
    vendor = VendorBriefSerializer(read_only=True)
    category = serializers.CharField(source="category.name")

    class Meta:
        model = Product
        fields = ["id", "slug", "title", "price", "mrp", "image", "vendor", "category", "rating_avg", "rating_count"]

    def get_image(self, obj):
        return cover_url(obj)


class ProductDetailSerializer(ProductCardSerializer):
    """C3 product page: labelled specs, variants grouped by field, all images."""

    category = serializers.SerializerMethodField()
    images = ImageSerializer(many=True, read_only=True)
    specs = serializers.SerializerMethodField()
    variants = serializers.SerializerMethodField()
    vendor_trust = serializers.SerializerMethodField()
    offers = serializers.SerializerMethodField()

    class Meta(ProductCardSerializer.Meta):
        fields = ProductCardSerializer.Meta.fields + ["description", "stock", "images", "specs", "variants", "vendor_trust", "offers"]

    def get_offers(self, obj):
        """C3 compare band: how many shops sell this item and the lowest price."""
        if not obj.group_id:
            return {"count": 1, "min_price": obj.price}
        from apps.catalog.views import public_products
        prices = list(public_products().filter(group_id=obj.group_id).values_list("price", flat=True))
        return {"count": len(prices), "min_price": min(prices) if prices else obj.price}

    def get_vendor_trust(self, obj):
        """C3 "Why this shop is trusted": the score and its parts."""
        from apps.trust.services import breakdown
        return breakdown(obj.vendor)

    def get_category(self, obj):
        c = obj.category
        return {"id": c.pk, "name": c.name, "slug": c.slug, "path": c.path,
                "parent": {"name": c.parent.name, "slug": c.parent.slug} if c.parent_id else None}

    def get_specs(self, obj):
        return spec_rules.labelled_specs(obj.category.template_fields(), obj.specs)

    def get_variants(self, obj):
        labels = {f["key"]: f["label"] for f in spec_rules.variant_fields(obj.category.template_fields())}
        groups = {}
        for v in obj.variants.all():
            groups.setdefault(v.key, {"key": v.key, "label": labels.get(v.key, v.key.title()), "values": []})
            groups[v.key]["values"].append(v.value)
        return list(groups.values())


class VendorProductSerializer(serializers.ModelSerializer):
    """The vendor's own product (V3 list, V4 edit form)."""

    category_path = serializers.CharField(source="category.path", read_only=True)
    images = ImageSerializer(many=True, read_only=True)
    variants = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    flags = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id", "slug", "title", "category", "category_path", "description", "price", "mrp", "stock",
            "status", "specs", "variants", "image", "images", "flags", "created_at", "updated_at",
        ]

    def get_flags(self, obj):
        """Why the product is held (flagged) or was sent back (draft): algorithm 5."""
        from apps.classify.services import vendor_flags
        return vendor_flags(obj)

    def get_variants(self, obj):
        return [{"key": v.key, "value": v.value} for v in obj.variants.all()]

    def get_image(self, obj):
        return cover_url(obj)


class ProductWriteSerializer(serializers.ModelSerializer):
    """Create or edit a product (V4). Specs and variants are checked against the
    category's spec template (specs.py). A product can be published (active)
    only when it has at least one photo.
    """

    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.filter(is_active=True))
    status = serializers.ChoiceField(choices=[Product.Status.DRAFT, Product.Status.ACTIVE], default=Product.Status.DRAFT)
    specs = serializers.JSONField(required=False)
    variants = serializers.ListField(child=serializers.DictField(), required=False, write_only=True)
    price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=1)
    mrp = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=1, required=False, allow_null=True)

    class Meta:
        model = Product
        fields = ["title", "category", "description", "price", "mrp", "stock", "status", "specs", "variants"]

    def validate_title(self, value):
        value = " ".join(value.split())
        if len(value) < 3:
            raise serializers.ValidationError("Title is too short.")
        return value

    def validate(self, attrs):
        product = self.instance
        category = attrs.get("category") or product.category
        template = category.template_fields()
        errors = {}

        if "specs" in attrs or "category" in attrs or product is None:
            raw = attrs.get("specs", product.specs if product else {})
            cleaned, spec_errors = spec_rules.validate_specs(template, raw)
            if spec_errors:
                errors["specs"] = spec_errors
            attrs["specs"] = cleaned

        if "variants" in attrs:
            cleaned, message = spec_rules.validate_variants(template, attrs["variants"])
            if message:
                errors["variants"] = message
            attrs["variants"] = cleaned

        price = attrs.get("price", product.price if product else None)
        mrp = attrs.get("mrp", product.mrp if product else None)
        if price is not None and mrp is not None and mrp < price:
            errors["mrp"] = "MRP cannot be lower than the selling price."

        if attrs.get("status") == Product.Status.ACTIVE:
            if product is None or not product.images.exists():
                errors["status"] = "Add at least one photo before publishing."
            elif product.status == Product.Status.DRAFT:  # draft -> live: the optional plan check (None while off)
                from apps.vendors.plans import publish_problem
                problem = publish_problem(product.vendor, product.pk)
                if problem:
                    errors["status"] = problem

        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        variants = validated_data.pop("variants", [])
        product = Product.objects.create(vendor=self.context["vendor"], **validated_data)
        self._set_variants(product, variants)
        from apps.classify.services import after_save as check
        from apps.compare.services import after_save
        check(product, None)       # Naive Bayes and price check (algorithm 5); may hold it as flagged
        after_save(product, None)  # offer matching (algorithm 4)
        return product

    @transaction.atomic
    def update(self, instance, validated_data):
        variants = validated_data.pop("variants", None)
        changed = [k for k, v in validated_data.items() if getattr(instance, k) != v]
        product = super().update(instance, validated_data)
        if variants is not None:
            self._set_variants(product, variants)
        from apps.classify.services import after_save as check
        from apps.compare.services import after_save
        check(product, changed)       # publishing a flagged product again re-runs the checks
        after_save(product, changed)  # re-match only if title, specs, category or status changed
        return product

    @staticmethod
    def _set_variants(product, variants):
        """Replace the product's variant rows."""
        product.variants.all().delete()
        Variant.objects.bulk_create(
            Variant(product=product, key=v["key"], value=v["value"], sort=i) for i, v in enumerate(variants)
        )

    def to_representation(self, instance):
        return VendorProductSerializer(instance, context=self.context).data


def check_image(file):
    """Raise ValidationError if the upload is not an accepted image or is too large."""
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in IMAGE_TYPES:
        raise serializers.ValidationError(f"{file.name}: allowed types are {', '.join(sorted(IMAGE_TYPES))}.")
    if file.size > settings.UPLOAD_MAX_MB * 1024 * 1024:
        raise serializers.ValidationError(f"{file.name}: must be under {settings.UPLOAD_MAX_MB} MB.")
    try:
        Image.open(file).verify()  # Pillow reads the header: is it really an image?
    except Exception:
        raise serializers.ValidationError(f"{file.name}: not a valid image.")
    finally:
        file.seek(0)
    return file

"""Serializers for the vendor application (V1) and admin review (A2)."""
import os

from django.conf import settings
from rest_framework import serializers

from apps.catalog.models import Category

from .models import Vendor

LOGO_TYPES = {".png", ".jpg", ".jpeg"}
DOC_TYPES = {".pdf", ".png", ".jpg", ".jpeg"}


def check_upload(file, allowed_ext):
    """Reject files that are too large or have a type we do not accept."""
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in allowed_ext:
        raise serializers.ValidationError(f"Allowed types: {', '.join(sorted(allowed_ext))}.")
    if file.size > settings.UPLOAD_MAX_MB * 1024 * 1024:
        raise serializers.ValidationError(f"File must be under {settings.UPLOAD_MAX_MB} MB.")
    return file


class VendorApplySerializer(serializers.ModelSerializer):
    """What a vendor submits on V1 (multipart form). main_category is a top-level category slug."""

    main_category = serializers.SlugRelatedField(
        slug_field="slug", queryset=Category.objects.filter(parent__isnull=True, is_active=True)
    )

    class Meta:
        model = Vendor
        fields = ["shop_name", "main_category", "about", "pan_no", "contact_mobile", "logo", "registration_doc"]
        extra_kwargs = {"registration_doc": {"required": True}}

    def validate_shop_name(self, value):
        value = " ".join(value.split())
        others = Vendor.objects.filter(shop_name__iexact=value)
        if self.instance:
            others = others.exclude(pk=self.instance.pk)
        if others.exists():
            raise serializers.ValidationError("Another shop already uses this name.")
        return value

    def validate_logo(self, value):
        return check_upload(value, LOGO_TYPES) if value else value

    def validate_registration_doc(self, value):
        return check_upload(value, DOC_TYPES)


class MyShopSerializer(serializers.ModelSerializer):
    """The vendor's own application, as shown back to them. No document URL."""

    main_category = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    main_category_label = serializers.CharField(source="main_category.name", read_only=True)
    has_document = serializers.SerializerMethodField()

    class Meta:
        model = Vendor
        fields = [
            "id", "shop_name", "slug", "main_category", "main_category_label", "about", "pan_no",
            "contact_mobile", "logo", "has_document", "status", "applied_at", "approved_at", "reject_reason",
        ]

    def get_has_document(self, obj):
        return bool(obj.registration_doc)


class AdminVendorListSerializer(serializers.ModelSerializer):
    """One row in the A2 table."""

    main_category_label = serializers.CharField(source="main_category.name", read_only=True)
    owner_name = serializers.CharField(source="user.name", read_only=True)

    class Meta:
        model = Vendor
        fields = ["id", "shop_name", "slug", "main_category_label", "owner_name", "status", "applied_at"]


class AdminVendorDetailSerializer(MyShopSerializer):
    """The A2 application panel: everything the admin needs to decide."""

    owner_name = serializers.CharField(source="user.name", read_only=True)
    owner_email = serializers.EmailField(source="user.email", read_only=True)
    owner_phone = serializers.CharField(source="user.phone", read_only=True)
    reviewed_by = serializers.EmailField(source="reviewed_by.email", read_only=True, default=None)

    class Meta(MyShopSerializer.Meta):
        fields = MyShopSerializer.Meta.fields + [
            "owner_name", "owner_email", "owner_phone", "reviewed_at", "reviewed_by",
        ]


class RejectSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=500, trim_whitespace=True)

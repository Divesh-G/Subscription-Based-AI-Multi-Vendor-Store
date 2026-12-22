from django.contrib import admin

from .models import Category, Product, ProductGroup, ProductImage, SpecTemplate, Variant


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["path", "slug", "sort", "is_active"]
    list_filter = ["is_active", "parent"]
    search_fields = ["name", "slug"]


@admin.register(SpecTemplate)
class SpecTemplateAdmin(admin.ModelAdmin):
    list_display = ["category", "updated_at", "updated_by"]


class ImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


class VariantInline(admin.TabularInline):
    model = Variant
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["title", "vendor", "category", "price", "stock", "status", "created_at"]
    list_filter = ["status", "category"]
    search_fields = ["title", "vendor__shop_name"]
    inlines = [VariantInline, ImageInline]


admin.site.register(ProductGroup)

from django.contrib import admin

from .models import Vendor


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ["shop_name", "user", "main_category", "status", "applied_at", "approved_at"]
    list_filter = ["status", "main_category"]
    search_fields = ["shop_name", "user__email", "pan_no"]
    readonly_fields = ["slug", "applied_at", "reviewed_at", "reviewed_by", "approved_at"]


# optional vendor plans (VENDOR_PLANS_ENABLED)
from .models import VendorPlan, VendorPlanPurchase, VendorSubscription  # noqa: E402


@admin.register(VendorPlan)
class VendorPlanAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "price", "period_days", "listing_limit", "is_active"]


@admin.register(VendorSubscription)
class VendorSubscriptionAdmin(admin.ModelAdmin):
    list_display = ["vendor", "plan", "status", "current_period_end"]
    list_filter = ["status"]


@admin.register(VendorPlanPurchase)
class VendorPlanPurchaseAdmin(admin.ModelAdmin):
    list_display = ["number", "vendor", "plan", "amount", "status", "paid_at"]
    list_filter = ["status"]

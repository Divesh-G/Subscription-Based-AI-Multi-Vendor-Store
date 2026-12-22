from django.contrib import admin

from .models import Vendor


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ["shop_name", "user", "main_category", "status", "applied_at", "approved_at"]
    list_filter = ["status", "main_category"]
    search_fields = ["shop_name", "user__email", "pan_no"]
    readonly_fields = ["slug", "applied_at", "reviewed_at", "reviewed_by", "approved_at"]

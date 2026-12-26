from django.contrib import admin

from .models import VendorTrust


@admin.register(VendorTrust)
class VendorTrustAdmin(admin.ModelAdmin):
    list_display = ("vendor", "day", "score", "band", "is_new")
    list_filter = ("band", "is_new")
    readonly_fields = ("vendor", "day", "score", "band", "is_new", "components", "stats", "computed_at")

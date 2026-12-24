from django.contrib import admin

from .models import PlusMembership, PlusPlan, PlusPurchase


@admin.register(PlusPlan)
class PlusPlanAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "price", "period_days", "trial_days", "is_active", "sort"]


@admin.register(PlusMembership)
class PlusMembershipAdmin(admin.ModelAdmin):
    list_display = ["user", "plan", "status", "current_period_end", "trial_used"]
    list_filter = ["status"]
    search_fields = ["user__email"]


@admin.register(PlusPurchase)
class PlusPurchaseAdmin(admin.ModelAdmin):
    list_display = ["number", "user", "plan", "amount", "status", "created_at", "paid_at"]
    list_filter = ["status"]

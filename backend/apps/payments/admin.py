from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["ref", "provider", "amount", "status", "gateway_txn", "created_at", "verified_at"]
    list_filter = ["provider", "status"]
    search_fields = ["ref", "pidx", "gateway_txn", "checkout__number"]
    readonly_fields = [f.name for f in Payment._meta.fields]

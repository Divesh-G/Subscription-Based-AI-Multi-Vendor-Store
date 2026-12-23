from django.contrib import admin

from .models import Checkout, Order, OrderItem


class OrderInline(admin.TabularInline):
    model = Order
    extra = 0
    fields = ["vendor", "status", "subtotal", "delivery_fee", "total", "promised_by"]
    readonly_fields = fields


@admin.register(Checkout)
class CheckoutAdmin(admin.ModelAdmin):
    list_display = ["number", "user", "total", "payment_method", "payment_status", "is_plus", "created_at"]
    list_filter = ["payment_method", "payment_status", "is_plus"]
    search_fields = ["number", "user__email"]
    inlines = [OrderInline]


class ItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["__str__", "status", "total", "placed_at", "cancelled_by"]
    list_filter = ["status"]
    search_fields = ["checkout__number", "vendor__shop_name"]
    inlines = [ItemInline]

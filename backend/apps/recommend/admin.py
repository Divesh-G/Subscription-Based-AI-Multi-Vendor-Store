from django.contrib import admin

from .models import Interaction


@admin.register(Interaction)
class InteractionAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "kind", "value", "ts")
    list_filter = ("kind",)
    raw_id_fields = ("user", "product")

from django.contrib import admin

from .models import Synonym


@admin.register(Synonym)
class SynonymAdmin(admin.ModelAdmin):
    list_display = ("term", "maps_to", "is_active")
    list_filter = ("is_active",)
    list_editable = ("is_active",)
    search_fields = ("term", "maps_to")

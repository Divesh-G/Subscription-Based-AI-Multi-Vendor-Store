from django.contrib import admin

from .models import ClassifierFlag


@admin.register(ClassifierFlag)
class ClassifierFlagAdmin(admin.ModelAdmin):
    list_display = ("product", "reason", "status", "created_at", "decided_at")
    list_filter = ("reason", "status")
    raw_id_fields = ("product", "decided_by")

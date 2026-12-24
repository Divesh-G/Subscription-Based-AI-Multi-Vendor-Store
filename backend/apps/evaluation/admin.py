from django.contrib import admin

from .models import EvalRun


@admin.register(EvalRun)
class EvalRunAdmin(admin.ModelAdmin):
    list_display = ("algorithm", "ran_at")
    list_filter = ("algorithm",)
    readonly_fields = ("algorithm", "metrics", "params", "ran_at")

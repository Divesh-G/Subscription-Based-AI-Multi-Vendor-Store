from django.contrib import admin

from .models import MatchCandidate


@admin.register(MatchCandidate)
class MatchCandidateAdmin(admin.ModelAdmin):
    list_display = ("product_a", "product_b", "score", "status", "decided_by", "created_at")
    list_filter = ("status",)
    raw_id_fields = ("product_a", "product_b", "decided_by")

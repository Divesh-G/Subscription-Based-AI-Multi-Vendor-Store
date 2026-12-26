"""Offer matching results. Products in the same ProductGroup (catalog) are the same item."""
from django.conf import settings
from django.db import models


class MatchCandidate(models.Model):
    """A scored pair. product_a is the newer listing, product_b the one it was compared with.
    auto: joined automatically (>= MATCH_AUTO) · borderline: waiting for an admin (A3)
    confirmed / rejected: an admin decided."""

    class Status(models.TextChoices):
        AUTO = "auto", "Grouped automatically"
        BORDERLINE = "borderline", "Waiting for review"
        CONFIRMED = "confirmed", "Confirmed same"
        REJECTED = "rejected", "Different products"

    product_a = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="+")
    product_b = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="+")
    score = models.DecimalField(max_digits=5, decimal_places=4)
    breakdown = models.JSONField(help_text="One row per field: weight, both values, similarity")
    status = models.CharField(max_length=10, choices=Status.choices)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=["product_a", "product_b"], name="one_candidate_per_pair")]
        indexes = [models.Index(fields=["status"])]

    def __str__(self):
        return f"{self.product_a_id} ~ {self.product_b_id}: {self.score} ({self.status})"

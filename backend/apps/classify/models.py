"""A Naive Bayes or price check that held a product back for an admin (algorithm 5)."""
from django.conf import settings
from django.db import models


class ClassifierFlag(models.Model):
    class Reason(models.TextChoices):
        CATEGORY = "category", "Category"
        PRICE = "price", "Price"

    class Status(models.TextChoices):
        OPEN = "open", "Waiting for admin"
        DISMISSED = "dismissed", "Admin: looks fine"      # product published; same value is not flagged again
        ACTIONED = "actioned", "Admin: sent back"         # product back to draft for the vendor to fix
        RESOLVED = "resolved", "Changed by the vendor"    # vendor edited or withdrew it

    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="flags")
    reason = models.CharField(max_length=10, choices=Reason.choices)
    detail = models.JSONField(default=dict, help_text="value checked, suggestion or usual range, confidence or z")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.product_id} {self.reason} {self.status}"

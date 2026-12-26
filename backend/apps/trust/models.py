"""Trust Score history. The current score is also copied to Vendor.trust_score for fast filters."""
from django.db import models


class VendorTrust(models.Model):
    """One row per shop per day (recomputing the same day updates the row), so V6 can draw a trend."""
    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="trust_history")
    day = models.DateField()
    score = models.PositiveSmallIntegerField()
    band = models.CharField(max_length=4)
    is_new = models.BooleanField()
    components = models.JSONField(help_text="Each part: value 0..1, shown, weight, from_market")
    stats = models.JSONField(default=dict, help_text="The counts the score was made from")
    computed_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-day"]
        constraints = [models.UniqueConstraint(fields=["vendor", "day"], name="one_trust_row_per_day")]

    def __str__(self):
        return f"{self.vendor} {self.day}: {self.score}"

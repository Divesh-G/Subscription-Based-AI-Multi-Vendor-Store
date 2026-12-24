"""Measured results of the algorithms, for the report and the A1 page (Step 12)."""
from django.db import models


class EvalRun(models.Model):
    algorithm = models.CharField(max_length=20, help_text="search, trust, recommend, compare, classify")
    metrics = models.JSONField(help_text="e.g. {'hit_rate_at_10': 0.91, 'baseline_hit_rate_at_10': 0.42}")
    params = models.JSONField(default=dict, blank=True, help_text="Settings and data size used for this run")
    ran_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-ran_at", "-id"]

    def __str__(self):
        return f"{self.algorithm} {self.ran_at:%Y-%m-%d %H:%M}"

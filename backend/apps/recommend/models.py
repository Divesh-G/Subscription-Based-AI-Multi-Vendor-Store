"""What customers do with products, for the recommender (algorithm 1)."""
from django.conf import settings
from django.db import models


class Interaction(models.Model):
    class Kind(models.TextChoices):
        VIEW = "view", "Viewed"
        CART = "cart", "Added to bag"
        ORDER = "order", "Ordered"
        RATING = "rating", "Rated"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="interactions")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="interactions")
    kind = models.CharField(max_length=6, choices=Kind.choices)
    value = models.PositiveSmallIntegerField(default=0, help_text="Stars for a rating, else 0")
    ts = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-ts"]
        indexes = [models.Index(fields=["user", "ts"]), models.Index(fields=["product"])]

    def __str__(self):
        return f"{self.user_id} {self.kind} {self.product_id}"

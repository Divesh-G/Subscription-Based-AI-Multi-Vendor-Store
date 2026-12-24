"""Product reviews by verified buyers.

A review is allowed only for a product the customer received (its shop order is Delivered),
one per customer and product. `order_item` is the purchase that proves it.
`vendor` is stored too, so the shop's Trust Score (Step 9) keeps the review
even if the vendor later deletes the product.
"""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Review(models.Model):
    product = models.ForeignKey("catalog.Product", null=True, on_delete=models.SET_NULL, related_name="reviews")
    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    order_item = models.OneToOneField("orders.OrderItem", null=True, on_delete=models.SET_NULL, related_name="review")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField(blank=True, max_length=1000)
    is_hidden = models.BooleanField(default=False, help_text="Hidden by an admin (abuse, off-topic). Not counted.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="one_review_per_user_product"),
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name="rating_1_to_5"),
        ]
        indexes = [models.Index(fields=["vendor", "is_hidden"])]

    def __str__(self):
        return f"{self.rating}* by {self.user_id} on {self.product_id}"

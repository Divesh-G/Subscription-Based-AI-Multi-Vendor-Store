"""Plus membership.

PlusPlan        what can be bought (price, length, trial). Data, edited by admins (A4), never hard-coded.
PlusMembership  one row per customer: status and when the current trial or paid period ends.
PlusPurchase    one paid period being bought; paid online through apps/payments like a checkout.
"""
from django.conf import settings
from django.db import models


class PlusPlan(models.Model):
    code = models.SlugField(max_length=20, unique=True, help_text="monthly, yearly")
    name = models.CharField(max_length=40)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    period_days = models.PositiveSmallIntegerField(help_text="Length of one paid period, e.g. 30 or 365")
    trial_days = models.PositiveSmallIntegerField(default=7)
    is_active = models.BooleanField(default=True)
    sort = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort", "id"]

    def __str__(self):
        return f"{self.name} (Rs. {self.price})"


class PlusMembership(models.Model):
    class Status(models.TextChoices):
        TRIAL = "trial", "Free trial"
        ACTIVE = "active", "Active"
        CANCELLED = "cancelled", "Cancelled (benefits until the period ends)"
        EXPIRED = "expired", "Expired"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="plus")
    plan = models.ForeignKey(PlusPlan, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices)
    current_period_end = models.DateTimeField(help_text="End of the trial or of the paid time")
    trial_used = models.BooleanField(default=False)
    started_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user_id} {self.status} until {self.current_period_end:%Y-%m-%d}"


class PlusPurchase(models.Model):
    class Status(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PAID = "paid", "Paid"

    number = models.CharField(max_length=12, unique=True, null=True, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="plus_purchases")
    plan = models.ForeignKey(PlusPlan, on_delete=models.PROTECT, related_name="purchases")
    amount = models.DecimalField(max_digits=10, decimal_places=2, help_text="Plan price when bought")
    period_days = models.PositiveSmallIntegerField(help_text="Plan length when bought")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.UNPAID)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.number or f"purchase {self.pk}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.number:
            self.number = f"PL-{10000 + self.pk}"
            super().save(update_fields=["number"])

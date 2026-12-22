"""Vendors: a shop that belongs to one vendor user, and its approval state."""
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.utils.text import slugify

from .storage import PrivateStorage

pan_validator = RegexValidator(r"^\d{9}$", "PAN must be exactly 9 digits.")
mobile_validator = RegexValidator(r"^9[678]\d{8}$", "Enter a 10-digit Nepali mobile number, e.g. 98XXXXXXXX.")


class Vendor(models.Model):
    """A shop. Created as `pending` when a vendor applies (V1); the admin
    approves it to `active` or rejects it with a reason (A2).

    Status flow: pending -> active | rejected; rejected -> pending (re-apply).
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting"
        ACTIVE = "active", "Active"
        REJECTED = "rejected", "Rejected"
        SUSPENDED = "suspended", "Suspended"

    class MainCategory(models.TextChoices):
        # Temporary list until the Category model exists (Step 3).
        FASHION = "fashion", "Fashion and clothing"
        ELECTRONICS = "electronics", "Electronics"
        HOME = "home", "Home and living"
        BEAUTY = "beauty", "Beauty"
        GROCERIES = "groceries", "Groceries"
        SPORTS = "sports", "Sports"
        ACCESSORIES = "accessories", "Accessories"
        OTHER = "other", "Other"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vendor")
    shop_name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=90, unique=True)
    main_category = models.CharField(max_length=20, choices=MainCategory.choices)
    about = models.TextField(max_length=600)
    pan_no = models.CharField("PAN", max_length=9, validators=[pan_validator])
    contact_mobile = models.CharField(max_length=10, validators=[mobile_validator])
    logo = models.ImageField(upload_to="vendors/logos/", blank=True)
    registration_doc = models.FileField(upload_to="vendors/docs/", storage=PrivateStorage())

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    applied_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    reject_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["applied_at"]
        indexes = [models.Index(fields=["status"])]

    def __str__(self):
        return f"{self.shop_name} ({self.status})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(self.shop_name, exclude_pk=self.pk)
        super().save(*args, **kwargs)


def unique_slug(name, exclude_pk=None):
    """slugify(name), then add -2, -3, ... until no other shop uses it."""
    base = slugify(name)[:80] or "shop"
    slug, n = base, 2
    taken = Vendor.objects.exclude(pk=exclude_pk)
    while taken.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug

"""Vendors: a shop that belongs to one vendor user, and its approval state."""
from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from apps.common.slugs import unique_slug
from apps.common.validators import mobile_validator

from .storage import PrivateStorage

RESERVED_SLUGS = {"apply"}  # shop slugs that would clash with other vendors/... URLs

pan_validator = RegexValidator(r"^\d{9}$", "PAN must be exactly 9 digits.")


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


    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vendor")
    shop_name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=90, unique=True)
    main_category = models.ForeignKey("catalog.Category", on_delete=models.PROTECT, related_name="vendors")
    about = models.TextField(max_length=600)
    pan_no = models.CharField("PAN", max_length=9, validators=[pan_validator])
    contact_mobile = models.CharField(max_length=10, validators=[mobile_validator])
    logo = models.ImageField(upload_to="vendors/logos/", blank=True)
    registration_doc = models.FileField(upload_to="vendors/docs/", storage=PrivateStorage())

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    applied_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    trust_score = models.PositiveSmallIntegerField(null=True, blank=True, help_text="Latest Trust Score (apps/trust)")
    trust_is_new = models.BooleanField(default=True, help_text="Fewer than TRUST_NEW_SHOP_ORDERS orders")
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
            self.slug = unique_slug(Vendor, self.shop_name, exclude_pk=self.pk, fallback="shop")
            if self.slug in RESERVED_SLUGS:  # would clash with vendors/apply/
                self.slug = unique_slug(Vendor, f"{self.shop_name} shop", exclude_pk=self.pk, fallback="shop")
        super().save(*args, **kwargs)


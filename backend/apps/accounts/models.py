"""Accounts: the User (with a role) and the customer's delivery Addresses."""
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.db import models, transaction
from django.utils import timezone

from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    """A person who logs in with email and password.

    `role` decides what they can do: admin, vendor or customer.
    Admins are created only with `createsuperuser`.
    """

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        VENDOR = "vendor", "Vendor"
        CUSTOMER = "customer", "Customer"

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    name = models.CharField(max_length=120, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.CUSTOMER)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self):
        return f"{self.email} ({self.role})"


class Address(models.Model):
    """A Nepali delivery address: province > district > municipality > ward."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    label = models.CharField(max_length=40, default="Home")
    recipient_name = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    province = models.CharField(max_length=60)
    district = models.CharField(max_length=60)
    municipality = models.CharField(max_length=80)
    ward = models.PositiveSmallIntegerField()
    landmark = models.CharField(max_length=160, blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_default", "-created_at"]
        verbose_name_plural = "addresses"

    def __str__(self):
        return f"{self.label}: {self.municipality}-{self.ward}, {self.district}"

    def save(self, *args, **kwargs):
        """Keep at most one default address per user.

        The first address is always the default. Saving a new default clears the old one.
        """
        with transaction.atomic():
            others = Address.objects.filter(user=self.user).exclude(pk=self.pk)
            if not others.exists():
                self.is_default = True
            elif self.is_default:
                others.filter(is_default=True).update(is_default=False)
            super().save(*args, **kwargs)

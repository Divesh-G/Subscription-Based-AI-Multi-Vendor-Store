"""Cart, checkout and per-shop orders.

One Checkout (number SB-xxxxx, address, payment) contains one Order per shop.
Each Order has its own status because each shop packs and ships separately.
OrderItem copies title, price and options so later product edits never change past orders.
"""
import uuid

from django.conf import settings
from django.db import models

from . import status as st


class Coupon(models.Model):
    """A discount code (A4). Values are data, edited by admins. Rules are in coupons.py."""

    class Kind(models.TextChoices):
        PERCENT = "percent", "Percent off"
        FLAT = "flat", "Rupees off"

    class Audience(models.TextChoices):
        ALL = "all", "Everyone"
        PLUS = "plus", "Plus members"
        NEW = "new", "New customers"

    code = models.CharField(max_length=20, unique=True, help_text="Stored in capitals, e.g. PLUS10")
    description = models.CharField(max_length=120, blank=True)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    value = models.DecimalField(max_digits=10, decimal_places=2, help_text="10 = 10% or Rs. 10")
    audience = models.CharField(max_length=10, choices=Audience.choices, default=Audience.ALL)
    min_subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    max_discount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                       help_text="Cap for percent coupons (empty = no cap)")
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    per_user_limit = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.code

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)


class Cart(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart")
    coupon = models.ForeignKey(Coupon, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)


class CartItem(models.Model):
    """A product in the bag. `options` holds the chosen variants, e.g. {"colour": "Graphite"}."""

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="+")
    options = models.JSONField(default=dict, blank=True)
    qty = models.PositiveSmallIntegerField(default=1)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["added_at", "id"]


class Checkout(models.Model):
    """What the customer pays for once: one or more shop orders."""

    class PaymentMethod(models.TextChoices):
        KHALTI = "khalti", "Khalti"
        ESEWA = "esewa", "eSewa"
        COD = "cod", "Cash on delivery"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PAID = "paid", "Paid"

    number = models.CharField(max_length=12, unique=True, null=True, blank=True)
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="checkouts")
    address = models.JSONField(help_text="Snapshot of the delivery address at checkout.")
    payment_method = models.CharField(max_length=10, choices=PaymentMethod.choices)
    payment_status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    is_plus = models.BooleanField(default=False, help_text="Customer was a Plus member when ordering")
    coupon = models.ForeignKey(Coupon, null=True, blank=True, on_delete=models.SET_NULL, related_name="checkouts")
    coupon_code = models.CharField(max_length=20, blank=True, help_text="Copy of the code used")
    created_at = models.DateTimeField(auto_now_add=True)
    # Refunds (orders/refunds.py): money paid online for shop orders that were then cancelled.
    # The gateways are in sandbox, so an admin refunds by hand and then marks it done.
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Owed back so far")
    refunded_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Marked as paid back")
    refunded_at = models.DateTimeField(null=True, blank=True)
    refunded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.number or f"checkout {self.pk}"

    @property
    def refund_due(self):
        """Still to pay back = refund_amount - refunded_amount."""
        return self.refund_amount - self.refunded_amount

    @property
    def awaiting_online_payment(self):
        """Khalti or eSewa chosen but not paid yet: shops must not pack it."""
        return self.payment_method != self.PaymentMethod.COD and self.payment_status == self.PaymentStatus.UNPAID

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.number:
            self.number = f"SB-{20000 + self.pk}"
            super().save(update_fields=["number"])


class Order(models.Model):
    """One shop's part of a checkout, with its own status (status.py)."""

    class Status(models.TextChoices):
        PLACED = st.PLACED, "Placed"
        PACKED = st.PACKED, "Packed"
        SHIPPED = st.SHIPPED, "Shipped"
        DELIVERED = st.DELIVERED, "Delivered"
        CANCELLED = st.CANCELLED, "Cancelled"

    checkout = models.ForeignKey(Checkout, on_delete=models.CASCADE, related_name="orders")
    vendor = models.ForeignKey("vendors.Vendor", on_delete=models.PROTECT, related_name="orders")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLACED)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2)
    discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    promised_by = models.DateField(help_text="Delivery promised by this date (used by the Trust Score).")
    placed_at = models.DateTimeField(auto_now_add=True)
    packed_at = models.DateTimeField(null=True, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.CharField(max_length=10, blank=True,
                                    choices=[("customer", "Customer"), ("vendor", "Vendor"), ("system", "Payment timeout")])

    class Meta:
        ordering = ["-placed_at"]
        indexes = [models.Index(fields=["vendor", "status"])]

    def __str__(self):
        return f"{self.checkout.number} / {self.vendor.shop_name}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", null=True, on_delete=models.SET_NULL, related_name="order_items")
    title = models.CharField(max_length=160)
    image = models.CharField(max_length=300, blank=True)
    options = models.JSONField(default=dict, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    qty = models.PositiveSmallIntegerField()

    @property
    def line_total(self):
        return self.unit_price * self.qty

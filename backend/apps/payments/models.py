"""One row per attempt to pay online (Khalti or eSewa) for a checkout or a Plus period (exactly one of the two).

A checkout can have several attempts (the customer cancels on Khalti, then tries again).
Only a verified attempt marks the checkout paid. `raw` keeps what the gateway answered,
so a disputed payment can be explained later.
"""
from django.db import models


class Payment(models.Model):
    class Provider(models.TextChoices):
        KHALTI = "khalti", "Khalti"
        ESEWA = "esewa", "eSewa"

    class Status(models.TextChoices):
        INITIATED = "initiated", "Initiated"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    checkout = models.ForeignKey("orders.Checkout", null=True, blank=True, on_delete=models.CASCADE, related_name="payments")
    plus_purchase = models.ForeignKey("membership.PlusPurchase", null=True, blank=True, on_delete=models.CASCADE,
                                      related_name="payments")
    vendor_purchase = models.ForeignKey("vendors.VendorPlanPurchase", null=True, blank=True, on_delete=models.CASCADE,
                                        related_name="payments", help_text="Optional vendor plans (VENDOR_PLANS_ENABLED)")
    provider = models.CharField(max_length=10, choices=Provider.choices)
    # Our id sent to the gateway: eSewa transaction_uuid / Khalti purchase_order_id, e.g. SB-20001-3
    ref = models.CharField(max_length=60, unique=True, null=True, blank=True)
    pidx = models.CharField(max_length=60, blank=True, db_index=True, help_text="Khalti payment id")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.INITIATED)
    gateway_txn = models.CharField(max_length=80, blank=True, help_text="Transaction id/code from the gateway")
    raw = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.CheckConstraint(
            condition=models.Q(checkout__isnull=False, plus_purchase__isnull=True, vendor_purchase__isnull=True)
            | models.Q(checkout__isnull=True, plus_purchase__isnull=False, vendor_purchase__isnull=True)
            | models.Q(checkout__isnull=True, plus_purchase__isnull=True, vendor_purchase__isnull=False),
            name="payment_for_one_thing")]

    @property
    def number(self):
        """SB-20001 for an order, PL-10001 for Plus, VP-10001 for a vendor plan."""
        if self.checkout_id:
            return self.checkout.number
        return self.plus_purchase.number if self.plus_purchase_id else self.vendor_purchase.number

    def __str__(self):
        return f"{self.ref} {self.provider} {self.status}"

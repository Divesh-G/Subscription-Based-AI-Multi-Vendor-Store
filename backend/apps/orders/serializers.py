"""Serializers for the bag (C5), checkout (C6), orders (C7, C10) and vendor orders (V5)."""
from rest_framework import serializers

from apps.accounts.nepal import address_errors
from apps.common.validators import mobile_validator
from apps.trust.badge import brief

from . import status as st
from .models import Checkout, Coupon, Order


def cover(product):
    images = list(product.images.all())
    return images[0].image.url if images else None


def money(value):
    """Decimal -> '1234.00' (strings, like every other price in the API)."""
    return f"{value:.2f}"


def cart_payload(priced):
    """JSON for GET cart/: items grouped by shop with totals."""
    shops = []
    for shop in priced["shops"]:
        shops.append({
            "vendor": brief(shop["vendor"]),
            "items": [{
                "id": i.id, "qty": i.qty, "options": i.options,
                "unit_price": money(i.product.price), "line_total": money(i.product.price * i.qty),
                "stock": i.product.stock,
                "product": {"id": i.product.id, "slug": i.product.slug, "title": i.product.title, "image": cover(i.product)},
            } for i in shop["items"]],
            "subtotal": money(shop["subtotal"]), "delivery_fee": money(shop["delivery_fee"]),
            "discount": money(shop["discount"]), "total": money(shop["total"]),
        })
    count = sum(i["qty"] for s in shops for i in s["items"])
    c = priced["coupon"]
    return {"shops": shops, "count": count, "subtotal": money(priced["subtotal"]),
            "delivery_fee": money(priced["delivery_fee"]), "discount": money(priced["discount"]),
            "total": money(priced["total"]), "is_plus": priced["is_plus"],
            "delivery_saved": money(priced["delivery_saved"]),
            "coupon": {"code": c.code, "description": c.description, "error": priced["coupon_error"]} if c else None}


class AddToCartSerializer(serializers.Serializer):
    product = serializers.IntegerField()
    qty = serializers.IntegerField(min_value=1, default=1)
    options = serializers.DictField(child=serializers.CharField(), required=False, default=dict)


class QtySerializer(serializers.Serializer):
    qty = serializers.IntegerField(min_value=1)


class CheckoutAddressSerializer(serializers.Serializer):
    """The delivery address copied onto the checkout."""

    full_name = serializers.CharField(max_length=120)
    phone = serializers.CharField(max_length=10, validators=[mobile_validator])
    province = serializers.CharField(max_length=60)
    district = serializers.CharField(max_length=60)
    municipality = serializers.CharField(max_length=80)
    ward = serializers.IntegerField(min_value=1, max_value=35)
    landmark = serializers.CharField(max_length=160, required=False, allow_blank=True, default="")

    def validate(self, attrs):
        errors = address_errors(attrs["province"], attrs["district"])
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class PlaceCheckoutSerializer(serializers.Serializer):
    address = CheckoutAddressSerializer()
    payment_method = serializers.ChoiceField(choices=Checkout.PaymentMethod.choices)
    save_address = serializers.BooleanField(default=False)


class OrderItemSerializer(serializers.Serializer):
    """A line as bought (copied at checkout)."""

    title = serializers.CharField()
    image = serializers.CharField()
    options = serializers.DictField()
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2)
    qty = serializers.IntegerField()
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2)
    product_slug = serializers.SerializerMethodField()

    def get_product_slug(self, item):
        return item.product.slug if item.product_id else None


class CustomerItemSerializer(OrderItemSerializer):
    """An order line for the customer, with whether it can be reviewed (Step 6)."""

    review = serializers.SerializerMethodField()

    def get_review(self, item):
        from apps.reviews.services import item_review_state

        return item_review_state(item)


class ShopOrderSerializer(serializers.ModelSerializer):
    """One shop's part of a checkout, as the customer sees it."""

    vendor = serializers.SerializerMethodField()
    items = CustomerItemSerializer(many=True)
    can_cancel = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id", "vendor", "status", "subtotal", "delivery_fee", "discount", "total", "promised_by", "placed_at",
            "packed_at", "shipped_at", "delivered_at", "cancelled_at", "cancelled_by", "items", "can_cancel",
        ]

    def get_vendor(self, o):
        return brief(o.vendor)

    def get_can_cancel(self, o):
        return st.CANCELLED in st.allowed_next(o.status, "customer")


class CheckoutListSerializer(serializers.ModelSerializer):
    """A row in C10 'My orders'."""

    status = serializers.SerializerMethodField()
    shops = serializers.SerializerMethodField()
    to_review = serializers.SerializerMethodField()
    refund_due = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Checkout
        fields = ["number", "created_at", "total", "payment_method", "payment_status", "status", "shops", "to_review",
                  "refund_amount", "refunded_amount", "refund_due", "refunded_at"]

    def get_to_review(self, c):
        from apps.reviews.services import to_review

        return to_review(c)

    def get_status(self, c):
        return st.summary([o.status for o in c.orders.all()])

    def get_shops(self, c):
        return [o.vendor.shop_name for o in c.orders.all()]


class CheckoutDetailSerializer(CheckoutListSerializer):
    """C7 order tracking."""

    orders = ShopOrderSerializer(many=True)
    payment_method_label = serializers.CharField(source="get_payment_method_display")
    can_pay = serializers.SerializerMethodField()

    class Meta(CheckoutListSerializer.Meta):
        fields = CheckoutListSerializer.Meta.fields + [
            "address", "subtotal", "delivery_fee", "discount", "coupon_code", "is_plus", "payment_method_label", "can_pay", "orders",
        ]

    def get_can_pay(self, c):
        """Show "Pay now" on C7: online order, unpaid, still alive, gateway set up."""
        from apps.payments.services import awaiting_payment, method_available

        return awaiting_payment(c) and method_available(c.payment_method)


class VendorOrderSerializer(serializers.ModelSerializer):
    """A row in V5: what the shop needs to pack and send."""

    number = serializers.CharField(source="checkout.number")
    customer = serializers.SerializerMethodField()
    payment_method = serializers.CharField(source="checkout.get_payment_method_display")
    payment_status = serializers.CharField(source="checkout.payment_status")
    is_plus = serializers.BooleanField(source="checkout.is_plus")
    items = OrderItemSerializer(many=True)
    next_actions = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id", "number", "status", "customer", "items", "subtotal", "delivery_fee", "discount", "total",
            "payment_method", "payment_status", "is_plus", "promised_by", "placed_at", "packed_at",
            "shipped_at", "delivered_at", "cancelled_at", "cancelled_by", "next_actions",
        ]

    def get_customer(self, o):
        a = o.checkout.address
        return {"name": a.get("full_name"), "phone": a.get("phone"), "district": a.get("district"),
                "address": f"Ward {a.get('ward')}, {a.get('municipality')}, {a.get('district')}",
                "landmark": a.get("landmark", "")}

    def get_next_actions(self, o):
        """Buttons V5 shows. Packing waits for a verified online payment."""
        actions = st.allowed_next(o.status, "vendor")
        if o.checkout.awaiting_online_payment:
            actions = [a for a in actions if a != st.PACKED]
        return actions


class StatusChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)


class CouponAdminSerializer(serializers.ModelSerializer):
    """A4 coupon table. `used` counts checkouts that were not fully cancelled."""

    used = serializers.SerializerMethodField()

    class Meta:
        model = Coupon
        fields = ["id", "code", "description", "kind", "value", "audience", "min_subtotal", "max_discount",
                  "valid_from", "valid_to", "per_user_limit", "is_active", "used", "created_at"]
        read_only_fields = ["id", "used", "created_at"]

    def get_used(self, c):
        return c.checkouts.filter(orders__status__in=list(st.STEPS)).distinct().count()

    def validate_code(self, value):
        value = value.strip().upper()
        if not value.isalnum():
            raise serializers.ValidationError("Use letters and numbers only, e.g. PLUS10.")
        return value

    def validate(self, attrs):
        kind = attrs.get("kind", getattr(self.instance, "kind", None))
        value = attrs.get("value", getattr(self.instance, "value", None))
        if value is not None and value <= 0:
            raise serializers.ValidationError({"value": ["Must be more than 0."]})
        if kind == "percent" and value is not None and value > 100:
            raise serializers.ValidationError({"value": ["A percent coupon can be at most 100."]})
        start, end = attrs.get("valid_from", getattr(self.instance, "valid_from", None)), attrs.get("valid_to", getattr(self.instance, "valid_to", None))
        if start and end and end < start:
            raise serializers.ValidationError({"valid_to": ["Must be on or after the start date."]})
        return attrs

"""Cart, checkout and status changes. Kept out of the views so each rule is
small, tested and easy to explain.

Money:
    shop subtotal = sum(unit_price * qty) of that shop's items
    delivery fee  = DELIVERY_FEE_PER_SHOP for each shop in the bag
    total         = sum(subtotals) + sum(delivery fees) - discount   (discount: Step 7)
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.catalog.models import Product
from apps.membership.services import is_plus
from apps.vendors.models import Vendor

from . import coupons, refunds
from . import status as st
from .models import Cart, CartItem, Checkout, Order, OrderItem


class OrderError(Exception):
    """A cart, checkout or order rule was broken. `field` names the input at fault."""

    def __init__(self, message, field="detail"):
        super().__init__(message)
        self.field = field


def buyable(product):
    """A product can be bought if it is published and its shop is approved
    (and has a paid plan, only when the optional VENDOR_PLANS_ENABLED is on)."""
    from apps.vendors.plans import can_sell
    return product.status == Product.Status.ACTIVE and product.vendor.status == Vendor.Status.ACTIVE and can_sell(product.vendor)


def clean_options(product, options):
    """Chosen variants must cover every variant field of the product with a real value."""
    options = options if isinstance(options, dict) else {}
    available = {}
    for v in product.variants.all():
        available.setdefault(v.key, []).append(v.value)
    cleaned = {}
    for key, values in available.items():
        choice = options.get(key)
        if choice not in values:
            raise OrderError(f"Choose a {key}: {', '.join(values)}.", "options")
        cleaned[key] = choice
    return cleaned


def get_cart(user):
    return Cart.objects.get_or_create(user=user)[0]


def add_to_cart(user, product, qty=1, options=None):
    """Add a product (merging with the same product and options already in the bag)."""
    if not buyable(product):
        raise OrderError("This product is not available.", "product")
    options = clean_options(product, options)
    cart = get_cart(user)
    item = next((i for i in cart.items.filter(product=product) if i.options == options), None)
    new_qty = (item.qty if item else 0) + qty
    check_qty(product, new_qty)
    if item:
        item.qty = new_qty
        item.save(update_fields=["qty"])
    else:
        item = CartItem.objects.create(cart=cart, product=product, options=options, qty=qty)
    return item


def check_qty(product, qty):
    if qty < 1:
        raise OrderError("Quantity must be at least 1.", "qty")
    if qty > settings.MAX_QTY_PER_ITEM:
        raise OrderError(f"You can buy up to {settings.MAX_QTY_PER_ITEM} of one item.", "qty")
    if qty > product.stock:
        raise OrderError(f"Only {product.stock} left in stock.", "qty")


def group_by_shop(items):
    """[(vendor, [items...]), ...] in the order shops were first added."""
    groups = {}
    for item in items:
        groups.setdefault(item.product.vendor_id, (item.product.vendor, []))[1].append(item)
    return list(groups.values())


def price_groups(groups, plus=False):
    """Subtotal, delivery fee and total per shop and overall. Prices are the current product prices.

    Delivery is DELIVERY_FEE_PER_SHOP per shop, or 0 for Plus members (`delivery_saved` says how much).
    """
    normal_fee = Decimal(settings.DELIVERY_FEE_PER_SHOP)
    fee = Decimal(0) if plus else normal_fee
    shops, subtotal, delivery = [], Decimal(0), Decimal(0)
    for vendor, items in groups:
        shop_sub = sum((i.product.price * i.qty for i in items), Decimal(0))
        shops.append({"vendor": vendor, "items": items, "subtotal": shop_sub, "delivery_fee": fee,
                      "discount": Decimal(0), "total": shop_sub + fee})
        subtotal += shop_sub
        delivery += fee
    saved = normal_fee * len(shops) - delivery
    return {"shops": shops, "subtotal": subtotal, "delivery_fee": delivery, "discount": Decimal(0),
            "total": subtotal + delivery, "is_plus": plus, "delivery_saved": saved,
            "coupon": None, "coupon_error": ""}


def apply_coupon(priced, coupon, user):
    """Take the coupon off the subtotal and give each shop its share (coupons.py). Errors are reported, not raised."""
    if coupon is None:
        return priced
    priced["coupon"] = coupon
    try:
        coupons.check(coupon, user, priced["subtotal"], priced["is_plus"])
    except coupons.CouponError as exc:
        priced["coupon_error"] = str(exc)
        return priced
    d = coupons.discount_for(coupon.kind, coupon.value, priced["subtotal"], coupon.max_discount)
    for shop, share in zip(priced["shops"], coupons.split(d, [s["subtotal"] for s in priced["shops"]])):
        shop["discount"] = share
        shop["total"] = shop["subtotal"] + shop["delivery_fee"] - share
    priced["discount"] = d
    priced["total"] = priced["subtotal"] + priced["delivery_fee"] - d
    return priced


def price_cart(user, cart, items):
    """Everything the bag costs right now: Plus free delivery, then the coupon."""
    return apply_coupon(price_groups(group_by_shop(items), plus=is_plus(user)), cart.coupon, user)


def set_coupon(user, code):
    """Put a coupon on the bag after checking it applies now."""
    cart = get_cart(user)
    try:
        coupon = coupons.find(code)
    except coupons.CouponError as exc:
        raise OrderError(str(exc), "code")
    items = list(cart.items.select_related("product__vendor"))
    priced = price_groups(group_by_shop(items), plus=is_plus(user))
    try:
        coupons.check(coupon, user, priced["subtotal"], priced["is_plus"])
    except coupons.CouponError as exc:
        raise OrderError(str(exc), "code")
    cart.coupon = coupon
    cart.save(update_fields=["coupon", "updated_at"])
    return cart


def clear_coupon(user):
    cart = get_cart(user)
    cart.coupon = None
    cart.save(update_fields=["coupon", "updated_at"])


@transaction.atomic
def place_checkout(user, address, payment_method):
    """Turn the bag into one Checkout with one Order per shop.

    Locks the products, checks stock again, copies prices, takes stock off and
    empties the bag. All or nothing: if any line fails, nothing is saved.
    """
    from apps.payments.services import method_available  # payments imports orders, so import here

    if not method_available(payment_method):
        raise OrderError("That payment method is not available right now.", "payment_method")
    cart = get_cart(user)
    items = list(cart.items.select_related("product__vendor").order_by("added_at", "id"))
    if not items:
        raise OrderError("Your bag is empty.")

    locked = Product.objects.select_related("vendor").select_for_update(of=("self",))
    locked = {p.pk: p for p in locked.filter(pk__in=[i.product_id for i in items]).order_by("pk")}
    for item in items:
        product = item.product = locked[item.product_id]  # fresh, locked row: stock cannot change under us
        if not buyable(product):
            raise OrderError(f"{product.title} is no longer available. Remove it from your bag.")
        if item.qty > product.stock:
            raise OrderError(f"Only {product.stock} of {product.title} left. Change the quantity in your bag.")

    priced = price_cart(user, cart, items)
    if priced["coupon_error"]:
        raise OrderError(f"Coupon {priced['coupon'].code}: {priced['coupon_error']} Remove it from your bag.", "coupon")
    if payment_method != Checkout.PaymentMethod.COD and priced["total"] < settings.MIN_ONLINE_PAYMENT:
        raise OrderError(f"Online payment needs at least Rs. {settings.MIN_ONLINE_PAYMENT}. Choose cash on delivery.", "payment_method")
    coupon = priced["coupon"]
    checkout = Checkout.objects.create(
        user=user, address=address, payment_method=payment_method,
        subtotal=priced["subtotal"], delivery_fee=priced["delivery_fee"],
        discount=priced["discount"], total=priced["total"], is_plus=priced["is_plus"],
        coupon=coupon, coupon_code=coupon.code if coupon else "",
    )
    promised = timezone.localdate() + timedelta(days=settings.DELIVERY_PROMISE_DAYS)
    for shop in priced["shops"]:
        order = Order.objects.create(
            checkout=checkout, vendor=shop["vendor"], subtotal=shop["subtotal"], delivery_fee=shop["delivery_fee"],
            discount=shop["discount"], total=shop["total"], promised_by=promised,
        )
        for item in shop["items"]:
            p = item.product
            cover = p.images.first()
            OrderItem.objects.create(
                order=order, product=p, title=p.title, image=cover.image.url if cover else "",
                options=item.options, unit_price=p.price, qty=item.qty,
            )
            Product.objects.filter(pk=p.pk).update(stock=F("stock") - item.qty)
    cart.items.all().delete()
    cart.coupon = None
    cart.save(update_fields=["coupon", "updated_at"])
    return checkout


STAMP = {st.PACKED: "packed_at", st.SHIPPED: "shipped_at", st.DELIVERED: "delivered_at", st.CANCELLED: "cancelled_at"}


@transaction.atomic
def change_status(order, new_status, actor):
    """Move one shop order along the status machine (status.py).

    Cancelling puts the stock back, and a refund is owed if it was paid online. Cash on delivery counts as paid once
    every non-cancelled order of the checkout is delivered. An online order
    cannot be packed before its payment is verified.
    """
    order = Order.objects.select_related("checkout").select_for_update(of=("self",)).get(pk=order.pk)
    try:
        st.check(order.status, new_status, actor)
    except st.TransitionError as exc:
        raise OrderError(str(exc), "status")
    if new_status == st.PACKED and order.checkout.awaiting_online_payment:
        raise OrderError("Wait until the customer has paid online before packing.", "status")
    order.status = new_status
    setattr(order, STAMP[new_status], timezone.now())
    fields = ["status", STAMP[new_status]]
    if new_status == st.CANCELLED:
        order.cancelled_by = actor
        fields.append("cancelled_by")
        for item in order.items.exclude(product=None):
            Product.objects.filter(pk=item.product_id).update(stock=F("stock") + item.qty)
    order.save(update_fields=fields)

    checkout = order.checkout
    if new_status == st.CANCELLED:
        refunds.update(checkout)  # paid online? the cancelled order's total is owed back
    if checkout.payment_method == Checkout.PaymentMethod.COD and new_status == st.DELIVERED:
        if st.summary(checkout.orders.values_list("status", flat=True)) == st.DELIVERED:
            checkout.payment_status = Checkout.PaymentStatus.PAID
            checkout.save(update_fields=["payment_status"])
    return order

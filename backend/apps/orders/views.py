"""Bag (C5), checkout (C6), customer orders (C7, C10) and vendor orders (V5)."""
from django.db import transaction
from django.db.models import Case, Count, IntegerField, Prefetch, When
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Address
from apps.catalog.models import Product
from apps.common.params import record_id
from apps.common.permissions import IsAdmin, IsApprovedVendor, IsCustomer

from . import services
from . import status as st
from .models import CartItem, Checkout, Coupon, Order
from .serializers import (
    AddToCartSerializer,
    CouponAdminSerializer,
    CheckoutDetailSerializer,
    CheckoutListSerializer,
    PlaceCheckoutSerializer,
    QtySerializer,
    StatusChangeSerializer,
    VendorOrderSerializer,
    cart_payload,
)


def error(exc):
    return Response({exc.field: [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)


def cart_response(user, code=status.HTTP_200_OK):
    cart = services.get_cart(user)
    items = cart.items.select_related("product__vendor").prefetch_related("product__images").order_by("added_at", "id")
    priced = services.price_cart(user, cart, list(items))
    return Response(cart_payload(priced), status=code)


class CartView(APIView):
    """GET cart/ : the bag grouped by shop. POST cart/ {product, qty, options}: add."""

    permission_classes = [IsCustomer]

    def get(self, request):
        return cart_response(request.user)

    def post(self, request):
        data = AddToCartSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        product = Product.objects.select_related("vendor").filter(pk=data.validated_data["product"]).first()
        if product is None:
            return Response({"product": ["Product not found."]}, status=status.HTTP_400_BAD_REQUEST)
        try:
            services.add_to_cart(request.user, product, data.validated_data["qty"], data.validated_data["options"])
        except services.OrderError as exc:
            return error(exc)
        return cart_response(request.user, status.HTTP_201_CREATED)


class CartCouponView(APIView):
    """POST cart/coupon/ {code}: check and apply a coupon · DELETE cart/coupon/: remove it."""

    permission_classes = [IsCustomer]

    def post(self, request):
        try:
            services.set_coupon(request.user, request.data.get("code", ""))
        except services.OrderError as exc:
            return error(exc)
        return cart_response(request.user)

    def delete(self, request):
        services.clear_coupon(request.user)
        return cart_response(request.user)


class CartItemView(APIView):
    """PATCH cart/items/:id/ {qty} · DELETE cart/items/:id/"""

    permission_classes = [IsCustomer]

    def get_item(self, request, pk):
        return get_object_or_404(CartItem.objects.select_related("product"), pk=pk, cart__user=request.user)

    def patch(self, request, pk):
        item = self.get_item(request, pk)
        data = QtySerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            services.check_qty(item.product, data.validated_data["qty"])
        except services.OrderError as exc:
            return error(exc)
        item.qty = data.validated_data["qty"]
        item.save(update_fields=["qty"])
        return cart_response(request.user)

    def delete(self, request, pk):
        self.get_item(request, pk).delete()
        return cart_response(request.user)


class CheckoutView(APIView):
    """POST checkout/ {address, payment_method, save_address}: place one order per shop."""

    permission_classes = [IsCustomer]

    @transaction.atomic
    def post(self, request):
        data = PlaceCheckoutSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        address = data.validated_data["address"]
        try:
            checkout = services.place_checkout(request.user, address, data.validated_data["payment_method"])
        except services.OrderError as exc:
            return error(exc)
        if data.validated_data["save_address"]:
            Address.objects.create(
                user=request.user, recipient_name=address["full_name"], phone=address["phone"],
                province=address["province"], district=address["district"], municipality=address["municipality"],
                ward=address["ward"], landmark=address["landmark"],
            )
        return Response(CheckoutDetailSerializer(checkout_qs().get(pk=checkout.pk)).data, status=status.HTTP_201_CREATED)


def checkout_qs():
    """Checkouts with their shop orders in the order they were created (shop order of the bag)."""
    shop_orders = Order.objects.select_related("vendor").prefetch_related("items__product").order_by("id")
    return Checkout.objects.prefetch_related(Prefetch("orders", queryset=shop_orders))


class MyOrdersView(generics.ListAPIView):
    """GET orders/?status=active|delivered|cancelled : the customer's checkouts (C10)."""

    permission_classes = [IsCustomer]
    serializer_class = CheckoutListSerializer

    def get_queryset(self):
        qs = checkout_qs().filter(user=self.request.user)
        tab = self.request.query_params.get("status")
        if tab == "cancelled":
            qs = qs.exclude(orders__status__in=[s for s in st.STEPS])
        elif tab == "delivered":
            qs = qs.filter(orders__status=st.DELIVERED).exclude(orders__status__in=[st.PLACED, st.PACKED, st.SHIPPED])
        elif tab == "active":
            qs = qs.filter(orders__status__in=[st.PLACED, st.PACKED, st.SHIPPED])
        return qs.distinct()


class MyOrderDetailView(generics.RetrieveAPIView):
    """GET orders/:number/ (C7). Only the customer's own orders; others give 404."""

    permission_classes = [IsCustomer]
    serializer_class = CheckoutDetailSerializer
    lookup_field = "number"

    def get_queryset(self):
        return checkout_qs().filter(user=self.request.user)


class CancelOrderView(APIView):
    """POST orders/:number/cancel/ {order?}: cancel one shop order, or every shop order still Placed."""

    permission_classes = [IsCustomer]

    def post(self, request, number):
        checkout = get_object_or_404(Checkout, number=number, user=request.user)
        raw = request.data.get("order")
        if raw in (None, ""):
            targets = checkout.orders.filter(status=st.PLACED)  # every shop order not packed yet
        else:
            order_id = record_id(raw)
            if order_id is None:
                return Response({"order": ["Unknown order."]}, status=status.HTTP_400_BAD_REQUEST)
            targets = checkout.orders.filter(pk=order_id)
        if not targets.exists():
            return Response({"detail": ["Nothing to cancel: shops have already packed these orders."]}, status=status.HTTP_400_BAD_REQUEST)
        try:
            with transaction.atomic():
                for order in targets:
                    services.change_status(order, st.CANCELLED, "customer")
        except services.OrderError as exc:
            return error(exc)
        return Response(CheckoutDetailSerializer(checkout_qs().get(pk=checkout.pk)).data)


class VendorOrderListView(generics.ListAPIView):
    """GET vendor/orders/?status=&q= : the shop's orders, Plus first, then oldest first (V5)."""

    permission_classes = [IsApprovedVendor]
    serializer_class = VendorOrderSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = Order.objects.filter(vendor=self.request.user.vendor).select_related("checkout").prefetch_related("items__product")
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("q"):
            qs = qs.filter(checkout__number__icontains=p["q"].strip())
        open_first = Case(When(status__in=[st.PLACED, st.PACKED, st.SHIPPED], then=0), default=1, output_field=IntegerField())
        return qs.order_by(open_first, "-checkout__is_plus", "placed_at")

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        rows = Order.objects.filter(vendor=request.user.vendor).values("status").annotate(n=Count("id"))
        counts = {s: 0 for s in Order.Status.values}
        counts.update({r["status"]: r["n"] for r in rows})
        response.data["counts"] = counts
        return response


class VendorOrderStatusView(APIView):
    """PATCH vendor/orders/:id/status/ {status}: move the order along the status machine."""

    permission_classes = [IsApprovedVendor]

    def patch(self, request, pk):
        order = get_object_or_404(Order, pk=pk, vendor=request.user.vendor)
        data = StatusChangeSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            order = services.change_status(order, data.validated_data["status"], "vendor")
        except services.OrderError as exc:
            return error(exc)
        order = Order.objects.select_related("checkout").prefetch_related("items__product").get(pk=order.pk)
        return Response(VendorOrderSerializer(order).data)


class AdminCouponList(generics.ListCreateAPIView):
    """GET/POST admin/coupons/ (A4)."""

    permission_classes = [IsAdmin]
    serializer_class = CouponAdminSerializer
    pagination_class = None
    queryset = Coupon.objects.all()


class AdminCouponDetail(generics.RetrieveUpdateAPIView):
    """GET/PATCH admin/coupons/:id/ (switch off with is_active=false; used coupons are never deleted)."""

    permission_classes = [IsAdmin]
    serializer_class = CouponAdminSerializer
    queryset = Coupon.objects.all()
    http_method_names = ["get", "patch"]


# ---------- refunds (orders/refunds.py) ----------

def refund_row(c):
    paid = c.payments.filter(status="completed").order_by("-verified_at").first()
    return {
        "number": c.number, "created_at": c.created_at, "customer": c.user.name or c.user.email, "email": c.user.email,
        "payment_method": c.get_payment_method_display(), "gateway_txn": paid.gateway_txn if paid else "",
        "total": c.total, "refund_amount": c.refund_amount, "refunded_amount": c.refunded_amount, "refund_due": c.refund_due,
        "refunded_at": c.refunded_at,
        "cancelled": [{"shop": o.vendor.shop_name, "total": o.total} for o in c.orders.all() if o.status == st.CANCELLED],
    }


class AdminRefundList(APIView):
    """GET admin/refunds/?status=due|done : checkouts paid online whose shop orders were cancelled."""

    permission_classes = [IsAdmin]

    def get(self, request):
        from . import refunds

        if request.query_params.get("status") == "done":
            qs = Checkout.objects.filter(refunded_amount__gt=0).order_by("-refunded_at")[:50]
        else:
            qs = refunds.due()
        qs = qs.select_related("user").prefetch_related("orders__vendor", "payments")
        return Response([refund_row(c) for c in qs])


class AdminRefundDoneView(APIView):
    """POST admin/refunds/:number/done/ : the admin has sent the money back by hand."""

    permission_classes = [IsAdmin]

    def post(self, request, number):
        from . import refunds

        checkout = get_object_or_404(Checkout, number=number)
        if checkout.refund_due <= 0:
            return Response({"detail": ["Nothing is owed back on this order."]}, status=status.HTTP_400_BAD_REQUEST)
        checkout = refunds.mark_refunded(checkout, request.user)
        checkout = Checkout.objects.select_related("user").prefetch_related("orders__vendor", "payments").get(pk=checkout.pk)
        return Response(refund_row(checkout))

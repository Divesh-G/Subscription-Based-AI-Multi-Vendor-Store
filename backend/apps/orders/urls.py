from django.urls import path

from . import views

urlpatterns = [
    path("cart/", views.CartView.as_view(), name="cart"),
    path("cart/items/<int:pk>/", views.CartItemView.as_view(), name="cart-item"),
    path("cart/coupon/", views.CartCouponView.as_view(), name="cart-coupon"),
    path("checkout/", views.CheckoutView.as_view(), name="checkout"),
    path("orders/", views.MyOrdersView.as_view(), name="orders"),
    path("orders/<str:number>/", views.MyOrderDetailView.as_view(), name="order-detail"),
    path("orders/<str:number>/cancel/", views.CancelOrderView.as_view(), name="order-cancel"),
    path("vendor/orders/", views.VendorOrderListView.as_view(), name="vendor-orders"),
    path("admin/coupons/", views.AdminCouponList.as_view(), name="admin-coupons"),
    path("admin/coupons/<int:pk>/", views.AdminCouponDetail.as_view(), name="admin-coupon"),
    path("admin/refunds/", views.AdminRefundList.as_view(), name="admin-refunds"),
    path("admin/refunds/<str:number>/done/", views.AdminRefundDoneView.as_view(), name="admin-refund-done"),
    path("vendor/orders/<int:pk>/status/", views.VendorOrderStatusView.as_view(), name="vendor-order-status"),
]

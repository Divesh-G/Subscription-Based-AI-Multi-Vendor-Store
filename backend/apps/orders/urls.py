from django.urls import path

from . import views

urlpatterns = [
    path("cart/", views.CartView.as_view(), name="cart"),
    path("cart/items/<int:pk>/", views.CartItemView.as_view(), name="cart-item"),
    path("checkout/", views.CheckoutView.as_view(), name="checkout"),
    path("orders/", views.MyOrdersView.as_view(), name="orders"),
    path("orders/<str:number>/", views.MyOrderDetailView.as_view(), name="order-detail"),
    path("orders/<str:number>/cancel/", views.CancelOrderView.as_view(), name="order-cancel"),
    path("vendor/orders/", views.VendorOrderListView.as_view(), name="vendor-orders"),
    path("vendor/orders/<int:pk>/status/", views.VendorOrderStatusView.as_view(), name="vendor-order-status"),
]

from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view(), name="auth-register"),
    path("auth/login/", views.LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/check/admin/", views.admin_check, name="check-admin"),
    path("auth/check/vendor/", views.vendor_check, name="check-vendor"),
    path("auth/check/customer/", views.customer_check, name="check-customer"),
    path("me/", views.MeView.as_view(), name="me"),
    path("me/addresses/", views.AddressListCreateView.as_view(), name="me-addresses"),
    path("locations/", views.LocationsView.as_view(), name="locations"),
]

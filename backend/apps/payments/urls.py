from django.urls import path

from . import views

urlpatterns = [
    path("payments/methods/", views.MethodsView.as_view(), name="payment-methods"),
    path("payments/khalti/callback/", views.khalti_callback, name="khalti-callback"),
    path("payments/esewa/callback/", views.esewa_callback, name="esewa-callback"),
    path("payments/esewa/failed/<str:ref>/", views.esewa_failed, name="esewa-failed"),
    path("payments/<str:provider>/initiate/", views.InitiateView.as_view(), name="payment-initiate"),
]

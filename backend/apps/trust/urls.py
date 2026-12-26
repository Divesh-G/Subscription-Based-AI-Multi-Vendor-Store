from django.urls import path

from .views import MyTrustView

urlpatterns = [path("vendor/trust-score/", MyTrustView.as_view(), name="vendor-trust")]

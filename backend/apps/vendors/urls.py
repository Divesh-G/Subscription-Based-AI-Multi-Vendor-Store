from django.urls import path

from . import views

urlpatterns = [
    path("vendors/apply/", views.VendorApplyView.as_view(), name="vendor-apply"),
    path("vendors/<slug:slug>/", views.StorefrontView.as_view(), name="storefront"),  # after vendors/apply/
    path("vendor/summary/", views.VendorSummaryView.as_view(), name="vendor-summary"),
    path("admin/vendors/", views.AdminVendorListView.as_view(), name="admin-vendors"),
    path("admin/vendors/<int:pk>/", views.AdminVendorDetailView.as_view(), name="admin-vendor-detail"),
    path("admin/vendors/<int:pk>/document/", views.AdminVendorDocumentView.as_view(), name="admin-vendor-document"),
    path("admin/vendors/<int:pk>/approve/", views.AdminVendorDecisionView.as_view(decision="approve"), name="admin-vendor-approve"),
    path("admin/vendors/<int:pk>/reject/", views.AdminVendorDecisionView.as_view(decision="reject"), name="admin-vendor-reject"),
]

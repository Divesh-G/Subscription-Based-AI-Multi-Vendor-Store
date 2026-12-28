from django.urls import path

from . import plan_views, views

urlpatterns = [
    path("vendors/apply/", views.VendorApplyView.as_view(), name="vendor-apply"),
    path("vendors/<slug:slug>/", views.StorefrontView.as_view(), name="storefront"),  # after vendors/apply/
    path("vendor/summary/", views.VendorSummaryView.as_view(), name="vendor-summary"),
    path("admin/vendors/", views.AdminVendorListView.as_view(), name="admin-vendors"),
    path("admin/vendors/<int:pk>/", views.AdminVendorDetailView.as_view(), name="admin-vendor-detail"),
    path("admin/vendors/<int:pk>/document/", views.AdminVendorDocumentView.as_view(), name="admin-vendor-document"),
    path("admin/vendors/<int:pk>/approve/", views.AdminVendorDecisionView.as_view(decision="approve"), name="admin-vendor-approve"),
    path("admin/vendors/<int:pk>/reject/", views.AdminVendorDecisionView.as_view(decision="reject"), name="admin-vendor-reject"),
    # optional vendor plans (VENDOR_PLANS_ENABLED); 404 while off
    path("vendor-plans/", plan_views.VendorPlansView.as_view(), name="vendor-plans"),
    path("vendor/plan/", plan_views.MyPlanView.as_view(), name="vendor-plan"),
    path("vendor/plan/pay/", plan_views.PayPlanView.as_view(), name="vendor-plan-pay"),
    path("admin/vendor-plans/", plan_views.AdminVendorPlanList.as_view(), name="admin-vendor-plans"),
    path("admin/vendor-plans/<int:pk>/", plan_views.AdminVendorPlanDetail.as_view(), name="admin-vendor-plan-detail"),
]

from django.urls import path

from . import views

urlpatterns = [
    path("plus/plans/", views.PlansView.as_view(), name="plus-plans"),
    path("plus/me/", views.MeView.as_view(), name="plus-me"),
    path("plus/start-trial/", views.StartTrialView.as_view(), name="plus-trial"),
    path("plus/subscribe/", views.SubscribeView.as_view(), name="plus-subscribe"),
    path("plus/cancel/", views.CancelView.as_view(), name="plus-cancel"),
    path("admin/plus-plans/", views.AdminPlanList.as_view(), name="admin-plus-plans"),
    path("admin/plus-plans/<int:pk>/", views.AdminPlanDetail.as_view(), name="admin-plus-plan"),
]

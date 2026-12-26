from django.urls import path

from . import views

urlpatterns = [
    path("vendor/classify/", views.ClassifyView.as_view(), name="classify"),
    path("admin/flags/", views.AdminFlagListView.as_view(), name="admin-flags"),
    path("admin/flags/<int:pk>/approve/", views.AdminFlagDecisionView.as_view(decision="approve"), name="admin-flag-approve"),
    path("admin/flags/<int:pk>/send-back/", views.AdminFlagDecisionView.as_view(decision="send_back"), name="admin-flag-send-back"),
]

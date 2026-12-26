from django.urls import path

from . import views

urlpatterns = [
    path("admin/summary/", views.AdminSummaryView.as_view(), name="admin-summary"),
    path("admin/algorithm-results/", views.AlgorithmResultsView.as_view(), name="algorithm-results"),
    path("admin/algorithm-results/run/", views.RunEvaluationsView.as_view(), name="algorithm-results-run"),
]

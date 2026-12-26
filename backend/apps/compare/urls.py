from django.urls import path

from . import views

urlpatterns = [
    path("products/<slug:slug>/compare/", views.CompareView.as_view(), name="compare"),
    path("vendor/products/match/", views.MatchPreviewView.as_view(), name="match-preview"),
    path("admin/matches/", views.AdminMatchListView.as_view(), name="admin-matches"),
    path("admin/matches/<int:pk>/confirm/", views.AdminMatchDecisionView.as_view(decision="confirm"), name="admin-match-confirm"),
    path("admin/matches/<int:pk>/split/", views.AdminMatchDecisionView.as_view(decision="split"), name="admin-match-split"),
]

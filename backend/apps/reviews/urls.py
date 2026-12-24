from django.urls import path

from . import views

urlpatterns = [
    path("products/<slug:slug>/reviews/", views.ProductReviewsView.as_view(), name="product-reviews"),
    path("reviews/<int:pk>/", views.MyReviewView.as_view(), name="my-review"),
    path("admin/reviews/<int:pk>/", views.AdminReviewView.as_view(), name="admin-review"),
]

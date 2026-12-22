from django.urls import path

from . import views

urlpatterns = [
    path("home/", views.HomeView.as_view(), name="home"),
    path("categories/", views.CategoryTreeView.as_view(), name="categories"),
    path("categories/<int:pk>/spec-template/", views.CategoryTemplateView.as_view(), name="category-template"),
    path("products/", views.ProductListView.as_view(), name="products"),
    path("products/<slug:slug>/", views.ProductDetailView.as_view(), name="product-detail"),
    path("vendor/products/", views.VendorProductListView.as_view(), name="vendor-products"),
    path("vendor/products/<int:pk>/", views.VendorProductDetailView.as_view(), name="vendor-product"),
    path("vendor/products/<int:pk>/images/", views.VendorProductImagesView.as_view(), name="vendor-product-images"),
    path("vendor/products/<int:pk>/images/<int:image_id>/", views.VendorProductImageDeleteView.as_view(), name="vendor-product-image"),
    path("admin/categories/", views.AdminCategoryListView.as_view(), name="admin-categories"),
    path("admin/categories/<int:pk>/", views.AdminCategoryDetailView.as_view(), name="admin-category"),
    path("admin/categories/<int:pk>/spec-template/", views.AdminSpecTemplateView.as_view(), name="admin-spec-template"),
]

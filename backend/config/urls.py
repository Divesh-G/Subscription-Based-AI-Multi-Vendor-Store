"""Root URL configuration. Every API route sits under /api/."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.vendors.urls")),
    path("api/", include("apps.reviews.urls")),
    path("api/", include("apps.compare.urls")),
    path("api/", include("apps.catalog.urls")),
    path("api/", include("apps.orders.urls")),
    path("api/", include("apps.payments.urls")),
    path("api/", include("apps.membership.urls")),
    path("api/", include("apps.search.urls")),
    path("api/", include("apps.trust.urls")),
    path("api/", include("apps.recommend.urls")),
    path("api/", include("apps.classify.urls")),
    path("api/", include("apps.evaluation.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

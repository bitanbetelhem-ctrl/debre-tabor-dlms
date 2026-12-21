"""Root URL configuration for Debre Tabor Driving License Management System."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/", include("licenses.urls")),
    # Serve uploaded media files (QR images, ID scans, receipts, exam videos)
    # in both local dev and cloud deployments when DEBUG=False.
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]

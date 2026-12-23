from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "KeshbekMarket — Django Admin (Superadmin)"
admin.site.site_title = "KeshbekMarket Admin"

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    path("", include("apps.backoffice.urls")),
    path("", include("apps.dashboard.urls")),
]

if getattr(settings, "ENABLE_DJANGO_ADMIN", False):
    urlpatterns.append(path("django-admin/", admin.site.urls))

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

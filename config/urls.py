from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from apps.accounts import views as account_views

admin.site.site_header = "KeshbekMarket — Admin Boshqaruvi"
admin.site.site_title = "KeshbekMarket Admin"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("r/<str:code>/", account_views.referral_redirect, name="referral_link"),
    path("p/<str:code>/", account_views.partner_redirect, name="partner_link"),
    path("", include("apps.accounts.urls")),
    path("", include("apps.shops.urls")),
    path("", include("apps.catalog.urls")),
    path("", include("apps.orders.urls")),
    path("", include("apps.payments.urls")),
    path("", include("apps.cashback.urls")),
    path("", include("apps.partners.urls")),
    path("", include("apps.dashboard.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

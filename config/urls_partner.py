from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from apps.accounts import views as account_views
from apps.partners import views as partner_views

urlpatterns = [
    path("i18n/", include("django.conf.urls.i18n")),
    path("", partner_views.partner_cabinet, name="partner_home"),
    path("apply/", partner_views.partner_apply, name="partner_apply"),
    path("login/", account_views.login_view, name="partner_login"),
    path("logout/", account_views.logout_view, name="partner_logout"),
    path("privacy/", account_views.privacy_view, name="partner_privacy"),
    path("offer/", account_views.offer_view, name="partner_offer"),
    path("p/<str:code>/", account_views.partner_redirect, name="partner_link"),
]

# Eski reverse() nomlari ishlashi uchun namespace aliaslar

urlpatterns += [
    path("accounts/", include(([
        path("login/", account_views.login_view, name="login"),
        path("logout/", account_views.logout_view, name="logout"),
        path("cabinet/", partner_views.partner_cabinet, name="cabinet"),
        path("privacy/", account_views.privacy_view, name="privacy"),
        path("offer/", account_views.offer_view, name="offer"),
    ], "accounts"))),
    path("", include("apps.faq.urls")),
    path("partner/", include(([
        path("apply/", partner_views.partner_apply, name="apply"),
        path("", partner_views.partner_cabinet, name="cabinet"),
    ], "partners"))),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

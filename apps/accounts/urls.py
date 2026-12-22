from django.urls import path
from . import views

app_name = "accounts"

urlpatterns = [
    path("accounts/login/", views.login_view, name="login"),
    path("accounts/logout/", views.logout_view, name="logout"),
    path("cabinet/", views.cabinet_view, name="cabinet"),
    path("privacy/", views.privacy_view, name="privacy"),
    path("offer/", views.offer_view, name="offer"),
]

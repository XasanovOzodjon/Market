from django.urls import path
from . import views

app_name = "cashback"

urlpatterns = [
    path("cabinet/cashback/", views.wallet_view, name="wallet"),
]

from django.urls import path
from . import views

app_name = "shops"

urlpatterns = [
    path("set-region/", views.set_region, name="set_region"),
    path("detect-region/", views.detect_region, name="detect_region"),
    path("shops/<slug:slug>/", views.shop_detail, name="shop_detail"),
]

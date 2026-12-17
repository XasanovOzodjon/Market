from django.urls import path
from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.home, name="home"),
    path("catalog/", views.catalog_list, name="catalog_list"),
    path("category/<slug:slug>/", views.catalog_list, name="category_detail"),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),
]

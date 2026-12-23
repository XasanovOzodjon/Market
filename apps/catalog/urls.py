from django.urls import path
from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.home, name="home"),
    path("catalog/", views.catalog_list, name="catalog_list"),
    path("category/<slug:slug>/", views.catalog_list, name="category_detail"),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),
    path("product/<slug:slug>/review/", views.product_review_submit, name="product_review_submit"),
    path("favorites/", views.favorites_list, name="favorites_list"),
    path("favorites/toggle/<int:product_id>/", views.favorite_toggle, name="favorite_toggle"),
    path("favorites/clear/", views.favorites_clear, name="favorites_clear"),
]

from django.urls import path, re_path

from . import views

app_name = "faq"

urlpatterns = [
    path("faq/", views.faq_home, name="index"),
    path("faq/search/", views.faq_search, name="search"),
    path("faq/c/<slug:category_slug>/", views.faq_category, name="category"),
    # Eslatma: feedback yo'li detail yo'lidan OLDIN turishi shart, aks holda "1/feedback" slug sifatida ushlanadi
    path("faq/q/<int:item_id>/feedback/", views.faq_feedback, name="feedback"),
    path("faq/q/<slug:category_slug>/<slug:item_slug>/", views.faq_detail, name="detail"),
    # Ko'p tilli URL lar to'g'ridan-to'g'ri real bazadagi FAQ ga ulanadi
    re_path(r"^(?P<language>uz|ru|en)/faq/?$", views.faq_home, name="home"),
]

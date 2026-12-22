from django.urls import re_path

from . import views

app_name = "faq"

urlpatterns = [
    re_path(r"^(?P<language>uz|ru|en)/faq/?$", views.faq_demo, name="home"),
]

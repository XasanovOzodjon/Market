from django.urls import path
from . import views

app_name = "partners"

urlpatterns = [
    path("partner/apply/", views.partner_apply, name="apply"),
    path("partner/", views.partner_cabinet, name="cabinet"),
]

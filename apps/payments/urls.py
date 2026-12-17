from django.urls import path
from . import views

app_name = "payments"

urlpatterns = [
    path("payments/start/<int:order_id>/", views.payment_start, name="start"),
    path("payments/<str:provider>/callback/", views.payment_webhook, name="webhook"),
]

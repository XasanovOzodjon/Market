from django.contrib import admin
from .models import DeliveryRate


@admin.register(DeliveryRate)
class DeliveryRateAdmin(admin.ModelAdmin):
    list_display = ("region", "base_price", "per_kg_price", "days_min", "days_max")
    search_fields = ("region__name",)

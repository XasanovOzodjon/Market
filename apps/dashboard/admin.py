from django.contrib import admin
from .models import AdSpend


@admin.register(AdSpend)
class AdSpendAdmin(admin.ModelAdmin):
    list_display = ("date", "channel", "amount", "note")
    list_filter = ("channel", "date")
    search_fields = ("channel", "note")

from django.contrib import admin
from .models import CashbackTransaction


@admin.register(CashbackTransaction)
class CashbackTransactionAdmin(admin.ModelAdmin):
    """Xavfsizlik: keshbek yozuvlari faqat servis funksiyalari orqali o'zgaradi."""

    list_display = (
        "id",
        "user",
        "order",
        "from_user",
        "kind",
        "status",
        "amount",
        "available_at",
        "expires_at",
        "created_at",
    )
    list_filter = ("kind", "status", "created_at")
    search_fields = ("user__phone", "order__id", "from_user__phone")
    readonly_fields = (
        "user",
        "order",
        "from_user",
        "kind",
        "status",
        "amount",
        "available_at",
        "expires_at",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

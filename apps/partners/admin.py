from django.contrib import admin
from .models import Partner, PartnerEarning
from .services import mark_earnings_paid


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ("user", "code", "status", "percent", "card_number", "created_at")
    list_filter = ("status",)
    search_fields = ("user__phone", "code", "about")
    readonly_fields = ("code", "created_at")
    actions = ["approve_partners", "reject_partners"]

    @admin.action(description="Tanlangan arizalarni tasdiqlash")
    def approve_partners(self, request, queryset):
        queryset.update(status=Partner.Status.APPROVED)

    @admin.action(description="Tanlangan arizalarni rad etish")
    def reject_partners(self, request, queryset):
        queryset.update(status=Partner.Status.REJECTED)


@admin.register(PartnerEarning)
class PartnerEarningAdmin(admin.ModelAdmin):
    list_display = ("partner", "order", "amount", "status", "available_at", "paid_at")
    list_filter = ("status", "partner")
    search_fields = ("partner__code", "partner__user__phone", "order__id")
    readonly_fields = ("partner", "order", "amount", "available_at", "paid_at", "created_at")
    actions = ["mark_as_paid"]

    @admin.action(description="To'lashga tayyor daromadlarni TO'LANGAN deb belgilash")
    def mark_as_paid(self, request, queryset):
        updated = mark_earnings_paid(queryset)
        self.message_user(request, f"{updated} ta daromad to'langan deb belgilandi.")

from django.contrib import admin
from .models import SiteSettings


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    filter_horizontal = ("auth_featured_products",)
    fields = (
        "site_tagline",
        "auth_trust_items",
        "security_tooltip_title",
        "security_tooltip_text",
        "company_name",
        "support_telegram",
        "support_phone",
        "support_hours",
        "faq_return_days",
        "auth_featured_products",
        "updated_at",
    )
    readonly_fields = ("updated_at",)

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

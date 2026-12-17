from django.contrib import admin
from .models import Order, OrderItem
from .services import mark_cancelled, mark_delivered, mark_returned, mark_shipped


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = (
        "product",
        "qty",
        "price",
        "cost",
        "cashback_percent",
        "partner_percent",
        "is_cashback_package",
    )


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    inlines = [OrderItemInline]
    list_display = (
        "id",
        "user",
        "shop",
        "region",
        "status",
        "items_total",
        "cashback_used",
        "delivery_cost",
        "total",
        "bts_tracking",
        "created_at",
    )
    list_filter = ("status", "shop", "region", "created_at")
    search_fields = ("id", "user__phone", "full_name", "phone", "bts_tracking")
    readonly_fields = (
        "items_total",
        "cashback_used",
        "delivery_cost",
        "total",
        "created_at",
        "paid_at",
        "delivered_at",
        "return_deadline",
    )
    actions = ["action_shipped", "action_delivered", "action_returned", "action_cancelled"]

    @admin.action(description="Yuborilgan (SHIPPED) deb belgilash")
    def action_shipped(self, request, queryset):
        for order in queryset:
            if order.status == Order.Status.PAID:
                mark_shipped(order)

    @admin.action(description="Yetkazilgan (DELIVERED) deb belgilash")
    def action_delivered(self, request, queryset):
        for order in queryset:
            if order.status in (Order.Status.PAID, Order.Status.SHIPPED):
                mark_delivered(order)

    @admin.action(description="Qaytarilgan (RETURNED) deb belgilash")
    def action_returned(self, request, queryset):
        for order in queryset:
            mark_returned(order)

    @admin.action(description="Bekor qilingan (CANCELLED) deb belgilash")
    def action_cancelled(self, request, queryset):
        for order in queryset:
            mark_cancelled(order)

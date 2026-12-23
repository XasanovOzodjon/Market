from django.contrib import admin
from .models import Category, Favorite, Product, ProductImage, ProductReview, ProductReviewImage


class ImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class ReviewImageInline(admin.TabularInline):
    model = ProductReviewImage
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    inlines = [ImageInline]
    list_display = (
        "name",
        "shop",
        "cost_price",
        "shipping_cost",
        "markup",
        "sale_price",
        "profit_display",
        "profit_percent_display",
        "stock",
        "is_cashback_package",
        "is_active",
    )
    list_filter = ("shop", "category", "is_cashback_package", "is_active")
    search_fields = ("name", "slug")
    readonly_fields = (
        "sale_price",
        "profit_display",
        "profit_percent_display",
        "cashback_display",
        "partner_display",
    )
    prepopulated_fields = {"slug": ("name",)}

    @admin.display(description="Foyda")
    def profit_display(self, obj):
        return obj.prices()["profit"] if obj.pk else "-"

    @admin.display(description="Foyda %")
    def profit_percent_display(self, obj):
        return f'{obj.prices()["profit_percent"]}%' if obj.pk else "-"

    @admin.display(description="Keshbek")
    def cashback_display(self, obj):
        return obj.prices()["cashback"] if obj.pk else "-"

    @admin.display(description="Partnyor")
    def partner_display(self, obj):
        return obj.prices()["partner"] if obj.pk else "-"


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    search_fields = ("user__phone", "product__name")
    raw_id_fields = ("user", "product")


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    inlines = [ReviewImageInline]
    list_display = ("product", "user", "rating", "is_approved", "created_at")
    list_filter = ("rating", "is_approved")
    search_fields = ("product__name", "user__phone", "pros", "cons", "comment")
    raw_id_fields = ("user", "product")

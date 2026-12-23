from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import OTPBlockedIP, PhoneOTP, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "phone",
        "username",
        "first_name",
        "last_name",
        "region",
        "referral_code",
        "referred_by",
        "partner",
        "is_staff",
    )
    list_filter = ("is_staff", "is_active", "region")
    search_fields = ("phone", "username", "first_name", "last_name", "referral_code")
    ordering = ("-date_joined",)
    readonly_fields = ("referral_code", "date_joined", "last_login")

    fieldsets = (
        (None, {"fields": ("phone", "password")}),
        (
            "Shaxsiy ma'lumotlar",
            {
                "fields": (
                    "username",
                    "first_name",
                    "last_name",
                    "email",
                    "avatar",
                    "passport_series",
                    "birth_date",
                    "gender",
                    "region",
                    "address",
                    "work_address",
                )
            },
        ),
        ("Referal va partnyor", {"fields": ("referral_code", "referred_by", "partner")}),
        ("Huquqlar", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Sanalar", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("phone", "username", "password", "region", "referred_by", "partner"),
            },
        ),
    )


@admin.register(PhoneOTP)
class PhoneOTPAdmin(admin.ModelAdmin):
    list_display = ("phone", "code", "attempts", "is_used", "created_at", "expires_at")
    list_filter = ("is_used",)
    search_fields = ("phone",)
    readonly_fields = ("phone", "code", "attempts", "is_used", "created_at", "expires_at")


@admin.register(OTPBlockedIP)
class OTPBlockedIPAdmin(admin.ModelAdmin):
    """Bloklangan IP manzillarni ko'rish va zarur bo'lsa blokdan chiqarish."""

    list_display = ("ip", "blocked_until", "reason", "created_at")
    search_fields = ("ip", "reason")
    readonly_fields = ("created_at",)

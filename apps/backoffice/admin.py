from django.contrib import admin
from .models import AuditLog, LoginAttempt, Role, StaffProfile


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_system", "updated_at")
    search_fields = ("name", "code")
    prepopulated_fields = {"code": ("name",)}


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "totp_enabled", "last_login_ip", "updated_at")
    list_filter = ("role", "totp_enabled")
    search_fields = ("user__phone",)


@admin.register(LoginAttempt)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ("phone", "ip", "kind", "succeeded", "created_at")
    list_filter = ("kind", "succeeded")
    search_fields = ("phone", "ip")
    readonly_fields = ("phone", "ip", "kind", "succeeded", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor_phone", "action", "object_type", "object_repr", "ip")
    list_filter = ("action", "object_type")
    search_fields = ("actor_phone", "object_repr", "ip")
    readonly_fields = (
        "actor",
        "actor_phone",
        "action",
        "object_type",
        "object_id",
        "object_repr",
        "changes",
        "ip",
        "user_agent",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import models
from django.utils.translation import gettext_lazy as _


class Role(models.Model):
    """RBAC roli: har bir bo'limga ruxsatlar ro'yxati JSON ko'rinishida."""

    name = models.CharField("Rol nomi", max_length=80)
    code = models.SlugField("Kod", unique=True)
    description = models.TextField("Tavsif", blank=True)
    is_system = models.BooleanField("Tizim roli", default=False)
    permissions = models.JSONField("Ruxsatlar", default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Rol"
        verbose_name_plural = "Rollar"

    def has_perm(self, module: str, action: str) -> bool:
        if self.code == "superadmin":
            return True
        if "*" in self.permissions:
            all_actions = self.permissions.get("*") or []
            if "*" in all_actions or action in all_actions:
                return True
        module_actions = self.permissions.get(module) or []
        return "*" in module_actions or action in module_actions

    def __str__(self):
        return self.name


class StaffProfile(models.Model):
    """Xodimning admin panel profili, roli va 2FA sozlamalari."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="staff_profile",
        verbose_name="Foydalanuvchi",
    )
    role = models.ForeignKey(
        Role,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="staff_members",
        verbose_name="Rol",
    )
    totp_secret = models.CharField("TOTP kalit", max_length=64, blank=True)
    totp_enabled = models.BooleanField("2FA yoqilgan", default=False)
    last_login_ip = models.GenericIPAddressField("Oxirgi kirish IP", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Xodim profili"
        verbose_name_plural = "Xodim profillari"

    def __str__(self):
        role_name = self.role.name if self.role else "Rolsiz"
        return f"{self.user.phone} ({role_name})"


class LoginAttempt(models.Model):
    """Admin panelga kirish urinishlarini rate-limit qilish uchun jurnal."""

    phone = models.CharField(max_length=32, db_index=True)
    ip = models.GenericIPAddressField(null=True, blank=True, db_index=True)
    succeeded = models.BooleanField(default=False)
    kind = models.CharField(max_length=16, default="password")  # password | 2fa
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Kirish urinishi"
        verbose_name_plural = "Kirish urinishlari"


class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionDenied(_("Audit jurnali yozuvlarini tahrirlash taqiqlangan."))

    def delete(self):
        raise PermissionDenied(_("Audit jurnali yozuvlarini o'chirish taqiqlangan."))


class AuditLogManager(models.Manager.from_queryset(AuditLogQuerySet)):
    pass


class AuditLog(models.Model):
    """O'zgartirib va o'chirib bo'lmaydigan audit jurnali."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="audit_logs",
        verbose_name="Bajaruvchi",
    )
    actor_phone = models.CharField("Bajaruvchi telefoni", max_length=32, blank=True)
    action = models.CharField("Amal", max_length=64, db_index=True)
    object_type = models.CharField("Obyekt turi", max_length=64, blank=True, db_index=True)
    object_id = models.CharField("Obyekt ID", max_length=64, blank=True)
    object_repr = models.CharField("Obyekt", max_length=255, blank=True)
    changes = models.JSONField("O'zgarishlar (nima edi -> nima bo'ldi)", default=dict, blank=True)
    ip = models.GenericIPAddressField("IP manzil", null=True, blank=True)
    user_agent = models.CharField("Qurilma / Brauzer", max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = AuditLogManager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Audit jurnali"
        verbose_name_plural = "Audit jurnallari"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionDenied(_("Audit jurnali yozuvlarini tahrirlash taqiqlangan."))
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionDenied(_("Audit jurnali yozuvlarini o'chirish taqiqlangan."))

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} | {self.actor_phone or '-'} | {self.action}"

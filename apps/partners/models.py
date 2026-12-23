import secrets
from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


def gen_partner_code():
    return "P" + secrets.token_urlsafe(5)[:7].upper()


class Partner(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", _("Ariza ko'rib chiqilmoqda")
        APPROVED = "approved", _("Tasdiqlangan")
        REJECTED = "rejected", _("Rad etilgan")

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="partner_profile",
        verbose_name="Foydalanuvchi",
    )
    status = models.CharField(
        "Holat", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    code = models.CharField(
        "Partnyor kodi", max_length=12, unique=True, default=gen_partner_code
    )
    about = models.TextField("Ariza matni (qanday tarqatadi?)")
    card_number = models.CharField("Karta raqami", max_length=20, blank=True)
    percent = models.DecimalField(
        "Foiz", max_digits=4, decimal_places=1, default=Decimal("7")
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Partnyor"
        verbose_name_plural = "Partnyorlar"

    def __str__(self):
        return f"{self.user.phone} ({self.code} - {self.get_status_display()})"


class PartnerEarning(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", _("Kutilmoqda")
        AVAILABLE = "available", _("To'lashga tayyor")
        PAID = "paid", _("To'langan")
        CANCELLED = "cancelled", _("Bekor qilingan")

    partner = models.ForeignKey(
        Partner,
        on_delete=models.CASCADE,
        related_name="earnings",
        verbose_name="Partnyor",
    )
    order = models.OneToOneField(
        "orders.Order", on_delete=models.CASCADE, verbose_name="Buyurtma"
    )
    amount = models.DecimalField("Summa", max_digits=12, decimal_places=0)
    status = models.CharField(
        "Holat", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    available_at = models.DateTimeField("Tayyor bo'lish vaqti", null=True, blank=True)
    paid_at = models.DateTimeField("To'langan vaqti", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Partnyor daromadi"
        verbose_name_plural = "Partnyor daromadlari"

    def __str__(self):
        return f"{self.partner.code} | Order #{self.order_id} | {self.amount}"

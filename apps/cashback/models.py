from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class CashbackTransaction(models.Model):
    class Kind(models.TextChoices):
        EARN = "earn", _("Tushgan")
        SPEND = "spend", _("Ishlatilgan")
        EXPIRE = "expire", _("Muddati o'tgan")

    class Status(models.TextChoices):
        PENDING = "pending", _("Kutilmoqda (qaytarish muddati)")
        AVAILABLE = "available", _("Ishlatish mumkin")
        CANCELLED = "cancelled", _("Bekor qilingan")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="cashback_tx",
        verbose_name="Foydalanuvchi",
    )
    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.CASCADE,
        related_name="cashback_tx",
        verbose_name="Buyurtma",
    )
    from_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        verbose_name="Kimning xarididan",
    )
    kind = models.CharField("Turi", max_length=8, choices=Kind.choices)
    status = models.CharField(
        "Holati", max_length=10, choices=Status.choices, default=Status.PENDING
    )
    amount = models.DecimalField("Summa", max_digits=12, decimal_places=0)
    available_at = models.DateTimeField("Tayyor bo'lish vaqti", null=True, blank=True)
    expires_at = models.DateTimeField("Amal qilish muddati", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Keshbek tranzaksiya")
        verbose_name_plural = _("Keshbek tranzaksiyalar")

    def __str__(self):
        return f"{self.user} | {self.get_kind_display()} | {self.amount} ({self.status})"

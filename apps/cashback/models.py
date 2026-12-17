from django.conf import settings
from django.db import models


class CashbackTransaction(models.Model):
    class Kind(models.TextChoices):
        EARN = "earn", "Tushgan"
        SPEND = "spend", "Ishlatilgan"
        EXPIRE = "expire", "Muddati o'tgan"

    class Status(models.TextChoices):
        PENDING = "pending", "Kutilmoqda (qaytarish muddati)"
        AVAILABLE = "available", "Ishlatish mumkin"
        CANCELLED = "cancelled", "Bekor qilingan"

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
        verbose_name = "Keshbek tranzaksiya"
        verbose_name_plural = "Keshbek tranzaksiyalar"

    def __str__(self):
        return f"{self.user} | {self.get_kind_display()} | {self.amount} ({self.status})"

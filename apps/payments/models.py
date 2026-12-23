from django.db import models
from django.utils.translation import gettext_lazy as _


class Payment(models.Model):
    class Provider(models.TextChoices):
        CLICK = "click", "Click"
        PAYME = "payme", "Payme"
        UZUM = "uzum", "Uzum Bank"

    class Status(models.TextChoices):
        PENDING = "pending", _("Kutilmoqda")
        SUCCESS = "success", _("Muvaffaqiyatli")
        FAILED = "failed", _("Xato")
        CANCELLED = "cancelled", _("Bekor qilingan")

    order = models.ForeignKey(
        "orders.Order",
        on_delete=models.CASCADE,
        related_name="payments",
        verbose_name="Buyurtma",
    )
    provider = models.CharField("To'lov tizimi", max_length=16, choices=Provider.choices)
    amount = models.DecimalField("Summa", max_digits=12, decimal_places=0)
    status = models.CharField(
        "Holat", max_length=12, choices=Status.choices, default=Status.PENDING
    )
    transaction_id = models.CharField("Tranzaksiya ID", max_length=120, blank=True, db_index=True)
    raw_payload = models.JSONField("Xom javob", default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "To'lov"
        verbose_name_plural = "To'lovlar"

    def __str__(self):
        return f"{self.get_provider_display()} | Order #{self.order_id} | {self.amount} ({self.status})"

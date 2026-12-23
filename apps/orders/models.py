from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Order(models.Model):
    class Status(models.TextChoices):
        NEW = "new", _("Yangi (to'lanmagan)")
        PAID = "paid", _("To'langan")
        SHIPPED = "shipped", _("Yuborilgan")
        DELIVERED = "delivered", _("Yetkazilgan")
        RETURNED = "returned", _("Qaytarilgan")
        CANCELLED = "cancelled", _("Bekor qilingan")

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="orders",
        verbose_name="Mijoz",
    )
    shop = models.ForeignKey(
        "shops.Shop", on_delete=models.PROTECT, verbose_name="Do'kon"
    )
    region = models.ForeignKey(
        "shops.Region", on_delete=models.PROTECT, verbose_name="Viloyat"
    )
    status = models.CharField(
        "Holat", max_length=12, choices=Status.choices, default=Status.NEW
    )

    items_total = models.DecimalField(
        "Tovarlar jami", max_digits=12, decimal_places=0, default=0
    )
    cashback_used = models.DecimalField(
        "Ishlatilgan keshbek", max_digits=12, decimal_places=0, default=0
    )
    delivery_cost = models.DecimalField(
        "Pochta puli (BTS)", max_digits=12, decimal_places=0, default=0
    )
    total = models.DecimalField(
        "To'lanadigan summa", max_digits=12, decimal_places=0, default=0
    )

    full_name = models.CharField("F.I.Sh", max_length=120)
    phone = models.CharField("Telefon", max_length=20)
    address = models.TextField("Manzil")
    bts_tracking = models.CharField("BTS treking raqam", max_length=60, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    return_deadline = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Buyurtma")
        verbose_name_plural = _("Buyurtmalar")

    def __str__(self):
        return _("Buyurtma #%(id)s (%(status)s)") % {"id": self.pk, "status": self.get_status_display()}


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order, on_delete=models.CASCADE, related_name="items", verbose_name="Buyurtma"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, verbose_name="Tovar"
    )
    qty = models.PositiveIntegerField("Soni", default=1)
    # Buyurtma paytidagi narxlar saqlanadi
    price = models.DecimalField("Narx", max_digits=12, decimal_places=0)
    cost = models.DecimalField("Tannarx", max_digits=12, decimal_places=0)
    cashback_percent = models.DecimalField(
        "Keshbek %", max_digits=4, decimal_places=1, default=0
    )
    partner_percent = models.DecimalField(
        "Partnyor %", max_digits=4, decimal_places=1, default=0
    )
    is_cashback_package = models.BooleanField("Keshbek paketi", default=False)

    class Meta:
        verbose_name = "Buyurtma tarkibi"
        verbose_name_plural = "Buyurtma tarkiblari"

    @property
    def line_total(self):
        return self.price * self.qty

    def __str__(self):
        return f"{self.product.name} x {self.qty}"

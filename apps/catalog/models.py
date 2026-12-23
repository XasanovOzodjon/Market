from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import Q
from .pricing import calc_prices


class Category(models.Model):
    name = models.CharField("Nomi", max_length=100)
    slug = models.SlugField("Slug", unique=True)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="children",
        verbose_name="Ota kategoriya",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Kategoriya"
        verbose_name_plural = "Kategoriyalar"

    def __str__(self):
        return self.name


class ProductQuerySet(models.QuerySet):
    def active(self):
        return self.filter(is_active=True, shop__is_active=True)

    def for_region(self, region):
        if region is None:
            return self
        return self.filter(
            Q(shop__delivers_everywhere=True) | Q(shop__regions=region)
        ).distinct()


class Product(models.Model):
    shop = models.ForeignKey(
        "shops.Shop",
        on_delete=models.CASCADE,
        related_name="products",
        verbose_name="Do'kon",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="products",
        verbose_name="Kategoriya",
    )
    name = models.CharField("Nomi", max_length=200)
    slug = models.SlugField("Slug", unique=True)
    description = models.TextField("Tavsif", blank=True)

    cost_price = models.DecimalField("Asl narx", max_digits=12, decimal_places=0)
    shipping_cost = models.DecimalField(
        "Dostavka (Xitoydan)", max_digits=12, decimal_places=0, default=0
    )
    markup = models.DecimalField(
        "Necha baravar", max_digits=4, decimal_places=2, default=Decimal("1.80")
    )
    sale_price = models.DecimalField(
        "Sotuv narxi", max_digits=12, decimal_places=0, editable=False
    )

    is_cashback_package = models.BooleanField("Keshbek paketi", default=False)
    cashback_percent = models.DecimalField(
        "Keshbek %", max_digits=4, decimal_places=1, default=Decimal("10")
    )
    partner_percent = models.DecimalField(
        "Partnyor %", max_digits=4, decimal_places=1, default=Decimal("7")
    )

    stock = models.PositiveIntegerField("Qoldiq", default=0)
    weight_grams = models.PositiveIntegerField("Og'irligi (gramm)", default=500)
    is_active = models.BooleanField("Faol", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Tovar"
        verbose_name_plural = "Tovarlar"

    def prices(self):
        cb = self.cashback_percent if self.is_cashback_package else Decimal("0")
        round_step = getattr(settings, "ROUND_PRICE_STEP", 1000)
        return calc_prices(
            self.cost_price,
            self.shipping_cost,
            self.markup,
            cb,
            self.partner_percent,
            round_step=round_step,
        )

    @property
    def main_image(self):
        return self.images.order_by("order", "id").first()

    def save(self, *args, **kwargs):
        self.sale_price = self.prices()["sale_price"]
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField("Rasm", upload_to="products/")
    order = models.PositiveSmallIntegerField("Tartib", default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name = "Tovar rasmi"
        verbose_name_plural = "Tovar rasmlari"


class Favorite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="favorites",
        verbose_name="Foydalanuvchi",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="favorited_by",
        verbose_name="Tovar",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Sevimli tovar"
        verbose_name_plural = "Sevimli tovarlar"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "product"],
                name="unique_user_favorite_product",
            )
        ]

    def __str__(self):
        return f"{self.user} → {self.product}"

from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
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
    sku = models.CharField("Artikul (SKU)", max_length=40, blank=True, default="")
    old_price = models.DecimalField(
        "Eski narx (chegirma uchun)", max_digits=12, decimal_places=0, null=True, blank=True
    )
    warranty_months = models.PositiveSmallIntegerField("Kafolat (oy)", default=0)
    color_name = models.CharField("Rang nomi", max_length=60, blank=True, default="")
    color_group = models.CharField(
        "Rang guruhi kodi",
        max_length=80,
        blank=True,
        default="",
        db_index=True,
        help_text="Bir xil kodli faol tovarlar rang variantlari sifatida bog'lanadi.",
    )
    sizes_info = models.TextField("O'lchamlar haqida", blank=True, default="")
    characteristics = models.TextField(
        "Xususiyatlar (har qatorda: Nomi: Qiymat)", blank=True, default=""
    )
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

    @property
    def display_sku(self) -> str:
        # Artikul kiritilmagan bo'lsa, barqaror KM000001 formatidan foydalanamiz
        if self.sku:
            return self.sku
        return f"KM{self.pk:06d}" if self.pk else ""

    @property
    def discount_percent(self) -> int:
        # Faqat haqiqiy eski narx sotuv narxidan katta bo'lgandagina chegirma foizi chiqadi
        if self.old_price and self.sale_price and self.old_price > self.sale_price:
            return int(round((self.old_price - self.sale_price) * Decimal("100") / self.old_price))
        return 0

    @property
    def parsed_characteristics(self) -> list[tuple[str, str]]:
        # "Material: Paxta" ko'rinishidagi qatorlarni jadval juftliklariga ajratamiz
        rows: list[tuple[str, str]] = []
        for raw in (self.characteristics or "").splitlines():
            line = raw.strip()
            if not line or ":" not in line:
                continue
            key, val = line.split(":", 1)
            key, val = key.strip(), val.strip()
            if key and val:
                rows.append((key, val))
        return rows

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


class ProductReview(models.Model):
    """Mijozlarning tovar haqidagi haqiqiy sharhlari va baholari."""

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="reviews",
        verbose_name=_("Tovar"),
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="product_reviews",
        verbose_name=_("Foydalanuvchi"),
    )
    rating = models.PositiveSmallIntegerField(
        _("Baho"),
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    pros = models.CharField(_("Afzalliklari"), max_length=300, blank=True)
    cons = models.CharField(_("Kamchiliklari"), max_length=300, blank=True)
    comment = models.TextField(_("Izoh"), blank=True)
    is_approved = models.BooleanField(_("Ko'rinadi"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("Tovar sharhi")
        verbose_name_plural = _("Tovar sharhlari")
        constraints = [
            models.UniqueConstraint(
                fields=["user", "product"],
                name="unique_user_product_review",
            )
        ]

    @property
    def masked_author(self) -> str:
        # Shaxsiy ma'lumotlarni himoyalash uchun ism qisqartiriladi (masalan: "A***")
        first = (getattr(self.user, "first_name", "") or "").strip()
        if first:
            return f"{first[0]}***"
        return "***"

    def __str__(self):
        return f"{self.product} ({self.rating}/5)"


class ProductReviewImage(models.Model):
    """Sharhga biriktirilgan mijoz suratlari."""

    review = models.ForeignKey(
        ProductReview,
        on_delete=models.CASCADE,
        related_name="images",
        verbose_name=_("Sharh"),
    )
    image = models.ImageField(_("Rasm"), upload_to="reviews/")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        verbose_name = _("Sharh rasmi")
        verbose_name_plural = _("Sharh rasmlari")

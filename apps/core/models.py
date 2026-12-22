from django.db import models


class SiteSettings(models.Model):
    """Admin paneldan boshqariladigan sayt sozlamalari (singleton, pk=1)."""

    site_tagline = models.CharField(
        "Sayt shiori",
        max_length=160,
        default="Sifatli tovarlar va 100% keshbek",
    )
    auth_trust_items = models.CharField(
        "Kirish sahifasi va footer pastki yozuvi",
        max_length=255,
        default="Click • Payme • Uzum Bank • BTS Pochta",
        help_text="To'lov va yetkazish xizmatlari (masalan: Click • Payme • Uzum Bank • BTS Pochta)",
    )
    security_tooltip_title = models.CharField(
        "Xavfsizlik izohi sarlavhasi",
        max_length=100,
        default="Himoyalangan ulanish",
    )
    security_tooltip_text = models.TextField(
        "Xavfsizlik izohi matni",
        default="Barcha ulanishlar shifrlangan va shaxsiy ma'lumotlaringiz zamonaviy xavfsizlik choralari bilan himoyalangan.",
    )
    auth_featured_products = models.ManyToManyField(
        "catalog.Product",
        blank=True,
        related_name="+",
        verbose_name="Kirish sahifasidagi reklama tovarlar (2-slayd)",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Sayt sozlamalari"
        verbose_name_plural = "Sayt sozlamalari"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return "Sayt sozlamalari"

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
    # FAQ va qo'llab-quvvatlash uchun dinamik o'zgaruvchilar (bo'sh bo'lsa bo'sh chiqadi)
    company_name = models.CharField("Kompaniya nomi", max_length=160, blank=True, default="")
    support_telegram = models.CharField("Qo'llab-quvvatlash Telegram", max_length=120, blank=True, default="")
    support_phone = models.CharField("Qo'llab-quvvatlash telefoni", max_length=40, blank=True, default="")
    support_hours = models.CharField("Ish vaqti", max_length=120, blank=True, default="")
    faq_return_days = models.CharField("Qaytarish muddati (kun)", max_length=20, blank=True, default="")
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

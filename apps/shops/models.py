from django.db import models


class Region(models.Model):
    name = models.CharField("Viloyat nomi", max_length=80)
    code = models.SlugField("Kod", unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Viloyat"
        verbose_name_plural = "Viloyatlar"

    def __str__(self):
        return self.name


class Shop(models.Model):
    name = models.CharField("Do'kon nomi", max_length=120)
    slug = models.SlugField("Slug", unique=True)
    logo = models.ImageField("Logo", upload_to="shops/", blank=True)
    description = models.TextField("Tavsif", blank=True)
    is_active = models.BooleanField("Faol", default=True)
    delivers_everywhere = models.BooleanField("Butun O'zbekistonga yetkazadi", default=False)
    regions = models.ManyToManyField(Region, blank=True, verbose_name="Yetkazish hududlari")

    class Meta:
        ordering = ["name"]
        verbose_name = "Do'kon"
        verbose_name_plural = "Do'konlar"

    def delivers_to(self, region) -> bool:
        if self.delivers_everywhere:
            return True
        if region is None:
            return False
        return self.regions.filter(pk=region.pk).exists()

    def __str__(self):
        return self.name

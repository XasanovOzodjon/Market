from django.db import models


class DeliveryRate(models.Model):
    """BTS tarifi viloyat bo'yicha."""

    region = models.OneToOneField(
        "shops.Region", on_delete=models.CASCADE, verbose_name="Viloyat"
    )
    base_price = models.DecimalField(
        "1 kg gacha narxi", max_digits=10, decimal_places=0
    )
    per_kg_price = models.DecimalField(
        "Har keyingi kg narxi", max_digits=10, decimal_places=0
    )
    days_min = models.PositiveSmallIntegerField("Kamida (kun)", default=2)
    days_max = models.PositiveSmallIntegerField("Ko'pi bilan (kun)", default=5)

    class Meta:
        ordering = ["region__name"]
        verbose_name = "BTS tarifi"
        verbose_name_plural = "BTS tariflari"

    def cost_for(self, weight_grams: int):
        kg = max(1, -(-int(weight_grams) // 1000))
        return self.base_price + self.per_kg_price * (kg - 1)

    def __str__(self):
        return f"{self.region.name}: {self.base_price} so'm (+{self.per_kg_price}/kg)"

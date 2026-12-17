from django.db import models


class AdSpend(models.Model):
    date = models.DateField("Sana")
    channel = models.CharField("Kanal", max_length=80, default="Telegram/Instagram")
    amount = models.DecimalField("Summa", max_digits=12, decimal_places=0)
    note = models.CharField("Izoh", max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]
        verbose_name = "Reklama xarajati"
        verbose_name_plural = "Reklama xarajatlari"

    def __str__(self):
        return f"{self.date} | {self.channel} | {self.amount}"

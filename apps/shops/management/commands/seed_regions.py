from django.core.management.base import BaseCommand
from apps.delivery.models import DeliveryRate
from apps.shops.models import Region

UZBEKISTAN_REGIONS = [
    ("Toshkent shahri", "toshkent-shahri", 20000, 5000, 1, 2),
    ("Toshkent viloyati", "toshkent-viloyati", 25000, 6000, 1, 3),
    ("Samarqand viloyati", "samarqand", 30000, 7000, 2, 4),
    ("Buxoro viloyati", "buxoro", 35000, 8000, 2, 5),
    ("Andijon viloyati", "andijon", 32000, 7500, 2, 4),
    ("Farg'ona viloyati", "fargona", 32000, 7500, 2, 4),
    ("Namangan viloyati", "namangan", 32000, 7500, 2, 4),
    ("Qashqadaryo viloyati", "qashqadaryo", 35000, 8000, 2, 5),
    ("Surxondaryo viloyati", "surxondaryo", 38000, 8500, 3, 5),
    ("Xorazm viloyati", "xorazm", 40000, 9000, 3, 5),
    ("Navoiy viloyati", "navoiy", 33000, 7500, 2, 4),
    ("Jizzax viloyati", "jizzax", 28000, 6500, 2, 3),
    ("Sirdaryo viloyati", "sirdaryo", 27000, 6500, 1, 3),
    ("Qoraqalpog'iston Respublikasi", "qoraqalpogiston", 42000, 9500, 3, 6),
]


class Command(BaseCommand):
    help = "O'zbekiston viloyatlari va boshlang'ich BTS tariflarini bazaga kiritadi."

    def handle(self, *args, **options):
        created_regions = 0
        created_rates = 0
        for name, code, base_price, per_kg, d_min, d_max in UZBEKISTAN_REGIONS:
            region, r_created = Region.objects.get_or_create(
                code=code, defaults={"name": name}
            )
            if r_created:
                created_regions += 1
            _, rate_created = DeliveryRate.objects.get_or_create(
                region=region,
                defaults={
                    "base_price": base_price,
                    "per_kg_price": per_kg,
                    "days_min": d_min,
                    "days_max": d_max,
                },
            )
            if rate_created:
                created_rates += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Tayyor: {created_regions} ta yangi viloyat, {created_rates} ta BTS tarifi qo'shildi."
            )
        )

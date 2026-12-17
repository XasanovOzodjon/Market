from decimal import Decimal
from django.core.management import call_command
from django.core.management.base import BaseCommand
from apps.catalog.models import Category, Product
from apps.shops.models import Region, Shop


class Command(BaseCommand):
    help = "Namuna do'konlar, kategoriyalar va tovarlarni bazaga kiritadi."

    def handle(self, *args, **options):
        call_command("seed_regions")

        toshkent = Region.objects.filter(code="toshkent-shahri").first()
        samarqand = Region.objects.filter(code="samarqand").first()
        buxoro = Region.objects.filter(code="buxoro").first()

        shop_uz, _ = Shop.objects.get_or_create(
            slug="xitoy-global",
            defaults={
                "name": "Xitoy Global",
                "description": "Butun O'zbekiston bo'ylab to'g'ridan-to'g'ri yetkazish",
                "delivers_everywhere": True,
                "is_active": True,
            },
        )
        shop_tash, _ = Shop.objects.get_or_create(
            slug="toshkent-ekspress",
            defaults={
                "name": "Toshkent Ekspress",
                "description": "Toshkent va Samarqand uchun tezkor do'kon",
                "delivers_everywhere": False,
                "is_active": True,
            },
        )
        for r in (toshkent, samarqand, buxoro):
            if r:
                shop_tash.regions.add(r)

        cats = {}
        for name, slug in [
            ("Elektronika", "elektronika"),
            ("Uy-ro'zg'or", "uy-rozgor"),
            ("Aksessuarlar", "aksessuarlar"),
            ("Go'zallik", "gozallik"),
        ]:
            cats[slug], _ = Category.objects.get_or_create(
                slug=slug, defaults={"name": name}
            )

        demo_products = [
            (
                shop_uz,
                cats["elektronika"],
                "Smart Soat Ultra Pro (Keshbek Paketi)",
                "smart-soat-ultra-pro-paket",
                Decimal("80000"),
                Decimal("20000"),
                Decimal("1.80"),
                True,
                450,
                25,
                "AMOLED ekran, qo'ng'iroq funksiyasi va 7 kunlik batareya. Do'stingiz sotib olsa 10% keshbek!",
            ),
            (
                shop_uz,
                cats["elektronika"],
                "TWS Simiz Quloqchin Pro (Keshbek Paketi)",
                "tws-quloqchin-pro-paket",
                Decimal("65000"),
                Decimal("15000"),
                Decimal("1.80"),
                True,
                300,
                40,
                "Shovqin bosish (ANC) va tez quvvatlash qutisi bilan.",
            ),
            (
                shop_uz,
                cats["uy-rozgor"],
                "Portativ Mini Blender (Keshbek Paketi)",
                "portativ-mini-blender-paket",
                Decimal("90000"),
                Decimal("25000"),
                Decimal("1.80"),
                True,
                650,
                18,
                "USB orqali quvvatlanadi, kokteyl va smuzilar uchun qulay.",
            ),
            (
                shop_uz,
                cats["gozallik"],
                "LED Makiyaj Oynasi Sensorli (Keshbek Paketi)",
                "led-makiyaj-oynasi-paket",
                Decimal("70000"),
                Decimal("20000"),
                Decimal("1.80"),
                True,
                700,
                12,
                "3 xil yorug'lik rejimi va USB zaryad.",
            ),
            (
                shop_uz,
                cats["aksessuarlar"],
                "MagSafe Quvvatlovchi PowerBank 10000mAh",
                "magsafe-powerbank-10000",
                Decimal("110000"),
                Decimal("20000"),
                Decimal("1.75"),
                False,
                280,
                30,
                "Magnitli tezkor quvvatlash, Type-C 20W.",
            ),
            (
                shop_tash,
                cats["uy-rozgor"],
                "Aqlli Termos Harorat Ko'rsatkichli 500ml",
                "aqlli-termos-500ml",
                Decimal("45000"),
                Decimal("15000"),
                Decimal("1.80"),
                False,
                400,
                4,
                "LED ekran orqali suv haroratini ko'rsatadi, zanglamaydigan po'lat.",
            ),
        ]

        created = 0
        for (
            shop,
            cat,
            name,
            slug,
            cost,
            ship,
            markup,
            is_pkg,
            weight,
            stock,
            desc,
        ) in demo_products:
            _, p_created = Product.objects.get_or_create(
                slug=slug,
                defaults={
                    "shop": shop,
                    "category": cat,
                    "name": name,
                    "description": desc,
                    "cost_price": cost,
                    "shipping_cost": ship,
                    "markup": markup,
                    "is_cashback_package": is_pkg,
                    "weight_grams": weight,
                    "stock": stock,
                    "is_active": True,
                },
            )
            if p_created:
                created += 1

        self.stdout.write(
            self.style.SUCCESS(f"Demo ma'lumotlar tayyor: {created} ta yangi tovar qo'shildi.")
        )

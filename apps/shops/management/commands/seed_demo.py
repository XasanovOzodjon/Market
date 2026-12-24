from decimal import Decimal
from pathlib import Path
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from apps.catalog.models import Category, Product, ProductImage
from apps.shops.models import Region, Shop


class Command(BaseCommand):
    help = "Namuna do'konlar, kategoriyalar, rasmlar va tovarlarni bazaga kiritadi."

    def handle(self, *args, **options):
        call_command("seed_regions")

        toshkent = Region.objects.filter(code="toshkent-shahri").first()
        toshkent_vil = Region.objects.filter(code="toshkent-viloyati").first()
        samarqand = Region.objects.filter(code="samarqand").first()
        buxoro = Region.objects.filter(code="buxoro").first()

        # Ommaviy saytda taqiqlangan so'zlarsiz toza do'kon nomlari
        shop_markaz, _ = Shop.objects.get_or_create(
            slug="markaz-market",
            defaults={
                "name": "Markaz Market",
                "description": "Butun O'zbekiston bo'ylab sifatli va tezkor yetkazib berish",
                "delivers_everywhere": True,
                "is_active": True,
            },
        )
        shop_texno, _ = Shop.objects.get_or_create(
            slug="smart-texno",
            defaults={
                "name": "Smart Texno",
                "description": "Zamonaviy elektronika va aqlli gadjetlar do'koni",
                "delivers_everywhere": True,
                "is_active": True,
            },
        )
        shop_uy, _ = Shop.objects.get_or_create(
            slug="uy-qulaylik",
            defaults={
                "name": "Uy Qulaylik",
                "description": "Uy-ro'zg'or va oshxona uchun qulay zamonaviy jihozlar",
                "delivers_everywhere": True,
                "is_active": True,
            },
        )
        shop_tash, _ = Shop.objects.get_or_create(
            slug="toshkent-ekspress",
            defaults={
                "name": "Toshkent Ekspress",
                "description": "Toshkent, Samarqand va Buxoro uchun tezkor yetkazish",
                "delivers_everywhere": False,
                "is_active": True,
            },
        )
        for r in (toshkent, toshkent_vil, samarqand, buxoro):
            if r:
                shop_tash.regions.add(r)

        # Kategoriyalarni yaratamiz
        cats = {}
        for name, slug in [
            ("Elektronika", "elektronika"),
            ("Uy-ro'zg'or", "uy-rozgor"),
            ("Aksessuarlar", "aksessuarlar"),
            ("Go'zallik", "gozallik"),
            ("Kichik texnika", "kichik-texnika"),
        ]:
            cats[slug], _ = Category.objects.get_or_create(
                slug=slug, defaults={"name": name}
            )

        # 5 ta keshbek paketi + 5 ta oddiy tovar (keng ekranda 5 ustunli setkani to'liq to'ldiradi)
        demo_products = [
            {
                "shop": shop_texno,
                "category": cats["elektronika"],
                "name": "Smart Soat Ultra Pro (Keshbek Paketi)",
                "slug": "smart-soat-ultra-pro-paket",
                "cost_price": Decimal("80000"),
                "shipping_cost": Decimal("20000"),
                "markup": Decimal("1.80"),
                "old_price": Decimal("220000"),
                "is_cashback_package": True,
                "weight_grams": 450,
                "stock": 25,
                "sku": "KM-SW-001",
                "warranty_months": 12,
                "color_name": "Qora titan",
                "description": "Yorqin AMOLED ekran, Bluetooth qo'ng'iroq funksiyasi, puls va uyqu nazorati hamda 7 kunlik batareya. Do'stingiz sotib olsa 10% keshbek olasiz!",
                "characteristics": "Ekran: 1.96\" AMOLED\nHimoya: IP68 suvga chidamli\nBatareya: 7 kungacha\nUlanish: Bluetooth 5.3",
                "image": "products/smart-soat-ultra-pro.jpg",
            },
            {
                "shop": shop_texno,
                "category": cats["elektronika"],
                "name": "TWS Simsiz Quloqchin Pro (Keshbek Paketi)",
                "slug": "tws-quloqchin-pro-paket",
                "cost_price": Decimal("65000"),
                "shipping_cost": Decimal("15000"),
                "markup": Decimal("1.80"),
                "old_price": Decimal("185000"),
                "is_cashback_package": True,
                "weight_grams": 300,
                "stock": 40,
                "sku": "KM-TWS-002",
                "warranty_months": 6,
                "color_name": "Oq mat",
                "description": "Faol shovqin bosish (ANC), tiniq stereo tovush va Type-C tez quvvatlash qutisi bilan. Qulay quloq shakli kundalik foydalanish uchun ideal.",
                "characteristics": "Shovqin bosish: ANC\nIshlash vaqti: 24 soatgacha (quti bilan)\nQuvvatlash: USB Type-C\nBluetooth: 5.3",
                "image": "products/tws-quloqchin-pro.jpg",
            },
            {
                "shop": shop_uy,
                "category": cats["kichik-texnika"],
                "name": "Portativ Mini Blender USB (Keshbek Paketi)",
                "slug": "portativ-mini-blender-paket",
                "cost_price": Decimal("90000"),
                "shipping_cost": Decimal("25000"),
                "markup": Decimal("1.80"),
                "old_price": Decimal("260000"),
                "is_cashback_package": True,
                "weight_grams": 650,
                "stock": 18,
                "sku": "KM-BLD-003",
                "warranty_months": 6,
                "color_name": "Yalpiz yashil",
                "description": "USB orqali quvvatlanadi, kokteyl, smuzi va bolalar taomlarini istalgan joyda 40 soniyada tayyorlaydi.",
                "characteristics": "Hajmi: 380 ml\nPichoq: 6 ta zanglamas po'lat\nQuvvat: USB Type-C\nMaterial: BPA-free Tritan",
                "image": "products/portativ-mini-blender.jpg",
            },
            {
                "shop": shop_markaz,
                "category": cats["gozallik"],
                "name": "LED Makiyaj Oynasi Sensorli (Keshbek Paketi)",
                "slug": "led-makiyaj-oynasi-paket",
                "cost_price": Decimal("70000"),
                "shipping_cost": Decimal("20000"),
                "markup": Decimal("1.80"),
                "old_price": Decimal("210000"),
                "is_cashback_package": True,
                "weight_grams": 700,
                "stock": 12,
                "sku": "KM-MIR-004",
                "warranty_months": 6,
                "color_name": "Oq",
                "description": "3 xil yorug'lik rejimi (issiq, neytral, sovuq), sensorli yorqinlik boshqaruvi va qayta zaryadlanuvchi batareya.",
                "characteristics": "Yorug'lik: 3 rejim (LED)\nBoshqaruv: Sensorli\nQuvvat: USB akkumulyator\nBurilish: 90° sozlanadi",
                "image": "products/led-makiyaj-oynasi.jpg",
            },
            {
                "shop": shop_markaz,
                "category": cats["gozallik"],
                "name": "Soch Fen-Stayler To'plami 5-si 1-da (Keshbek Paketi)",
                "slug": "fen-styler-5in1-paket",
                "cost_price": Decimal("120000"),
                "shipping_cost": Decimal("30000"),
                "markup": Decimal("1.80"),
                "old_price": Decimal("340000"),
                "is_cashback_package": True,
                "weight_grams": 850,
                "stock": 15,
                "sku": "KM-STY-005",
                "warranty_months": 12,
                "color_name": "Shampan oltin",
                "description": "Quritish, jingalak qilish va hajm berish uchun 5 ta almashtiriladigan nasadka. Sochni qizib ketishdan himoya qiladi.",
                "characteristics": "Quvvati: 1000 Vt\nNasadkalar soni: 5 dona\nHarorat rejimi: 3 bosqich\nKabel: 360° aylanadi",
                "image": "products/fen-styler-5in1.jpg",
            },
            {
                "shop": shop_texno,
                "category": cats["aksessuarlar"],
                "name": "MagSafe Quvvatlovchi PowerBank 10000mAh",
                "slug": "magsafe-powerbank-10000",
                "cost_price": Decimal("110000"),
                "shipping_cost": Decimal("20000"),
                "markup": Decimal("1.75"),
                "old_price": Decimal("275000"),
                "is_cashback_package": False,
                "weight_grams": 280,
                "stock": 30,
                "sku": "KM-PB-006",
                "warranty_months": 12,
                "color_name": "To'q kulrang",
                "description": "Magnitli simsiz quvvatlash (15W) va Type-C tezkor port (20W). Yupqa va yengil korpus cho'ntakda olib yurishga qulay.",
                "characteristics": "Sig'imi: 10 000 mAh\nSimsiz quvvat: 15W\nUSB-C chiqish: 20W PD\nOg'irligi: 280 g",
                "image": "products/magsafe-powerbank-10000.jpg",
            },
            {
                "shop": shop_tash,
                "category": cats["uy-rozgor"],
                "name": "Aqlli Termos Harorat Ko'rsatkichli 500ml",
                "slug": "aqlli-termos-500ml",
                "cost_price": Decimal("45000"),
                "shipping_cost": Decimal("15000"),
                "markup": Decimal("1.80"),
                "old_price": Decimal("135000"),
                "is_cashback_package": False,
                "weight_grams": 400,
                "stock": 4,
                "sku": "KM-TRM-007",
                "warranty_months": 3,
                "color_name": "Qora mat",
                "description": "Qopqog'idagi LED ekran orqali ichimlik haroratini ko'rsatadi. Issiqlikni 12 soatgacha, sovuqlikni 24 soatgacha saqlaydi.",
                "characteristics": "Hajmi: 500 ml\nMaterial: 304 zanglamas po'lat\nEkran: Sensorli LED\nIssiqlik saqlash: 12 soat",
                "image": "products/aqlli-termos-500ml.jpg",
            },
            {
                "shop": shop_uy,
                "category": cats["kichik-texnika"],
                "name": "Portativ Espresso Qahva Tayyorlagich",
                "slug": "qahva-qaynatgich-espresso",
                "cost_price": Decimal("135000"),
                "shipping_cost": Decimal("25000"),
                "markup": Decimal("1.80"),
                "old_price": Decimal("350000"),
                "is_cashback_package": False,
                "weight_grams": 920,
                "stock": 16,
                "sku": "KM-ESP-008",
                "warranty_months": 12,
                "color_name": "Qora / po'lat",
                "description": "Uy, ofis va safarda haqiqiy kremli espresso tayyorlash uchun ixcham elektr qahva apparati.",
                "characteristics": "Bosim: 15 bar\nSuv idishi: 120 ml\nQuvvatlash: USB-C\nMosligi: Maydalangan qahva va kapsula",
                "image": "products/qahva-qaynatgich-espresso.jpg",
            },
            {
                "shop": shop_markaz,
                "category": cats["aksessuarlar"],
                "name": "Shahar Ryukzaki USB Portli 15.6\"",
                "slug": "shahriy-ryukzak-usb",
                "cost_price": Decimal("85000"),
                "shipping_cost": Decimal("20000"),
                "markup": Decimal("1.80"),
                "old_price": Decimal("240000"),
                "is_cashback_package": False,
                "weight_grams": 780,
                "stock": 22,
                "sku": "KM-BP-009",
                "warranty_months": 6,
                "color_name": "To'q grafit",
                "description": "Suv o'tkazmaydigan mato, 15.6 dyuymli noutbuk uchun yumshoq bo'lim va tashqi USB quvvatlash porti bilan jihozlangan.",
                "characteristics": "Noutbuk bo'limi: 15.6\" gacha\nMaterial: Suv o'tkazmaydigan oksford\nTashqi port: USB\nHajmi: 22 litr",
                "image": "products/shahriy-ryukzak-usb.jpg",
            },
            {
                "shop": shop_uy,
                "category": cats["elektronika"],
                "name": "Sensorli LED Stol Chirog'i Bukiladigan",
                "slug": "led-stol-chirogi-sensor",
                "cost_price": Decimal("55000"),
                "shipping_cost": Decimal("15000"),
                "markup": Decimal("1.80"),
                "old_price": Decimal("160000"),
                "is_cashback_package": False,
                "weight_grams": 550,
                "stock": 35,
                "sku": "KM-LMP-010",
                "warranty_months": 12,
                "color_name": "Oq mat",
                "description": "Ko'zni charchatmaydigan yumshoq yorug'lik, 3 rang harorati va silliq yorqinlik sozlagichli zamonaviy stol chirog'i.",
                "characteristics": "Rang harorati: 3000K–6000K\nBoshqaruv: Sensorli\nQuvvat: USB + akkumulyator\nKonstruksiya: Bukiladigan",
                "image": "products/led-stol-chirogi-sensor.jpg",
            },
        ]

        media_root = Path(settings.MEDIA_ROOT)
        created = 0
        images_added = 0

        for item in demo_products:
            image_rel = item.pop("image")
            slug = item["slug"]
            product, p_created = Product.objects.get_or_create(
                slug=slug,
                defaults={**item, "is_active": True},
            )
            if p_created:
                created += 1

            # Agar rasm fayli media/products/ da bo'lsa va hali ulanmagan bo'lsa, biriktiramiz
            if (media_root / image_rel).exists() and not product.images.filter(image=image_rel).exists():
                ProductImage.objects.create(product=product, image=image_rel, order=0)
                images_added += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo ma'lumotlar tayyor: {created} ta yangi tovar, {images_added} ta rasm biriktirildi."
            )
        )

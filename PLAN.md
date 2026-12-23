# Marketplace platforma: Python + Django (to'liq loyiha rejasi)

Xitoydan tovar olib kelib sotadigan, Uzum Market uslubidagi platforma. Keshbek (taklif uchun) va partnyorskiy tizimi bor. Do'konlarni siz o'zingiz yaratasiz va boshqarasiz. Yetkazish BTS Pochta orqali, pochta puli alohida.

---

## 1. Loyiha qisqacha

| Qism | Qaror |
|---|---|
| Sotuvchilar | Faqat siz (admin). Tashqi sotuvchi yo'q (hozircha) |
| Do'konlar | Siz yaratasiz. Har birining yetkazish hududi bor (bitta viloyat, tanlangan viloyatlar yoki butun O'zbekiston) |
| Narx | `sotuv narxi = (asl narx + dostavka) x baravar` (odatda 1.8) |
| Keshbek | Faqat belgilangan **paketlarga**. Do'st paketni sotib olsa, taklif qilganga 10% tushadi. Balansdan paket narxigacha (100%) foydalanish mumkin |
| Partnyorskiy | Ariza bilan. Partnyorga ulangan odam nima sotib olsa ham, partnyorga 7% |
| Qaytarish | Tovar qaytarilsa keshbek ham, partnyor foizi ham bekor bo'ladi |
| Yetkazish | BTS Pochta, pochta puli alohida |
| To'lov | Click / Payme / Uzum |

### Hisob namunasi (asl narx 80 000 + dostavka 20 000, baravar 1.8)

```
Tannarx            = 80 000 + 20 000 = 100 000
Sotuv narxi        = 100 000 x 1.8   = 180 000
Keshbek 10%        = 18 000
Partnyor 7%        = 12 600
Qoldiq (foyda)     = 180 000 - 100 000 - 18 000 - 12 600 = 49 400  (27%)
```

Eng yomon holat: xaridor ham keshbek oluvchi, ham partnyorga ulangan. Ikkala foiz bitta sotuvdan to'lanadi (17%). Hisobni shu holatga qarab qiling.

---

## 2. Texnologiyalar

| Vazifa | Texnologiya |
|---|---|
| Til | Python 3.12 |
| Framework | Django 5.x |
| API (keyinroq mobil ilova uchun) | Django REST Framework |
| Baza | PostgreSQL |
| Navbat va vaqtli vazifalar | Celery + Redis |
| Sahifalar (MVP) | Django Templates + HTMX + Tailwind CSS |
| Rasmlar | Pillow (keyin S3 yoki MinIO) |
| Server | Gunicorn + Nginx |
| Konteyner | Docker + docker-compose |
| Sozlamalar | django-environ (.env fayl) |

MVP uchun alohida frontend (React/Vue) shart emas. Django templates bilan tezroq tayyor bo'ladi. Mobil ilova kerak bo'lganda DRF API ni qo'shasiz.

---

## 3. Loyiha tuzilishi

```
marketplace/
├── manage.py
├── docker-compose.yml
├── requirements.txt
├── .env
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── dev.py
│   │   └── prod.py
│   ├── urls.py
│   ├── celery.py
│   └── wsgi.py
├── apps/
│   ├── accounts/      # foydalanuvchi, referal kod, viloyat
│   ├── shops/         # do'konlar, hududlar
│   ├── catalog/       # kategoriya, tovar, narx hisobi
│   ├── orders/        # savat, buyurtma
│   ├── payments/      # Click, Payme, Uzum
│   ├── delivery/      # BTS tariflari, treking
│   ├── cashback/      # keshbek hamyoni va tranzaksiyalar
│   ├── partners/      # partnyor arizasi, daromad, to'lov
│   └── dashboard/     # sizning hisobotlaringiz
├── templates/
└── static/
```

Boshlash buyruqlari:

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install "django>=5.0" djangorestframework psycopg2-binary celery redis \
            django-environ pillow gunicorn
django-admin startproject config .
mkdir apps
for a in accounts shops catalog orders payments delivery cashback partners dashboard; do
  mkdir apps/$a && python manage.py startapp $a apps/$a
done
```

Har bir app ichidagi `apps.py` da `name = "apps.accounts"` ko'rinishida yozilishi kerak.

---

## 4. Sozlamalar (config/settings/base.py)

```python
import environ
from pathlib import Path

env = environ.Env()
BASE_DIR = Path(__file__).resolve().parent.parent.parent
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework",
    "apps.accounts", "apps.shops", "apps.catalog", "apps.orders", "apps.payments",
    "apps.delivery", "apps.cashback", "apps.partners", "apps.dashboard",
]

AUTH_USER_MODEL = "accounts.User"
DATABASES = {"default": env.db("DATABASE_URL")}
LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_TZ = True

CELERY_BROKER_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CELERY_TIMEZONE = TIME_ZONE

# Biznes qoidalari (admin paneldan o'zgartirish uchun keyin modelga ko'chiriladi)
DEFAULT_MARKUP = "1.80"
DEFAULT_CASHBACK_PERCENT = "10"
DEFAULT_PARTNER_PERCENT = "7"
CASHBACK_HOLD_DAYS = 7          # to'lovdan/yetkazishdan keyin qaytarish muddati
CASHBACK_EXPIRE_DAYS = 180      # keshbek amal qilish muddati
ALLOW_SELF_REFERRAL = True      # o'zini o'zi taklif qilishga ruxsat (siz shunday qaror qildingiz)
```

`.env` namunasi:

```
SECRET_KEY=uzun-tasodifiy-satr
DEBUG=True
DATABASE_URL=postgres://user:pass@localhost:5432/marketplace
REDIS_URL=redis://localhost:6379/0
```

---

## 5. Ma'lumotlar bazasi modellari

### 5.1 accounts

```python
# apps/accounts/models.py
import secrets
from django.contrib.auth.models import AbstractUser
from django.db import models


def gen_code():
    return secrets.token_urlsafe(6)[:8].upper()


class User(AbstractUser):
    phone = models.CharField(max_length=20, unique=True)
    region = models.ForeignKey("shops.Region", null=True, blank=True, on_delete=models.SET_NULL)
    referral_code = models.CharField(max_length=12, unique=True, default=gen_code)
    referred_by = models.ForeignKey("self", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="invited_users")
    partner = models.ForeignKey("partners.Partner", null=True, blank=True,
                                on_delete=models.SET_NULL, related_name="customers")
    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["username"]
```

- `referred_by`: kim taklif qilgan (keshbek shunga tushadi).
- `partner`: qaysi partnyorga ulangan (7% shunga tushadi).
- Ro'yxatdan o'tishda havolada `?ref=KOD` yoki `?p=PARTNER_KOD` bo'lsa, shu maydonlar to'ldiriladi. **Faqat ro'yxatdan o'tish paytida** yoziladi, keyin o'zgartirib bo'lmaydi.
- Kirish: telefon raqam + SMS kod (Eskiz.uz yoki Playmobile orqali).

### 5.2 shops

```python
# apps/shops/models.py
from django.db import models


class Region(models.Model):
    name = models.CharField(max_length=80)          # Samarqand viloyati
    code = models.SlugField(unique=True)            # samarqand
    def __str__(self): return self.name


class Shop(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(unique=True)
    logo = models.ImageField(upload_to="shops/", blank=True)
    is_active = models.BooleanField(default=True)
    delivers_everywhere = models.BooleanField(default=False)   # butun O'zbekiston
    regions = models.ManyToManyField(Region, blank=True)       # aks holda faqat shular

    def delivers_to(self, region):
        return self.delivers_everywhere or self.regions.filter(pk=region.pk).exists()

    def __str__(self): return self.name
```

### 5.3 catalog (tovar va narx hisobi)

Avval hisob funksiyasi (butun loyiha shuni ishlatadi, qoida bitta joyda turadi):

```python
# apps/catalog/pricing.py
from decimal import Decimal, ROUND_HALF_UP


def money(value) -> Decimal:
    return Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def round_up_to(value, step=1000) -> Decimal:
    """Narxni chiroyli qilish: 180 400 -> 181 000"""
    step = Decimal(step)
    return (Decimal(value) / step).to_integral_value(rounding="ROUND_CEILING") * step


def calc_prices(cost, shipping, markup, cashback_pct, partner_pct, round_step=None):
    cost, shipping = Decimal(cost), Decimal(shipping)
    markup = Decimal(markup)
    total_cost = cost + shipping
    sale = total_cost * markup
    if round_step:
        sale = round_up_to(sale, round_step)
    sale = money(sale)
    cashback = money(sale * Decimal(cashback_pct) / 100)
    partner = money(sale * Decimal(partner_pct) / 100)
    profit = sale - total_cost - cashback - partner
    return {
        "total_cost": money(total_cost),
        "sale_price": sale,
        "cashback": cashback,
        "partner": partner,
        "profit": profit,
        "profit_percent": (profit / sale * 100).quantize(Decimal("0.1")) if sale else Decimal(0),
    }
```

Modellar:

```python
# apps/catalog/models.py
from decimal import Decimal
from django.conf import settings
from django.db import models
from .pricing import calc_prices


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE)
    def __str__(self): return self.name


class Product(models.Model):
    shop = models.ForeignKey("shops.Shop", on_delete=models.CASCADE, related_name="products")
    category = models.ForeignKey(Category, on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)

    # Narx (dashboardda kiritiladi)
    cost_price = models.DecimalField("Asl narx", max_digits=12, decimal_places=0)
    shipping_cost = models.DecimalField("Dostavka (Xitoydan)", max_digits=12, decimal_places=0, default=0)
    markup = models.DecimalField("Necha baravar", max_digits=4, decimal_places=2, default=Decimal("1.80"))
    sale_price = models.DecimalField("Sotuv narxi", max_digits=12, decimal_places=0, editable=False)

    # Keshbek va partnyor
    is_cashback_package = models.BooleanField("Keshbek paketi", default=False)
    cashback_percent = models.DecimalField(max_digits=4, decimal_places=1, default=Decimal("10"))
    partner_percent = models.DecimalField(max_digits=4, decimal_places=1, default=Decimal("7"))

    stock = models.PositiveIntegerField(default=0)
    weight_grams = models.PositiveIntegerField(default=500)   # BTS narxi uchun
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def prices(self):
        cb = self.cashback_percent if self.is_cashback_package else 0
        return calc_prices(self.cost_price, self.shipping_cost, self.markup,
                           cb, self.partner_percent)

    def save(self, *args, **kwargs):
        self.sale_price = self.prices()["sale_price"]
        super().save(*args, **kwargs)

    def __str__(self): return self.name


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/")
    order = models.PositiveSmallIntegerField(default=0)
```

Admin panelda (dashboard) tovar qo'shganda foydalanuvchi asl narx, dostavka va baravarni kiritadi. Sotuv narxi, keshbek, partnyor va foyda avtomatik ko'rinadi:

```python
# apps/catalog/admin.py
from django.contrib import admin
from .models import Product, ProductImage, Category


class ImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    inlines = [ImageInline]
    list_display = ("name", "shop", "cost_price", "markup", "sale_price",
                    "profit_display", "profit_percent_display", "stock", "is_cashback_package")
    list_filter = ("shop", "category", "is_cashback_package", "is_active")
    search_fields = ("name",)
    readonly_fields = ("sale_price", "profit_display", "profit_percent_display",
                       "cashback_display", "partner_display")
    prepopulated_fields = {"slug": ("name",)}

    @admin.display(description="Foyda")
    def profit_display(self, obj): return obj.prices()["profit"] if obj.pk else "-"

    @admin.display(description="Foyda %")
    def profit_percent_display(self, obj): return f'{obj.prices()["profit_percent"]}%' if obj.pk else "-"

    @admin.display(description="Keshbek")
    def cashback_display(self, obj): return obj.prices()["cashback"] if obj.pk else "-"

    @admin.display(description="Partnyor")
    def partner_display(self, obj): return obj.prices()["partner"] if obj.pk else "-"


admin.site.register(Category)
```

Eslatma: yangi tovar saqlanmaguncha `sale_price` yo'q, saqlagandan keyin hisob ko'rinadi. Keyinchalik JavaScript bilan saqlamasdan jonli hisoblab ko'rsatish ham mumkin (dashboard bosqichida).

### 5.4 delivery (BTS)

```python
# apps/delivery/models.py
from django.db import models


class DeliveryRate(models.Model):
    """BTS tarifi viloyat bo'yicha. Narxlarni BTS tarifidan olib kiritasiz."""
    region = models.OneToOneField("shops.Region", on_delete=models.CASCADE)
    base_price = models.DecimalField(max_digits=10, decimal_places=0)     # 1 kg gacha
    per_kg_price = models.DecimalField(max_digits=10, decimal_places=0)   # har keyingi kg
    days_min = models.PositiveSmallIntegerField(default=2)
    days_max = models.PositiveSmallIntegerField(default=5)

    def cost_for(self, weight_grams):
        kg = max(1, -(-weight_grams // 1000))      # yuqoriga yaxlitlash
        return self.base_price + self.per_kg_price * (kg - 1)
```

Pochta puli **faqat buyurtma jami summasiga qo'shiladi**, keshbek va partnyor foizi esa faqat **tovar narxidan** hisoblanadi (pochta puli hisobga kirmaydi).

BTS bilan API integratsiya bo'lsa, `delivery/services.py` ichida `create_shipment(order)` funksiyasi yoziladi. Bo'lmasa, MVP da admin panelda "Treking raqam" maydoniga qo'lda kiritasiz.

### 5.5 orders

```python
# apps/orders/models.py
from django.conf import settings
from django.db import models


class Order(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Yangi (to'lanmagan)"
        PAID = "paid", "To'langan"
        SHIPPED = "shipped", "Yuborilgan"
        DELIVERED = "delivered", "Yetkazilgan"
        RETURNED = "returned", "Qaytarilgan"
        CANCELLED = "cancelled", "Bekor qilingan"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    shop = models.ForeignKey("shops.Shop", on_delete=models.PROTECT)
    region = models.ForeignKey("shops.Region", on_delete=models.PROTECT)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW)

    items_total = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    cashback_used = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    delivery_cost = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=0, default=0)   # to'lanadigan summa

    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    address = models.TextField()
    bts_tracking = models.CharField(max_length=60, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    return_deadline = models.DateTimeField(null=True, blank=True)


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    qty = models.PositiveIntegerField(default=1)
    # Buyurtma paytidagi narxlar saqlanadi (keyin o'zgarsa ham hisob buzilmaydi)
    price = models.DecimalField(max_digits=12, decimal_places=0)
    cost = models.DecimalField(max_digits=12, decimal_places=0)          # tannarx
    cashback_percent = models.DecimalField(max_digits=4, decimal_places=1, default=0)
    partner_percent = models.DecimalField(max_digits=4, decimal_places=1, default=0)
    is_cashback_package = models.BooleanField(default=False)

    @property
    def line_total(self): return self.price * self.qty
```

Savat sessiyada saqlanadi (login qilmagan mijoz ham ko'rsin). Bir buyurtmada bitta do'kon tovarlari bo'ladi (yetkazish hududi do'konga bog'liq).

### 5.6 cashback

```python
# apps/cashback/models.py
from django.conf import settings
from django.db import models


class CashbackTransaction(models.Model):
    class Kind(models.TextChoices):
        EARN = "earn", "Tushgan"
        SPEND = "spend", "Ishlatilgan"
        EXPIRE = "expire", "Muddati o'tgan"

    class Status(models.TextChoices):
        PENDING = "pending", "Kutilmoqda (qaytarish muddati)"
        AVAILABLE = "available", "Ishlatish mumkin"
        CANCELLED = "cancelled", "Bekor qilingan"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cashback_tx")
    order = models.ForeignKey("orders.Order", on_delete=models.CASCADE, related_name="cashback_tx")
    from_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                  on_delete=models.SET_NULL, related_name="+")   # kimning xaridi uchun
    kind = models.CharField(max_length=8, choices=Kind.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    amount = models.DecimalField(max_digits=12, decimal_places=0)
    available_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
```

Balans alohida maydon sifatida **saqlanmaydi**, tranzaksiyalardan hisoblanadi (xato bo'lsa tuzatish oson, hamma narsa tarixda ko'rinadi):

```python
# apps/cashback/services.py
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from .models import CashbackTransaction as Tx


def get_balance(user) -> Decimal:
    now = timezone.now()
    base = Tx.objects.filter(user=user, status=Tx.Status.AVAILABLE).exclude(
        kind=Tx.Kind.EARN, expires_at__lt=now)
    earned = base.filter(kind=Tx.Kind.EARN).aggregate(s=Sum("amount"))["s"] or 0
    spent = Tx.objects.filter(user=user, kind=Tx.Kind.SPEND,
                              status=Tx.Status.AVAILABLE).aggregate(s=Sum("amount"))["s"] or 0
    return Decimal(earned) - Decimal(spent)


def max_cashback_for_cart(user, items) -> Decimal:
    """Faqat keshbek paketlari summasigacha (100%) ishlatiladi. Pochta puliga ishlatilmaydi."""
    package_total = sum(i.line_total for i in items if i.is_cashback_package)
    return min(get_balance(user), Decimal(package_total))


@transaction.atomic
def spend_cashback(order, amount):
    if amount <= 0:
        return
    Tx.objects.create(user=order.user, order=order, kind=Tx.Kind.SPEND,
                      status=Tx.Status.AVAILABLE, amount=amount)


@transaction.atomic
def register_earning_on_paid(order):
    """Do'st paketni sotib olib, PUL TO'LAGANDAN keyin chaqiriladi.
    Keshbek 'kutilmoqda' holatida yoziladi, qaytarish muddati o'tgach ishlatiladigan bo'ladi."""
    referrer = order.user.referred_by
    if referrer is None:
        return
    if referrer_id_is_self(order) and not settings.ALLOW_SELF_REFERRAL:
        return
    amount = sum(
        (i.line_total * i.cashback_percent / 100)
        for i in order.items.all() if i.is_cashback_package
    )
    amount = Decimal(amount).quantize(Decimal("1"))
    if amount <= 0:
        return
    now = timezone.now()
    Tx.objects.get_or_create(
        user=referrer, order=order, kind=Tx.Kind.EARN,
        defaults=dict(
            from_user=order.user, status=Tx.Status.PENDING, amount=amount,
            available_at=order.return_deadline or now + timedelta(days=settings.CASHBACK_HOLD_DAYS),
            expires_at=now + timedelta(days=settings.CASHBACK_EXPIRE_DAYS),
        ),
    )


def referrer_id_is_self(order):
    return order.user.referred_by_id == order.user_id


@transaction.atomic
def cancel_on_return(order):
    """Tovar qaytarilsa: shu buyurtmadan tushgan keshbek bekor, ishlatilgani qaytariladi."""
    order.cashback_tx.filter(kind=Tx.Kind.EARN).exclude(
        status=Tx.Status.CANCELLED).update(status=Tx.Status.CANCELLED)
    order.cashback_tx.filter(kind=Tx.Kind.SPEND).update(status=Tx.Status.CANCELLED)


def release_pending():
    """Celery har kuni ishga tushiradi: muddati kelganlarni 'ishlatish mumkin' qiladi."""
    Tx.objects.filter(kind=Tx.Kind.EARN, status=Tx.Status.PENDING,
                      available_at__lte=timezone.now()).exclude(
        order__status__in=["returned", "cancelled"]).update(status=Tx.Status.AVAILABLE)
```

Muhim qoidalar kodda aks etgan:

- Keshbek faqat **to'lov tushgandan** keyin yoziladi.
- Darhol ishlatib bo'lmaydi, qaytarish muddatidan keyin `available` bo'ladi.
- Faqat bevosita taklif qilgan odamga tushadi (`referred_by`), zanjirdagi keyingi odamlarga emas.
- Qaytarishda bekor bo'ladi.
- Balansdan faqat paket narxigacha va faqat tovar uchun (pochta puli emas) ishlatiladi.
- Muddati o'tgan keshbek balansdan chiqib ketadi.

Ochiq masala: do'st buyurtmani qaytargan paytda keshbek allaqachon ishlatib yuborilgan bo'lsa, balans minusga tushishi mumkin. Qaror qiling: minusni keyingi xariddan ushlab qolish yoki yo'qotish sifatida yozib yuborish. Tavsiya: keyingi xariddan ushlab qolish.

### 5.7 partners

```python
# apps/partners/models.py
import secrets
from django.conf import settings
from django.db import models


def gen_partner_code():
    return "P" + secrets.token_urlsafe(5)[:7].upper()


class Partner(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Ariza ko'rib chiqilmoqda"
        APPROVED = "approved", "Tasdiqlangan"
        REJECTED = "rejected", "Rad etilgan"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="partner_profile")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    code = models.CharField(max_length=12, unique=True, default=gen_partner_code)
    about = models.TextField("Ariza matni (qanday tarqatadi?)")
    card_number = models.CharField(max_length=20, blank=True)
    percent = models.DecimalField(max_digits=4, decimal_places=1, default=7)
    created_at = models.DateTimeField(auto_now_add=True)


class PartnerEarning(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Kutilmoqda"
        AVAILABLE = "available", "To'lashga tayyor"
        PAID = "paid", "To'langan"
        CANCELLED = "cancelled", "Bekor qilingan"

    partner = models.ForeignKey(Partner, on_delete=models.CASCADE, related_name="earnings")
    order = models.OneToOneField("orders.Order", on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=12, decimal_places=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    available_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
```

```python
# apps/partners/services.py
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from .models import PartnerEarning as E


@transaction.atomic
def register_partner_earning(order):
    """Ulangan odam NIMA sotib olsa ham (keshbek paketi bo'lishi shart emas) 7%.
    Faqat TOVAR narxidan, pochta puli hisobga kirmaydi."""
    partner = order.user.partner
    if not partner or partner.status != "approved":
        return
    amount = sum(i.line_total * i.partner_percent / 100 for i in order.items.all())
    amount = Decimal(amount).quantize(Decimal("1"))
    if amount > 0:
        E.objects.get_or_create(partner=partner, order=order, defaults=dict(
            amount=amount, available_at=order.return_deadline))


def cancel_partner_earning(order):
    E.objects.filter(order=order).exclude(status="paid").update(status="cancelled")


def release_partner_earnings():
    E.objects.filter(status="pending", available_at__lte=timezone.now()).exclude(
        order__status__in=["returned", "cancelled"]).update(status="available")
```

Partnyorga to'lov: admin panelda "To'lashga tayyor" daromadlar ro'yxati chiqadi. Oyiga bir marta (masalan har oyning 5-sanasi) kartaga o'tkazasiz va "To'langan" deb belgilaysiz. Partnyor kabinetida jami ulangan odam, buyurtmalar, kutilayotgan va to'langan summa ko'rinadi.

---

## 6. Buyurtma jarayoni (oqim)

```
1. Mijoz viloyatini tanlaydi -> shu hududga yetkazadigan do'konlar/tovarlar ko'rinadi
2. Savatga qo'shadi (bir do'kon tovarlari)
3. Checkout:
   - Tovarlar jami
   - BTS pochta puli (viloyat + og'irlik bo'yicha, alohida qator)
   - Keshbek balansi (agar paket bo'lsa) -> ishlatish summasi, maksimum paket narxigacha
   - To'lanadigan summa = tovarlar - keshbek + pochta
4. To'lov (Click / Payme / Uzum)
5. To'lov tasdiqlandi -> status PAID, paid_at yoziladi
   - tovar qoldig'i kamayadi
   - taklif qilganga keshbek (kutilmoqda holatida) yoziladi
   - partnyorga 7% (kutilmoqda holatida) yoziladi
6. Siz BTS orqali yuborasiz -> treking kiritiladi -> SHIPPED
7. Yetkazildi -> DELIVERED, return_deadline = yetkazilgan vaqt + qaytarish muddati
8. return_deadline o'tdi va qaytarilmadi -> Celery keshbek va partnyor daromadini "tayyor" qiladi
9. Qaytarildi -> keshbek va partnyor daromadi bekor
```

Buyurtmani yaratish va to'lovdan keyingi ishlov (xizmat funksiyasi):

```python
# apps/orders/services.py
from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from apps.cashback import services as cashback
from apps.partners import services as partners


@transaction.atomic
def mark_paid(order):
    """To'lov tizimi (Click/Payme/Uzum) tasdiqlaganda chaqiriladi. Ikki marta ishlamasligi kerak."""
    order = type(order).objects.select_for_update().get(pk=order.pk)
    if order.status != "new":
        return order
    order.status = "paid"
    order.paid_at = timezone.now()
    order.save(update_fields=["status", "paid_at"])
    for item in order.items.select_related("product"):
        p = item.product
        p.stock -= item.qty
        p.save(update_fields=["stock"])
    cashback.register_earning_on_paid(order)
    partners.register_partner_earning(order)
    return order


@transaction.atomic
def mark_delivered(order):
    order.status = "delivered"
    order.delivered_at = timezone.now()
    order.return_deadline = order.delivered_at + timedelta(days=settings.CASHBACK_HOLD_DAYS)
    order.save(update_fields=["status", "delivered_at", "return_deadline"])
    # kutilayotgan keshbek/partnyor yozuvlarining sanasini yangilaymiz
    order.cashback_tx.filter(kind="earn", status="pending").update(available_at=order.return_deadline)
    order.partnerearning_set.filter(status="pending").update(available_at=order.return_deadline)


@transaction.atomic
def mark_returned(order):
    order.status = "returned"
    order.save(update_fields=["status"])
    cashback.cancel_on_return(order)
    partners.cancel_partner_earning(order)
    for item in order.items.select_related("product"):
        item.product.stock += item.qty
        item.product.save(update_fields=["stock"])
```

Celery vaqtli vazifalar:

```python
# config/celery.py
import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
app = Celery("config")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "release-cashback": {"task": "apps.cashback.tasks.release", "schedule": crontab(minute=0, hour="*/6")},
    "release-partner": {"task": "apps.partners.tasks.release", "schedule": crontab(minute=10, hour="*/6")},
}
```

```python
# apps/cashback/tasks.py
from celery import shared_task
from .services import release_pending

@shared_task
def release(): release_pending()
```

---

## 7. To'lov integratsiyasi (Click / Payme / Uzum)

- Har bir to'lov tizimining **rasmiy merchant hujjatiga** qarab yoziladi (callback/webhook URL, imzo tekshiruvi).
- `payments` appida `Payment` modeli: `order`, `provider`, `amount`, `status`, `transaction_id`, `raw_payload`, `created_at`.
- Webhook ichida har doim: (1) imzoni tekshiring, (2) summani buyurtma bilan solishtiring, (3) takroriy chaqiruvdan himoya qiling (idempotent), (4) keyin `mark_paid(order)` chaqiring.
- Webhook URL lar CSRF dan istisno qilinadi, lekin imzo tekshiruvi majburiy.
- Birinchi bosqichda faqat bitta tizim (masalan Payme yoki Click) ulang, keyin qolganlarini.

---

## 8. URL va sahifalar

### Mijoz tomoni

| URL | Vazifa |
|---|---|
| `/` | Bosh sahifa, viloyat tanlash, mashhur tovarlar |
| `/shops/<slug>/` | Do'kon sahifasi |
| `/catalog/` , `/category/<slug>/` | Katalog, qidiruv, filtr |
| `/product/<slug>/` | Tovar sahifasi |
| `/cart/` | Savat |
| `/checkout/` | Buyurtma: manzil, pochta puli, keshbek, to'lov |
| `/orders/` , `/orders/<id>/` | Buyurtmalar tarixi, treking |
| `/cabinet/` | Shaxsiy kabinet |
| `/cabinet/cashback/` | Keshbek balansi, tarix, taklif havolasi |
| `/partner/apply/` | Partnyor arizasi |
| `/partner/` | Partnyor kabineti: ulanganlar, daromad |
| `/r/<kod>/` | Referal havola (kodni sessiyaga yozadi, ro'yxatdan o'tishga yo'naltiradi) |
| `/p/<kod>/` | Partnyor havolasi |
| `/payments/<provider>/callback/` | To'lov webhook |

### Admin (siz)

Django admin ustiga `dashboard` app qo'shiladi:

| Bo'lim | Nima ko'rinadi |
|---|---|
| Tovarlar | Asl narx, dostavka, baravar, sotuv narxi, foyda, foyda %, qoldiq |
| Do'konlar | Nomi, hududlar, faol/nofaol |
| Buyurtmalar | Status o'zgartirish, treking kiritish, qaytarishni belgilash |
| Keshbek | Barcha tranzaksiyalar, jami to'lanadigan qarz |
| Partnyorlar | Arizalar (tasdiqlash/rad etish), daromad, to'lov |
| Hisobotlar | Kunlik/oylik sotuv va foyda, eng ko'p sotilganlar, qaytarishlar, reklama xarajati |

---

## 9. Dashboard (hisobot) uchun asosiy so'rovlar

```python
# apps/dashboard/stats.py
from django.db.models import Sum, F, Count
from django.utils import timezone
from apps.orders.models import OrderItem, Order


def sales_stats(date_from, date_to):
    items = OrderItem.objects.filter(
        order__status__in=["paid", "shipped", "delivered"],
        order__paid_at__date__range=(date_from, date_to))
    revenue = items.aggregate(s=Sum(F("price") * F("qty")))["s"] or 0
    cost = items.aggregate(s=Sum(F("cost") * F("qty")))["s"] or 0
    cashback = items.filter(is_cashback_package=True).aggregate(
        s=Sum(F("price") * F("qty") * F("cashback_percent") / 100))["s"] or 0
    partner = items.aggregate(
        s=Sum(F("price") * F("qty") * F("partner_percent") / 100))["s"] or 0
    return {
        "revenue": revenue, "cost": cost, "cashback": cashback, "partner": partner,
        "profit": revenue - cost - cashback - partner,
    }
```

Qo'shimcha ko'rsatkichlar:

- To'lanishi kerak bo'lgan keshbek va partnyor summasi (qarz sifatida).
- Qaytarilgan buyurtmalar soni va summasi.
- Qoldig'i kam qolgan tovarlar.
- Reklama xarajati (qo'lda kiritiladi) va bitta mijoz narxi.

---

## 10. Xavfsizlik va firibgarlikdan himoya

- Parol/SMS kod uchun urinishlar soni cheklansin (rate limit).
- To'lov webhooklarda imzo tekshirish va idempotentlik.
- Keshbek yozuvlari faqat servis funksiyalari orqali o'zgaradi, to'g'ridan-to'g'ri adminda tahrirlash cheklansin (read-only).
- Narx va keshbek foizi buyurtma paytida `OrderItem` ga nusxalanadi, keyin tovar narxi o'zgarsa ham eski buyurtma hisobi buzilmaydi.
- Bir telefon raqam = bitta akkaunt. O'zini o'zi taklif qilishga siz ruxsat berdingiz (`ALLOW_SELF_REFERRAL = True`). Bunda sun'iy akkaunt ochib keshbek yig'ish xavfi bor, shuning uchun keshbek faqat **to'lov va qaytarish muddati o'tgandan keyin** ishlaydi va admin panelda shubhali holatlarni ko'ra olasiz (bitta manzil/kartadan ko'p buyurtma).
- Faqat bevosita taklif qilganga keshbek tushadi (ko'p bosqichli daromad yo'q), bu qonuniy xavfni kamaytiradi.
- `DEBUG=False`, `SECRET_KEY` va parollar `.env` da, HTTPS majburiy.
- Bazadan har kuni zaxira nusxa (backup).

---

## 11. Docker bilan ishga tushirish

```yaml
# docker-compose.yml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: marketplace
      POSTGRES_USER: user
      POSTGRES_PASSWORD: pass
    volumes: [pgdata:/var/lib/postgresql/data]
  redis:
    image: redis:7
  web:
    build: .
    command: gunicorn config.wsgi:application -b 0.0.0.0:8000
    env_file: .env
    depends_on: [db, redis]
    ports: ["8000:8000"]
  worker:
    build: .
    command: celery -A config worker -l info
    env_file: .env
    depends_on: [db, redis]
  beat:
    build: .
    command: celery -A config beat -l info
    env_file: .env
    depends_on: [db, redis]
volumes:
  pgdata:
```

```dockerfile
# Dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
```

Serverga chiqarish: VPS (masalan 2 CPU / 4 GB), Nginx reverse proxy, Let's Encrypt SSL, `python manage.py collectstatic`, media fayllar uchun alohida papka yoki S3.

---

## 12. Qadam-baqadam ish rejasi (MVP)

### 1-bosqich: Asos (1-2 hafta)
- [ ] Loyiha va Docker, PostgreSQL, `.env`
- [ ] `accounts`: User modeli, telefon + SMS kirish
- [ ] `shops`: Region va Shop, admin
- [ ] Viloyatlarni bazaga kiritish

### 2-bosqich: Katalog (1-2 hafta)
- [ ] `catalog`: Category, Product, rasmlar
- [ ] `pricing.py` va test
- [ ] Admin: asl narx, dostavka, baravar kiritilganda sotuv narxi va foyda hisobi
- [ ] Katalog, tovar sahifasi, hudud bo'yicha filtr

### 3-bosqich: Savat va buyurtma (2 hafta)
- [ ] Savat (sessiya), checkout
- [ ] `delivery`: BTS tariflari, pochta puli hisobi
- [ ] Buyurtma va `OrderItem` (narx nusxasi)
- [ ] Admin: buyurtma statusi, treking

### 4-bosqich: To'lov (1-2 hafta)
- [ ] Bitta to'lov tizimi (Payme yoki Click) test rejimida
- [ ] Webhook, `mark_paid`
- [ ] To'lov tarixi

### 5-bosqich: Keshbek (1-2 hafta)
- [ ] Referal havola va `referred_by`
- [ ] Keshbek tranzaksiyalari, balans, Celery vazifasi
- [ ] Checkoutda keshbek ishlatish (paket narxigacha)
- [ ] Qaytarishda bekor qilish
- [ ] Mijoz kabinetida balans va taklif havolasi

### 6-bosqich: Partnyor (1-2 hafta)
- [ ] Ariza, admin tasdiqlash
- [ ] Partnyor havolasi va ulanish
- [ ] 7% hisobi, partnyor kabineti
- [ ] Partnyorga to'lovni belgilash

### 7-bosqich: Dashboard va ishga tushirish (1-2 hafta)
- [ ] Hisobotlar (sotuv, foyda, qarzlar)
- [ ] Xavfsizlik tekshiruvi, backup
- [ ] Serverga joylash, SSL, domen
- [ ] 2-3 do'kon, 1-2 viloyat bilan sinov ishga tushirish

Taxminiy umumiy muddat: 2-3 oy (bitta dasturchi to'liq vaqt ishlasa).

### Keyingi bosqichlar
- BTS API integratsiyasi (avtomatik treking)
- Qolgan to'lov tizimlari
- Mobil ilova (DRF API orqali) yoki Telegram bot/mini app
- Sharhlar va reytinglar, aksiyalar, sodiqlik darajalari
- Tashqi sotuvchilar uchun do'kon kabineti

---

## 13. Testlar (majburiy yoziladigan holatlar)

Pul bilan ishlagani uchun quyidagilarni avtomatik testlar bilan tekshiring:

1. `calc_prices`: 80 000 + 20 000, 1.8x, 10%, 7% -> sotuv 180 000, keshbek 18 000, partnyor 12 600, foyda 49 400.
2. Do'st paket sotib olib to'lamaguncha keshbek **yozilmaydi**.
3. To'langandan keyin keshbek `pending` holatda yoziladi, balansda ko'rinmaydi.
4. Qaytarish muddati o'tgach `available` bo'ladi va balansga qo'shiladi.
5. Tovar qaytarilsa keshbek va partnyor daromadi `cancelled` bo'ladi.
6. Keshbek paket narxidan oshib ishlatilmaydi va pochta puliga ishlatilmaydi.
7. Keshbek paket bo'lmagan tovarga yozilmaydi, partnyor foizi esa **hamma** tovarga yoziladi.
8. Partnyor tasdiqlanmagan bo'lsa (pending/rejected) daromad yozilmaydi.
9. To'lov webhooki ikki marta kelsa buyurtma ikki marta to'langan bo'lmaydi.
10. Muddati o'tgan keshbek balansga kirmaydi.
11. Tovar narxi o'zgargach, eski buyurtma hisobi o'zgarmaydi.
12. Do'kon yetkazmaydigan viloyat mijoziga tovar ko'rinmaydi.

```bash
pip install pytest pytest-django
pytest
```

---

## 14. Hal qilinishi kerak bo'lgan savollar

| Savol | Tavsiya |
|---|---|
| Qaytarish muddati necha kun? | 7 kun (`CASHBACK_HOLD_DAYS`) |
| Keshbek amal qilish muddati? | 6 oy |
| Keshbek zanjiri | Faqat bevosita taklif qilganga |
| Keshbek ishlatib bo'lingan, keyin do'st tovarni qaytardi | Keyingi xariddan ushlab qolish |
| Naqd pulga chiqarish | Yo'q, faqat do'konda xarid uchun |
| Partnyorga to'lov sanasi | Oyiga bir marta |
| Narxlarni yaxlitlash | Eng yaqin 1 000 so'mgacha yuqoriga (`round_step=1000`) |
| Soliq va partnyorga to'lov rasmiylashtirilishi | Buxgalter bilan maslahat, YaTT/MChJ ro'yxatdan o'tish |
| Oferta, maxfiylik, keshbek va partnyor qoidalari matni | Yuridik matn tayyorlash |
| BTS bilan API shartnoma | BTS bilan bog'lanib aniqlash |

---

## 15. Claude Code (yoki boshqa AI yordamchi) bilan ishlash tartibi

Bu faylni loyiha papkasiga `PLAN.md` qilib qo'ying va har bosqichni alohida so'rang:

```
PLAN.md ni o'qi. 1-bosqichni bajar: loyiha strukturasi, Docker, accounts va shops
applarini yoz. Har bir modelga admin qo'sh va testlar yoz. Tugagach nima qilganingni
ayt, keyingi bosqichga o'zing o'tma.
```

Har bosqichdan keyin kodni ishga tushirib tekshiring, testlar o'tganidan keyingina keyingisiga o'ting. Pul bilan bog'liq qismlarni (5.6, 5.7, 6, 7 bo'limlar) alohida diqqat bilan ko'rib chiqing.

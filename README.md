# KeshbekMarket — Marketplace Platforma (Django 5 + Celery + BTS + Keshbek + Partnyor)

Xitoydan tovar olib kelib sotadigan, Uzum Market uslubidagi o'zbekistonlik marketplace platforma.

## Asosiy imkoniyatlar

- **Do'konlar va hududlar (`shops`)**: Admin tomonidan boshqariladigan do'konlar, O'zbekistonning 14 ta hududi bo'yicha yetkazish filtri.
- **Katalog va avtomatik narx hisobi (`catalog`)**: `sotuv narxi = (asl narx + Xitoy dostavkasi) * baravar` (1 000 so'mgacha yaxlitlash), foyda, keshbek (10%) va partnyor ulushi (7%) avtomatik hisoblanadi.
- **Savat va buyurtmalar (`orders`)**: Sessiya savati (bitta buyurtmada bitta do'kon), buyurtma paytidagi narx va foizlarni `OrderItem` da muzlatish.
- **BTS Pochta (`delivery`)**: Viloyat va og'irlik bo'yicha alohida pochta puli hisobi, treking raqami.
- **Keshbek (`cashback`)**: Faqat belgilangan keshbek paketlaridan 10% bevosita taklif qilgan odamga tushadi; 7 kunlik qaytarish muddati (`PENDING` -> `AVAILABLE`), 180 kunlik amal qilish muddati, qaytarishda bekor qilish.
- **Partnyorlik (`partners`)**: Ariza bilan ulanish, mijoz nima sotib olishidan qat'i nazar tovar narxidan 7%, qaytarishda bekor qilish, oylik to'lov boshqaruvi.
- **To'lovlar (`payments`)**: Click, Payme, Uzum webhooklari (imzo tekshiruvi va idempotentlik).
- **Dashboard (`dashboard`)**: Sotuv, tannarx, keshbek, partnyor, sof foyda, qarzlar, qaytarishlar, reklama xarajati (CAC) va buyurtma boshqaruvi.

## Ishga tushirish (Lokal)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # yoki SQLite uchun DATABASE_URL ni o'chiring
python manage.py migrate
python manage.py seed_regions
python manage.py createsuperuser
python manage.py runserver
```

## Docker bilan ishga tushirish

```bash
cp .env.example .env
docker compose up --build
```

## Testlar

```bash
.venv/bin/pytest -v
```

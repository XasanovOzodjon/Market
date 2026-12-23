# AGENTS.md — KeshbekMarket AI Agentlar Boshqaruv Qoidalari

## 1. Loyiha haqida qisqacha
**KeshbekMarket** — Xitoydan tovar olib kelib sotadigan, Uzum Market uslubidagi Django 5 marketplace.
Uchta alohida domen bitta kod bazasida ishlaydi: mijozlar sayti (`keshbekmarket.uz`), xodimlar admin paneli (`adm.keshbekmarket.uz`) va partnyorlar kabineti (`partner.keshbekmarket.uz`).
Narx formulasi: `(asl narx + dostavka) × 1.8`; keshbek paketlariga 10% (bevosita taklif qilganga), partnyorlarga barcha tovardan 7% (pochta pulisiz).

Bog'liq hujjatlar:
- [PROJECT.md](PROJECT.md) — maqsad, biznes qoidalari, qamrov va lug'at.
- [PLAN.md](PLAN.md) — asosiy texnik reja.
- [TASKS.md](TASKS.md) — vazifalar jadvali, bog'liqliklar, `SO'ROVLAR` va `Ochiq savollar`.
- [PROGRESS.md](PROGRESS.md) — topshirish (handoff) jurnali.
- [docs/oferta_maxfiylik_va_admin_prompt.md](docs/oferta_maxfiylik_va_admin_prompt.md) — huquqiy hujjatlar qoralamasi va admin/domenlar texnik prompti.
- [docs/faq_savol_javoblar_prompt.md](docs/faq_savol_javoblar_prompt.md) — Yordam markazi (FAQ) prompti.

### Tasdiqlangan mahsulot va jarayon qoidalari (barcha AI agentlar uchun)
- **Public sayt (`keshbekmarket.uz`):** mijozlarga ko'rinadigan sahifalarda **"Xitoy"/"Xitoydan"** hamda **"partnyor"/"partnyorlik"** so'zlari/havolalari bo'lmasin.
- **Admin 2FA (`adm.`):** saytda `/2fa/setup/` bo'lmaydi; 2FA **faqat `python manage.py createsuperuser` paytida terminalda** ulanadi (`Ctrl+C` da yarim akkaunt avtomatik o'chiriladi).
- **SMS OTP (`DEBUG=True`):** barcha kodlar `123466`, 5 xato urinishdan keyin IP 30 daqiqaga blok, sahifa yangilanganda 1-bosqichga qaytish, 2 daqiqa qayta yuborish taymeri, 30 daqiqada max 3 ta SMS.
- **Kod uslubi:** yangi va o'zgargan kodlarga qisqa **o'zbekcha izoh (comment)** qo'shib boring.
- **Repo:** iloji boricha bitta papkada branchlar bilan ishlang (keraksiz alohida worktree papkalarini qoldirmang).

## 2. Ish boshlashdan oldingi tartib
1. `AGENTS.md`, `TASKS.md` va `PROGRESS.md` ni to'liq o'qi.
2. `TASKS.md` dan bog'liqligi (`Bog'liqlik`) bajarilgan va o'z agentingga tegishli `todo` vazifani tanla.
3. Vazifani `TASKS.md` da `in_progress` qilib o'zingga egalla (claim) va o'zgartirishni saqla.
4. Faqat o'z Git shoxingda (`branch`) va alohida `git worktree` papkangda ishla.

## 3. Texnologiyalar va asosiy buyruqlar
Stack: Python 3.12 (lokal kompyuterda 3.14.4), Django 5.2, DRF, PostgreSQL 16 (lokal fallback: SQLite), Celery + Redis, Django Templates + HTMX + Tailwind CSS, Argon2, pytest + pytest-django.

```bash
# Virtual muhit
source .venv/bin/activate

# Tizim tekshiruvi va migratsiya
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations
.venv/bin/python manage.py migrate

# Testlar
.venv/bin/pytest -v

# Lint (hozircha requirements.txt da yo'q; o'rnatishdan oldin inson ruxsati kerak)
# ruff check .
```

## 4. Egalik jadvali
Har bir agent **faqat** o'ziga biriktirilgan papka va fayllarni o'zgartiradi:

| Agent | Egalik (papka / fayllar) | Mas'uliyati |
|---|---|---|
| **Agent-Core** | `config/`, `apps/core/`, `apps/accounts/`, `apps/shops/`, `apps/catalog/`, `apps/orders/`, `apps/payments/`, `apps/delivery/`, `apps/cashback/`, `apps/partners/`, `templates/` (umumiy va mijoz sahifalari), `Dockerfile`, `docker-compose.yml`, `requirements.txt`, `README.md`, `manage.py`, `pytest.ini`, `.env.example`, `.gitignore` | Asosiy infratuzilma, domen ajratish, modellar, servislar, migratsiyalar, Celery, Docker, mijozlar sayti sahifalari. |
| **Agent-Admin** | `apps/backoffice/`, `apps/dashboard/`, `templates/backoffice/`, `templates/dashboard/`, `static/backoffice/` | `adm.` boshqaruv paneli, rollar (RBAC), 2FA, audit jurnali, dashboard, hisobotlar, eksport. |
| **Agent-Legal** | `apps/legal/`, `templates/legal/`, `tests/test_legal*.py` | Huquqiy hujjatlar (`offer`, `privacy`, `partner_terms`), versiya nazorati, rozilik (`UserConsent`), `/offer/`, `/privacy/`, arxiv sahifalari. |
| **Agent-Partner** | `apps/partners_portal/`, `templates/partners_portal/`, `templates/partner_base.html`, `tests/test_partners_portal*.py` | `partner.` sayti: kirish, ariza, kabinet, havola/QR, anonim mijoz daromadlari. |
| **Agent-FAQ** | `apps/faq/`, `templates/faq/`, `tests/test_faq*.py` | Yordam markazi modellari, ochiq FAQ sahifalari, qidiruv, fikr-mulohaza va seed ma'lumotlari. |
| **Agent-Review** | *(O'zgartirish huquqi yo'q — faqat o'qiydi)* | Kod sifati, xavfsizlik, testlar, qoidalarga rioya qilinishini tekshiradi va `TASKS.md` ga izoh yozadi. |

> **Ziddiyat hal qilindi:** `apps/dashboard/` (v1 da yaratilgan) va `apps/backoffice/` birgalikda `Agent-Admin` ga tegishli. `apps/partners/` dagi modellar/servislar `Agent-Core` da qoladi; `partner.` interfeysi esa `Agent-Partner` (`apps/partners_portal/`) da rivojlantiriladi. Batafsil: `PROGRESS.md`.

## 5. Umumiy (xavfli) fayllar qoidasi
- `config/settings/*`, `config/urls*.py`, `config/celery.py`, mavjud core app'larning `models.py` va migratsiyalari, `requirements.txt` hamda umumiy `templates/base.html` ni **faqat `Agent-Core`** o'zgartiradi.
- `Agent-Admin`, `Agent-Legal` yoki `Agent-Partner` ga shu fayllarda o'zgarish kerak bo'lsa, **o'zi tahrirlamaydi** — `TASKS.md` dagi **SO'ROVLAR** bo'limiga yozadi va `Agent-Core` bajarishini kutadi (kerak bo'lsa vazifani `blocked` deb belgilaydi).
- Har bir yangi app (`apps/legal`, `apps/partners_portal`, `apps/backoffice`) ning `INSTALLED_APPS`, `urls_*.py` va `celery.py` ga ulanishini `Agent-Core` bajaradi.

## 6. Shartnomalar (interfeys)
Boshqa agentlar biznes mantiqni qayta yozmasin — faqat mavjud servis funksiyalarni chaqirsin, ichki implementatsiyasini o'zgartirmasin:
- **Narx hisobi:** faqat `apps/catalog/pricing.py` (`money`, `round_up_to`, `calc_prices`).
- **Keshbek:** faqat `apps/cashback/services.py` (`get_balance`, `get_pending_balance`, `max_cashback_for_cart`, `spend_cashback`, `register_earning_on_paid`, `cancel_on_return`, `release_pending`).
- **Partnyorlik:** faqat `apps/partners/services.py` (`register_partner_earning`, `cancel_partner_earning`, `release_partner_earnings`, `mark_earnings_paid`).
- **Buyurtma oqimi:** faqat `apps/orders/services.py` (`create_order_from_cart`, `mark_paid`, `mark_shipped`, `mark_delivered`, `mark_returned`, `mark_cancelled`).
- **Yetkazish:** faqat `apps/delivery/services.py` (`calculate_delivery_cost`, `create_shipment`).
- **To'lovlar:** faqat `apps/payments/services.py` (`process_payment_webhook`, `verify_provider_signature`).
- **Audit va ruxsatlar:** faqat `apps/backoffice/services.py` (`log_audit`, `user_has_perm`, `ensure_default_roles`) va `apps/backoffice/decorators.py` (`@staff_required`).

## 7. Git qoidalari
- `main` (va `develop`) shoxiga to'g'ridan-to'g'ri commit yoki push **qilma**.
- Shox nomi: `agent/<agent-nomi>/<vazifa-id>` (masalan: `agent/agent-legal/T-015`).
- Kichik, bitta mantiqiy o'zgarishga ega commit'lar qil (xabarda vazifa ID bo'lsin, masalan: `T-015: add LegalDocument models`).
- Har agent o'zining alohida `git worktree` papkasida ishlasin: `git worktree add ../Market-<vazifa-id> -b agent/<agent-nomi>/<vazifa-id>`.
- Shoxlarni birlashtirishni (merge) **faqat inson** bajaradi (`Agent-Review` tasdiqlagandan keyin).

## 8. Taqiqlar
- Ruxsatsiz yangi kutubxona qo'shma (`requirements.txt` ni `Agent-Core` faqat inson tasdig'idan keyin yangilaydi).
- `.env` fayli, parollar va maxfiy kalitlarga tegma; kodga secret yozma.
- Boshqa agent egallagan papka/fayllarni o'zgartirma.
- Mavjud testni o'chirib, skip qilib yoki assert'ni susaytirib "tuzatma".
- Pul, keshbek, partnyor foizi, to'lov webhooki, ruxsatlar (RBAC) yoki huquqiy rozilik mantiqini testsiz o'zgartirma.

## 9. "Tayyor" mezoni
Vazifa faqat quyidagilarning barchasi bajarilganda `review` (yoki `done`) ga o'tkaziladi:
- Vazifaning `TASKS.md` dagi barcha shartlari bajarildi.
- Tegishli avtomatik testlar yozildi va `.venv/bin/pytest -v` to'liq o'tdi.
- `.venv/bin/python manage.py check` toza (lint sozlangach lint ham toza).
- `TASKS.md` da holat yangilandi.
- `PROGRESS.md` ga topshirish (handoff) yozuvi qo'shildi.

## 10. Noaniqlik bo'lsa
- Taxmin qilib davom etma.
- Savolni `TASKS.md` dagi **Ochiq savollar** bo'limiga yoz (vazifa ID bilan).
- Vazifa holatini `blocked` ga o'tkaz va to'xta — inson qaror qilgach davom et.

# TASKS.md — Reja, Vazifalar va Holat

Holat qiymatlari: `todo` | `in_progress` | `review` | `done` | `blocked`.
Ish tartibi: **0-bosqich (ASOS)** ketma-ket `Agent-Core` tomonidan bajariladi. Undan keyingi **1–4-yo'nalishlar** parallel ishlashi mumkin.

## 0-bosqich: ASOS (Agent-Core, ketma-ket)

| ID | Vazifa | Agent (egasi) | Holat | Bog'liqlik | "Tayyor" mezoni |
|---|---|---|---|---|---|
| T-001 | Loyiha skeleti, Docker (`Dockerfile`, `docker-compose.yml`), `.env.example`, `config/settings/*`, Celery | Agent-Core | done | — | `manage.py check` toza, `config` va 9 app ulangan |
| T-002 | `accounts` modeli (`User`, `PhoneOTP`), telefon normalizatsiyasi, OTP servisi, referal/partnyor middleware | Agent-Core | done | T-001 | Migratsiyalar qo'llangan, OTP rate limit testi o'tgan |
| T-003 | `shops` (`Region`, `Shop`), `geo.py`, `seed_regions` va `seed_demo` buyruqlari | Agent-Core | done | T-001 | 14 hudud filtri va geolokatsiya testi o'tgan |
| T-004 | `catalog` (`Category`, `Product`, `ProductImage`), `pricing.py` (1.8x + yaxlitlash) | Agent-Core | done | T-003 | `calc_prices` aniq namuna testi o'tgan |
| T-005 | `delivery` (`DeliveryRate`), `orders` (`Cart`, `Order`, `OrderItem`, xizmatlar) | Agent-Core | done | T-004 | Bitta do'kon savati, narx muzlatish, qaytarish testi o'tgan |
| T-006 | `cashback` va `partners` modellari, servislari va Celery beat vazifalari | Agent-Core | done | T-005 | `pending→available`, muddat, qaytarish, minus balans testlari o'tgan |
| T-007 | `payments` (`Payment`, Click/Payme/Uzum webhook MVP) | Agent-Core | done | T-005 | Imzo tekshiruvi va idempotentlik testlari o'tgan |
| T-008 | 3 domen URL ajratish (`urls_public`, `urls_admin`, `urls_partner`), `DomainRoutingMiddleware`, `SiteIsolationMiddleware`, `CustomerAuthBackend`/`StaffAuthBackend`, Argon2, host-only cookie | Agent-Core | done | T-007 | `test_stage1_domains_auth_audit.py` dagi 11 test o'tgan |
| T-009 | `apps/backoffice` asosi: `Role`, `StaffProfile`, `LoginAttempt`, o'zgarmas `AuditLog`, TOTP 2FA, rate limit, IP allowlist, 8 soat sessiya | Agent-Core | done | T-008 | 29/29 pytest o'tgan |
| T-010 | `PLAN.md` ni loyiha ildiziga qo'shish va `CASHBACK_HOLD_DAYS` ni tasdiqlangan qiymatga (7 yoki 10 kun) moslash | Agent-Core | blocked | Ochiq savol #1, #2 | `PLAN.md` joyida, sozlama va testlar mos |
| T-011 | `requirements.txt` ga kerakli paketlarni (ruxsatdan keyin) qo'shish: `nh3` (yoki `bleach`), `qrcode`, `openpyxl`, `ruff` | Agent-Core | blocked | Ochiq savol #6 | `pip install` va `pytest` o'tgan |
| T-012 | `accounts/models.py` va boshqa umumiy sozlamalar bo'yicha `Agent-Legal` / `Agent-Admin` / `Agent-Partner` so'rovlarini ulash (`INSTALLED_APPS`, `urls_*.py`, `celery.py`) | Agent-Core | todo | T-010 | Yangi app'lar URL va Celery ga ulangan |

## 1-yo'nalish: Huquqiy hujjatlar (`apps/legal`, Agent-Legal)

| ID | Vazifa | Agent (egasi) | Holat | Bog'liqlik | "Tayyor" mezoni |
|---|---|---|---|---|---|
| T-020 | `LegalDocument`, `LegalDocumentVersion`, `UserConsent` modellari + immutability (`published` o'zgarmas, bitta joriy versiya, sha256) | Agent-Legal | todo | T-011 | Model qoidalari va migratsiya bo'yicha so'rov/testlar tayyor |
| T-021 | A1 (`offer`) va A2 (`privacy`) qoralamalarini `draft` v1 sifatida data migration/fixture bilan kiritish + `partner_terms` hujjatini yaratish | Agent-Legal | todo | T-020 | 1-versiya `draft`, `[___]` joylar saqlangan |
| T-022 | Xavfsiz Markdown render (`nh3`/`bleach`) va ochiq sahifalar: `/offer/`, `/privacy/`, `/offer/v/<number>/`, `/privacy/v/<number>/` | Agent-Legal | todo | T-020, T-011 | XSS testidan o'tgan, versiya va sana ko'rinadi |
| T-023 | Rejalashtirilgan e'lon (`effective_from` → `scheduled` → `published`) servisi + Celery vazifasi + rollback (nusxadan yangi versiya) | Agent-Legal | todo | T-020 | Celery vazifa va rollback testlari o'tgan |
| T-024 | Ro'yxatdan o'tish va checkout uchun rozilik tekshiruvi + `UserConsent` yozish (IP, user_agent, source) | Agent-Legal | todo | T-020, T-012 | Rozilik belgilanmasa rad etish testi o'tgan |
| T-025 | `requires_reacceptance=True` to'siq sahifasi (checkout/kirishda) va foydalanuvchi kabinetida "Mening rozilik tarixim" + o'chirish so'rovi | Agent-Legal | todo | T-024 | To'siq va qaytarib olish testlari o'tgan |

## 2-yo'nalish: Admin panel (`apps/backoffice`, Agent-Admin)

| ID | Vazifa | Agent (egasi) | Holat | Bog'liqlik | "Tayyor" mezoni |
|---|---|---|---|---|---|
| T-030 | Dashboard bosh sahifasi: kunlik/haftalik/oylik sotuv, foyda, buyurtmalar, qarzlar, qaytarishlar, kam qoldiq va grafiklar | Agent-Admin | todo | T-009 | `@staff_required`, filter + testlar o'tgan |
| T-031 | Tovarlar CRUD + **JS jonli narx hisobi** (`pricing.py` bilan bir xil: sotuv, keshbek, partnyor, foyda, foyda %, <15% ogohlantirish) | Agent-Admin | todo | T-009 | Forma va ommaviy narx o'zgartirish testlari o'tgan |
| T-032 | Kategoriyalar, do'konlar (hudud tanlash) va viloyatlar boshqaruvi + qidiruv/filtr/sahifalash | Agent-Admin | todo | T-009 | RBAC tekshiruvi va CRUD testlari o'tgan |
| T-033 | Buyurtmalar boshqaruvi: status o'tishlari, BTS treking kiritish, qaytarishni qabul/rad qilish, izoh va tarix (audit bilan) | Agent-Admin | todo | T-009 | Holat o'tishlari va audit yozuvi testlari o'tgan |
| T-034 | Yetkazib berish (BTS tariflari: 1 kg, har keyingi kg, muddat) CRUD | Agent-Admin | todo | T-009 | Tarif hisobi va CRUD testlari o'tgan |
| T-035 | Mijozlar bo'limi: profil, buyurtmalar, keshbek, referal daraxti, rozilik tarixi, bloklash, shubhali holatlar (bir manzil/karta/qurilma) | Agent-Admin | todo | T-009, T-024 | RBAC va filtr testlari o'tgan |
| T-036 | Keshbek bo'limi: tranzaksiyalar ro'yxati, jami qarz, sabab bilan qo'lda tuzatish (audit jurnaliga yoziladi) | Agent-Admin | todo | T-009 | Sababsiz tuzatish bloklanadi, audit testi o'tgan |
| T-037 | Partnyorlar bo'limi: arizalar (tasdiqlash/rad + sabab), foizni alohida o'zgartirish, to'lashga tayyor summalar, to'lov yaratish (chek/izoh) | Agent-Admin | todo | T-009 | RBAC (`accountant`) va to'lov testlari o'tgan |
| T-038 | To'lovlar bo'limi: barcha to'lovlar, holat filtri, qaytarilgan pullar | Agent-Admin | todo | T-009 | Qidiruv, filtr, sahifalash testi o'tgan |
| T-039 | Sozlamalar (singleton model orqali): baravar, keshbek %, partnyor %, qaytarish/ushlab turish/amal qilish muddati, SMS shablon, aloqa | Agent-Admin | todo | T-012 | Har o'zgarish audit jurnaliga yoziladi |
| T-040 | Huquqiy hujjatlar boshqaruvi: versiyalar, Markdown tahrirlagich + preview, `difflib` diff, e'lon/rejalashtirish/rollback (faqat superadmin), statistika va CSV eksport | Agent-Admin | todo | T-020, T-023 | Kontent menejer e'lon qila olmasligi testi o'tgan |
| T-041 | Kontent (bannerlar, statik sahifalar) va Xodimlar/Rollar CRUD (xodim qo'shish, rol berish, 2FA tiklash) | Agent-Admin | todo | T-009 | Ruxsat va audit testlari o'tgan |
| T-042 | Hisobotlar (kun/oy/tovar/do'kon/viloyat, reklama xarajati, CAC) va barcha bo'limlarga CSV/Excel eksport | Agent-Admin | todo | T-030, T-011 | Eksport fayllari to'g'ri shakllanadi |

## 3-yo'nalish: Partnyor kabineti (`apps/partners_portal`, Agent-Partner)

| ID | Vazifa | Agent (egasi) | Holat | Bog'liqlik | "Tayyor" mezoni |
|---|---|---|---|---|---|
| T-050 | `partner.` kirish (telefon + SMS OTP) va ariza sahifasi (`partner_terms` roziligi — `UserConsent source=partner_apply`) | Agent-Partner | todo | T-008, T-020, T-012 | Roziliksiz ariza rad etiladi |
| T-051 | Partnyor kabineti: shaxsiy havola, QR kod, ulangan mijozlar soni, buyurtmalar, daromad (`pending`/`available`/`paid`), to'lovlar tarixi | Agent-Partner | todo | T-050, T-011 | QR render va summa hisoblari testi o'tgan |
| T-052 | Anonim mijoz ma'lumotlarini himoya qilish: partnyor telefon, manzil va to'liq ismni **ko'rmasin** (faqat `"Mijoz #<id>"`, sana, summa, foiz) | Agent-Partner | todo | T-051 | Template va view'da PII yo'qligi testi o'tgan |

## 4-yo'nalish: Mijozlar sayti integratsiya va Deploy (Agent-Core)

| ID | Vazifa | Agent (egasi) | Holat | Bog'liqlik | "Tayyor" mezoni |
|---|---|---|---|---|---|
| T-060 | Mijozlar saytiga huquqiy sahifalar havolalari (footer), ro'yxatdan o'tish/checkout rozilik katakchalari (oldindan belgilanmagan) va "Mening rozilik tarixim" ni ulash | Agent-Core | todo | T-024, T-025 | End-to-end testlar o'tgan |
| T-061 | Production Nginx konfiguratsiyasi (3 ta server blok, HTTPS, HSTS), `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `README.md` (`.local` hosts yo'riqnomasi, deploy, birinchi superadmin) | Agent-Core | todo | T-042, T-052, T-060 | Nginx sintaksisi va README to'liq |
| T-062 | Real SMS provayder (Eskiz.uz / Playmobile) integratsiyasi | Agent-Core | blocked | Ochiq savol #4 | Test rejimda SMS yuborish va rate limit o'tgan |
| T-063 | Rasmiy merchant protokollari (Click Prepare/Complete, Payme JSON-RPC, Uzum) | Agent-Core | blocked | Ochiq savol #5 | Sandbox webhook testlari o'tgan |
| T-064 | To'liq 3 tilli (uz / ru / en) Django i18n tizimi: `.po`/`.mo` kataloglar (764 kalit), `SiteLocaleMiddleware`, `/i18n/setlang/`, til almashtirgich UI, FAQ `en` maydonlari, `compile_i18n` buyrug'i | Agent-Core | review | T-009 | 73/73 pytest, `compile_i18n --check`, `manage.py check` toza |

## 5-yo'nalish: Yordam markazi / FAQ (Agent-FAQ)

| ID | Vazifa | Agent (egasi) | Holat | Bog'liqlik | "Tayyor" mezoni |
|---|---|---|---|---|---|
| T-080 | FAQ modellari, sozlama o'zgaruvchilari servisi, versiyalar, xavfsiz seed buyrug'i | Agent-FAQ | review | — | Modellar, seed va unit testlar tayyor; app ulanishi bo'yicha so'rov Core'ga berilgan |
| T-081 | Ochiq FAQ sahifalari: auditoriya, qidiruv, feedback, SEO, cache va til | Agent-FAQ | todo | T-080 | Public va partner sahifalari testlari o'tgan |
| T-082 | Admin FAQ bo'limlari va savol-javob CRUD, Markdown preview, nashr/arxiv, ruxsat/audit | Agent-FAQ | todo | T-080, T-012 | `faq.publish` va kontent menejer oqimi testlari o'tgan |
| T-083 | Versiyalar diff/rollback, ommaviy amallar, import/eksport, statistika va hisobotlar | Agent-FAQ | todo | T-082 | Xavfsiz boshqaruv va statistik testlar o'tgan |
| T-084 | Seed FAQ matnlarini tekshirish, yordam komponentlari va sayt integratsiyasi | Agent-FAQ | todo | T-081, T-082, T-060 | Seed qoralama, help link va regressiya testlari o'tgan |
| T-085 | FAQ uchun uz/ru/en demo sahifa va `/{til}/faq` URL yo'llari | Agent-FAQ | done | T-080 | Uch til testi va lokal HTTP tekshiruvi o'tgan |

## 6-yo'nalish: Tekshiruv va QA (Agent-Review)

| ID | Vazifa | Agent (egasi) | Holat | Bog'liqlik | "Tayyor" mezoni |
|---|---|---|---|---|---|
| T-070 | 1-bosqich (`T-008`, `T-009`) xavfsizlik va kod tekshiruvi: domen ajratish, 2FA, RBAC, audit immutability | Agent-Review | todo | T-009 | `TASKS.md` ga review izohi yozildi |
| T-071 | `apps/legal` (`T-020`–`T-025`) tekshiruvi: XSS, immutability, rozilik, qayta rozilik | Agent-Review | todo | T-025 | Review izohi yozildi |
| T-072 | `apps/backoffice` (`T-030`–`T-042`) tekshiruvi: RBAC, audit, narx formulasi, eksport | Agent-Review | todo | T-042 | Review izohi yozildi |
| T-073 | `apps/partners_portal` (`T-050`–`T-052`) tekshiruvi: PII sizmasligi (telefon/manzil/ism), rozilik | Agent-Review | todo | T-052 | Review izohi yozildi |
| T-074 | Yakuniy release review (barcha testlar, xavfsizlik, `DEBUG=False`, backup rejasi) | Agent-Review | todo | T-061, T-071, T-072, T-073 | Release tayyorlik xulosasi yozildi |
| T-075 | Yordam markazi tekshiruvi: Markdown XSS, auditoriya, RBAC, PII va qidiruv | Agent-Review | todo | T-084 | FAQ xavfsizlik review izohi yozildi |

---

## SO'ROVLAR
Agentlar boshqa agent egallagan fayllarda (ayniqsa `config/`, `models.py`, migratsiyalar, `templates/base.html`) o'zgarish kerak bo'lsa shu yerga yozadi:

| Sana | So'ragan agent | Kimga | Vazifa ID | Kerakli o'zgarish | Holat |
|---|---|---|---|---|---|
| 2026-12-22 | — | Agent-Core | — | *(Yangi so'rovlar shu yerga qo'shiladi)* | — |
| 2026-12-22 | Agent-FAQ | Agent-Core | T-080 | `apps.faq` ni `INSTALLED_APPS` ga ulash (FAQ modellarini migratsiya/test qilish uchun). T-081 bosqichida `urls_public.py` va `urls_partner.py` ga FAQ route, T-082 da admin route ulanishi so'raladi. | `apps.faq` bajarildi; qolgan route'lar keyingi bosqichlarda |
| 2026-12-22 | Agent-FAQ | Agent-Core | T-080 | `SiteSettings` ga FAQ qiymatlari uchun `faq_return_days`, `faq_cashback_percent`, `faq_cashback_hold_days`, `faq_cashback_expire_months`, `faq_partner_percent`, `support_telegram`, `support_phone`, `support_hours`, `company_name`, `site_name` maydonlarini qo'shish. | Ochiq |

## Ochiq savollar
Inson yoki yurist tasdiqlashi kerak bo'lgan savollar (taxmin qilinmaydi):

1. **Qaytarish va keshbek ushlab turish muddati (T-010):** `oferta_maxfiylik_va_admin_prompt.md` da **10 kun**, lekin `marketplace_django_loyiha.md` va hozirgi `config/settings/base.py` da `CASHBACK_HOLD_DAYS = 7`. Qaysi biri yakuniy?
2. **`PLAN.md` joylashuvi (T-010):** `marketplace_django_loyiha.md` loyiha ildiziga `PLAN.md` qilib nusxalanishi kerak (hozir `/home/ozod/Загрузки/` da). Nusxalaymizmi?
3. **Brend va domen tasdiqlanishi:** "KeshbekMarket" nomi va `keshbekmarket.uz` domeni bo'shligi tasdiqlanganmi?
4. **SMS provayder (T-062):** Eskiz.uz yoki Playmobile? Shartnoma/API kalitlar qachon beriladi?
5. **To'lov tizimlari (T-063):** Birinchi bo'lib qaysi biri (Click, Payme yoki Uzum) rasmiy merchant shartnomasiga ulanadi?
6. **Yangi kutubxonalar (T-011):** `nh3` (yoki `bleach`), `qrcode`, `openpyxl` va lint uchun `ruff` ni `requirements.txt` ga qo'shishga ruxsat bormi?
7. **Huquqiy hujjat `[___]` maydonlari va yurist tekshiruvi (T-021):** YaTT/MChJ nomi, STIR, manzil, aloqa ma'lumotlari, qaytarish muddati/ish kuni, qaytarilmaydigan tovarlar ro'yxati (`lex.uz`), shaxsiy ma'lumotlarni O'zbekiston serverlarida saqlash talabi.
8. **`ALLOW_SELF_REFERRAL` siyosati:** Hozir `True` (qo'llanmaga ko'ra). Firibgarlik xavfi sababli o'zini o'zi taklif qilishga cheklov qo'yiladimi yoki shunday qoladimi?
9. **Dashboard partnyor foizi hisobi:** `apps/dashboard/stats.py` hozir partnyori yo'q buyurtmalarga ham `partner_percent` (7%) ni ayirib eng yomon holatni ko'rsatmoqda. Real partnyor daromadlari (`PartnerEarning`) bo'yicha hisoblansinmi?
10. **BTS API integratsiyasi:** BTS bilan API shartnoma bormi yoki MVP da treking faqat qo'lda kiritiladimi?
11. **Soliq va partnyorga to'lov rasmiylashtirilishi:** Buxgalter bilan YaTT/MChJ va partnyorga oylik to'lov tartibi tasdiqlanganmi?
12. **Lokal Python versiyasi:** Bu kompyuterda Python `3.14.4`, `Dockerfile` da `3.12`. Lokal ish uchun `3.12` o'rnatiladimi yoki Docker ishlatiladimi?

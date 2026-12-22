# PROJECT.md — KeshbekMarket

## Loyiha maqsadi
**KeshbekMarket** — Xitoydan tovar olib kelib O'zbekiston bo'ylab sotadigan, Uzum Market uslubidagi marketplace platforma.
Platforma mijozlarga qulay va arzon xarid, taklif qilgan do'stlar uchun keshbek bonusi va tasdiqlangan partnyorlar uchun barqaror daromad imkoniyatini beradi.
Do'konlarni faqat platforma egasi (admin) yaratadi va boshqaradi.

## Uchta sayt (bitta kod bazasi, alohida domenlar)

| Domen | Auditoriya | Kirish usuli | Asosiy vazifasi |
|---|---|---|---|
| `keshbekmarket.uz` *(lokal: `keshbekmarket.local`)* | Mijozlar | Telefon + SMS kod | Hudud tanlash, katalog, savat, buyurtma, to'lov, keshbek hamyoni, ommaviy oferta va maxfiylik siyosati, rozilik tarixi. Admin/xodim kirishiga hech qanday havola bo'lmaydi. |
| `adm.keshbekmarket.uz` *(lokal: `adm.keshbekmarket.local`)* | Xodimlar (RBAC) | Parol + 2FA (TOTP), rate limit, IP allowlist, 8 soatlik sessiya | Tovarlar (jonli narx hisobi), do'konlar, buyurtmalar, BTS tariflari, mijozlar, keshbek, partnyorlar, to'lovlar, huquqiy hujjatlar versiyalari, sozlamalar, xodimlar/rollar, o'zgarmas audit jurnali, hisobotlar. |
| `partner.keshbekmarket.uz` *(lokal: `partner.keshbekmarket.local`)* | Partnyorlar | Telefon + SMS kod | Partnyorlik arizasi, tasdiqlangach shaxsiy havola/QR kod, ulangan mijozlar soni, buyurtmalar va daromad (mijozning telefon, manzil va to'liq ismini ko'rmaydi). |

## Biznes qoidalari
- **Narx formulasi:** `tannarx = asl narx + Xitoydan dostavka`; `sotuv narxi = tannarx × baravar` (odatda `1.80`, eng yaqin `1 000` so'mgacha yuqoriga yaxlitlanadi).
  - *Namuna:* `(80 000 + 20 000) × 1.8 = 180 000` so'm → keshbek 10% (`18 000`), partnyor 7% (`12 600`), sof foyda `49 400` (`27.4%`).
- **Keshbek (10%):** faqat "keshbek paketi" deb belgilangan tovarlarga. Do'st to'lovni to'liq amalga oshirgach, **bevosita taklif qilgan** mijozga `pending` holatda yoziladi. Qaytarish/ushlab turish muddati o'tgach `available` bo'ladi. Balansdan paket narxigacha (100%) ishlatiladi, pochta puliga ishlatilmaydi. Amal qilish muddati: **6 oy (180 kun)**.
- **Partnyorlik (7%):** hamma uchun emas — ariza asosida tasdiqlanadi. Ro'yxatdan o'tishda partnyor havolasi orqali ulangan mijoz **nima sotib olsa ham** (pochta puli bundan mustasno) partnyorga `7%` yoziladi. Oyiga bir marta kartaga to'lanadi.
- **Qaytarish va keshbek ushlab turish muddati:**
  - `oferta_maxfiylik_va_admin_prompt.md` hujjatiga ko'ra: **10 kun**.
  - *Diqqat:* eski `PLAN.md` (`marketplace_django_loyiha.md`) va hozirgi `config/settings/base.py` da `CASHBACK_HOLD_DAYS = 7`. Yakuniy qiymat `TASKS.md` → **Ochiq savollar** da tasdiqlanishi kerak.
  - Tovar qaytarilsa shu buyurtmadan tushgan keshbek ham, partnyor daromadi ham bekor qilinadi (`cancelled`); agar keshbek allaqachon ishlatilgan bo'lsa, balans minusga tushib keyingi xariddan ushlab qolinadi.
- **Yetkazib berish:** BTS Pochta orqali, viloyat va og'irlik (kg, yuqoriga yaxlitlab) bo'yicha hisoblanadi. Pochta puli **tovar narxidan alohida** qator bo'lib qo'shiladi; keshbek va partnyor foizi undan hisoblanmaydi.
- **To'lov:** Click, Payme, Uzum Bank (imzo tekshiruvi va idempotent webhook).
- **Huquqiy hujjatlar:** ommaviy oferta (`offer`), maxfiylik siyosati (`privacy`), partnyorlik shartlari (`partner_terms`). Versiyali, e'lon qilingani o'zgarmas, arxiv ochiq, `UserConsent` da foydalanuvchi + versiya + vaqt + IP + qurilma saqlanadi.

## Qamrovga KIRMAYDIGANLAR (MVP)
- Tashqi sotuvchilar va ularning do'kon kabinetlari (hozircha sotuvchi faqat admin).
- Ko'p bosqichli (MLM) keshbek (faqat bevosita taklif qilganga tushadi).
- Keshbekni naqd pulga yechib olish yoki boshqa foydalanuvchiga o'tkazish.
- Alohida React/Vue frontend yoki mobil ilova (DRF API keyingi bosqichga qoldirilgan).
- Sharhlar, reytinglar, aksiyalar va sodiqlik darajalari.
- BTS bilan avtomatik API integratsiyasi (MVP da treking qo'lda kiritiladi).
- Ro'yxatdan o'tgandan keyin `referred_by` yoki `partner` bog'lanishini o'zgartirish.

## Muvaffaqiyat mezonlari (MVP tayyor deymiz, agar)
- 3 ta domen (`public`, `adm.`, `partner.`) alohida URLConf, host-only cookie va ajratilgan autentifikatsiya bilan ishlasa.
- `adm.` da parol + 2FA, RBAC, jonli narx kalkulyatorli tovar formasi, buyurtma/treking/qaytarish, partnyor to'lovi, sozlamalar va o'zgarmas audit jurnali ishlasa.
- `offer` va `privacy` hujjatlari versiya nazorati, arxiv va `UserConsent` rozilik oqimi bilan to'liq ishlasa.
- Pul, keshbek, partnyor, to'lov idempotentligi, domen ajratish va huquqiy rozilik testlari (`pytest`) 100% o'tsa.
- Production'da Docker + Nginx + HTTPS + backup bilan 2–3 do'kon va 1–2 viloyatda sinov ishga tushirish mumkin bo'lsa.

## Lug'at
- **Keshbek paketi** — "keshbek paketi" deb belgilangan tovar; xarididan taklif qilganga 10% keshbek tushadi va xaridida keshbek balansidan 100% gacha to'lash mumkin.
- **Keshbek** — sayt ichidagi bonus hisobi (naqd pul emas); tranzaksiyalardan dinamik hisoblanadi.
- **Kutilmoqda (`pending`)** — to'lov tasdiqlangan, lekin qaytarish muddati tugamagani uchun hali ishlatib bo'lmaydigan keshbek yoki partnyor daromadi.
- **Tayyor (`available`)** — qaytarish muddati o'tgan va qaytarilmagan: keshbekni xaridga ishlatish, partnyor daromadini kartaga to'lash mumkin.
- **Partnyor** — ariza bilan tasdiqlangan, o'z havolasiga ega hamkor (ulangan mijozlarning barcha xarididan 7%).
- **Qayta rozilik (`requires_reacceptance`)** — huquqiy hujjatning muhim yangi versiyasi chiqqanda foydalanuvchidan qayta tasdiq talab qilish belgisi.
- **Audit jurnali (`AuditLog`)** — muhim o'zgarishlarning tahrirlab va o'chirib bo'lmaydigan tarixi.

# KeshbekMarket: "Savollar va javoblar" (Yordam markazi) tizimi

Bu fayl ikki qismdan iborat:

- **A qism:** AI yordamchiga (Claude Code, Codex, Antigravity) beriladigan promt.
- **B qism:** boshlang'ich savol-javoblar (seed ma'lumot). Agent shuni bazaga yuklaydi, siz keyin admin paneldan tahrirlaysiz.

## Ishlatish tartibi

1. Bu faylni loyiha papkasiga qo'ying (masalan `docs/faq_savol_javoblar_prompt.md`).
2. Loyihada `AGENTS.md`, `TASKS.md`, `PLAN.md` bo'lishi kerak (agentlar uchun boshqaruv fayllari).
3. Agentga shunday buyruq bering: *"docs/faq_savol_javoblar_prompt.md faylini o'qi. A qismidagi promtni bajar, B qismini boshlang'ich ma'lumot sifatida ishlat."*
4. Admin panel (`adm.keshbekmarket.uz`) va asosiy modellar tayyor bo'lgandan keyin bajartiring, chunki FAQ boshqaruvi admin panelning bir bo'limi bo'ladi.

> Eslatma: B qismdagi javoblar oferta bilan bir xil bo'lishi shart (qaytarish 10 kun, keshbek, partnyor foizlari). Oferta o'zgarsa, FAQ ham o'zgarishi kerak. Shuning uchun promtda raqamlar o'zgaruvchi (`{{return_days}}` va hokazo) sifatida sozlamalardan olinadi.

---

# A QISM: PROMT

````
Sen tajribali Django dasturchisisan. Loyiha: KeshbekMarket (marketplace). Avval AGENTS.md, TASKS.md,
PLAN.md ni to'liq o'qi va ulardagi qoidalarga, egalik jadvaliga, git qoidalariga amal qil.

VAZIFA: "Savollar va javoblar" (Yordam markazi, FAQ) bo'limini qur va uni admin paneldan
(adm.keshbekmarket.uz) to'liq boshqariladigan qil.

Ish boshlashdan oldin:
1. TASKS.md ga quyidagi vazifalarni kichik bo'laklarga bo'lib qo'sh va o'zingga "egalla" (claim).
2. Yangi app yarat: apps/faq (modellar, ochiq sahifalar, servislar, testlar). Admin paneldagi boshqaruv
   qismi apps/backoffice ichida (faq_admin) bo'lsin. AGENTS.md dagi egalik jadvaliga apps/faq ni qo'sh.
3. Boshqa agentlarning papkalariga tegma. Umumiy fayllarga (settings, urls, migratsiya) tegish
   qoidasi AGENTS.md da yozilgan, shunga amal qil; kerak bo'lsa TASKS.md "SO'ROVLAR" ga yoz.
4. Hech narsani taxmin qilib ketma: noaniqlik bo'lsa TASKS.md "Ochiq savollar" ga yoz.

# 1. Maqsad va namuna

Uzum Market "Savollar va javoblar" sahifasiga o'xshash yordam markazi (o'z dizaynimiz bilan, matn va
rasmlarini nusxa ko'chirma). Tuzilishi:

- Chap tomonda bo'limlar (kategoriyalar) ro'yxati, har bo'lim ostida o'sha bo'limning savollari
  havola (anchor) sifatida ko'rinadi. Tanlangan bo'lim ajralib turadi.
- O'ng tomonda tanlangan bo'limning savollari ketma-ket: savol sarlavha, ostida javob matni
  (qalin matn, ro'yxat, havola, rasm bo'lishi mumkin).
- Yuqorida qidiruv qatori.
- Pastda "Savollaringiz bormi? Biz bilan bog'laning" bloki (Telegram bot, telefon; qiymatlar
  admin panel sozlamalaridan olinadi).
- Mobil qurilmada chap ro'yxat yuqoridagi ochiladigan menyuga aylansin.
- Har savol uchun doimiy havola (anchor): /help/<bo'lim-slug>/#<savol-slug>.

# 2. Domenlar va auditoriya

- keshbekmarket.uz/help/ : mijozlar uchun.
- partner.keshbekmarket.uz/help/ : partnyorlar uchun (faqat partnyor savollari).
- Har bo'lim va savolda "auditoriya" maydoni: customer / partner / both. Har sayt faqat o'z
  auditoriyasini ko'rsatsin.
- Admin panel adm.keshbekmarket.uz da, boshqa saytlar bilan sessiya umumiy emas (AGENTS.md dagi
  domen qoidalariga amal qil).

# 3. Ma'lumotlar modellari (apps/faq)

```python
class FaqCategory(models.Model):
    slug = models.SlugField(unique=True)
    title_uz = models.CharField(max_length=150)
    title_ru = models.CharField(max_length=150, blank=True)
    audience = models.CharField(max_length=10, choices=[("customer","Mijoz"),("partner","Partnyor"),("both","Ikkalasi")], default="customer")
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

class FaqItem(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Qoralama"
        PUBLISHED = "published", "E'lon qilingan"
        ARCHIVED = "archived", "Arxiv"
    category = models.ForeignKey(FaqCategory, on_delete=models.PROTECT, related_name="items")
    slug = models.SlugField()                                   # bo'lim ichida noyob
    question_uz = models.CharField(max_length=300)
    question_ru = models.CharField(max_length=300, blank=True)
    answer_uz = models.TextField()                              # Markdown
    answer_ru = models.TextField(blank=True)
    audience = models.CharField(max_length=10, default="customer")
    order = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default="draft")
    related = models.ManyToManyField("self", blank=True, symmetrical=False)   # "Shuningdek o'qing"
    is_pinned = models.BooleanField(default=False)              # mashhur savollar (bosh sahifada)
    view_count = models.PositiveIntegerField(default=0)
    helpful_yes = models.PositiveIntegerField(default=0)
    helpful_no = models.PositiveIntegerField(default=0)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        unique_together = ("category", "slug")

class FaqItemRevision(models.Model):                            # versiya tarixi
    item = models.ForeignKey(FaqItem, on_delete=models.CASCADE, related_name="revisions")
    number = models.PositiveIntegerField()
    snapshot = models.JSONField()                               # savol/javob (uz, ru), status, kategoriya
    change_note = models.CharField(max_length=300, blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

class FaqFeedback(models.Model):                                # "Foydali bo'ldimi?"
    item = models.ForeignKey(FaqItem, on_delete=models.CASCADE, related_name="feedback")
    is_helpful = models.BooleanField()
    comment = models.CharField(max_length=500, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

class FaqSearchLog(models.Model):                               # qidiruvlar (natija bo'lmaganlarini ko'rish uchun)
    query = models.CharField(max_length=200)
    results_count = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
```

Tushuntirish: eski xotiradagi hech narsa o'chirilmaydi. Savolni "o'chirish" = arxivga olish. Har
saqlashda yangi FaqItemRevision yoziladi.

# 4. Javob matnidagi o'zgaruvchilar (sozlamalar bilan sinxron)

Javoblarda qattiq raqam yozilmasin. Ularning o'rniga o'zgaruvchi ishlatiladi, ko'rsatishda
sozlamalardan (admin paneldagi "Sozlamalar") olinadi. Ruxsat etilgan ro'yxat (whitelist):

- `{{return_days}}`: qaytarish muddati (10)
- `{{cashback_percent}}`: keshbek foizi
- `{{cashback_hold_days}}`: keshbek kutish muddati
- `{{cashback_expire_months}}`: keshbek amal qilish muddati
- `{{partner_percent}}`: partnyor foizi
- `{{support_telegram}}`, `{{support_phone}}`, `{{support_hours}}`: aloqa ma'lumotlari
- `{{company_name}}`, `{{site_name}}`

Ro'yxatda yo'q o'zgaruvchi chiqsa, ko'rsatishda xato bermasdan bo'sh qoldirilsin va admin panelda
ogohlantirish chiqsin. Raqam o'zgarsa, bitta joydan (sozlamalardan) barcha javoblar yangilanadi.
Tahrirlash oynasida "Qo'shish" ro'yxatidan o'zgaruvchi tanlash tugmasi bo'lsin.

# 5. Mijoz tomoni (ochiq sahifalar)

- /help/ : bosh sahifa: qidiruv, mashhur savollar (is_pinned), barcha bo'limlar kartochkalari.
- /help/<bo'lim>/ : yuqoridagi tuzilish (chapda bo'limlar, o'ngda savol-javoblar).
- /help/search/?q= : qidiruv natijalari. PostgreSQL to'liq matnli qidiruv (SearchVector) +
  trigram (pg_trgm) bilan xatoli yozuvlarga chidamli; lotin/kirill, uz/ru. Natija bo'lmasa
  "Hech narsa topilmadi" va aloqa bloki. Har qidiruv FaqSearchLog ga yozilsin.
- Har javob oxirida "Bu javob foydali bo'ldimi? Ha / Yo'q" (HTMX bilan, sahifa yangilanmasdan).
  "Yo'q" bosilsa ixtiyoriy izoh maydoni va aloqa havolasi ko'rsatilsin. Bitta qurilma/sessiyadan
  bitta savolga takroriy ovoz berishni cheklash.
- Savolga "Shuningdek o'qing" (related) havolalari.
- Til almashtirish (uz / ru). Rus tilidagi matn bo'lmasa o'zbekchasi ko'rsatiladi.
- SEO: har bo'lim sahifasida FAQPage JSON-LD (schema.org), sitemap.xml ga yordam sahifalari, toza
  URL'lar, title/description.
- Markdown'ni xavfsiz renderla (nh3 yoki bleach bilan tozalash, XSS himoyasi). Rasm, ro'yxat,
  qalin matn, havola, jadval qo'llab-quvvatlansin. Tashqi havolalar rel="noopener nofollow".
- Ko'rishlar soni (view_count) bot va takroriy yangilashlarni hisobga olmasdan oshsin
  (sessiya bo'yicha, Redis yoki cache orqali).
- Natijalar keshlansin (cache), savol/bo'lim o'zgarganda kesh tozalansin.
- Saytning boshqa joylaridan havola qilish uchun kichik "Yordam" bloki komponenti: masalan checkoutda
  "Yetkazib berish haqida" savoliga, keshbek sahifasida "Keshbek qanday ishlaydi" ga havola.

# 6. Admin panel: "Yordam markazi" bo'limi (adm.keshbekmarket.uz)

Rollar: Kontent menejer qoralama yaratadi va tahrirlaydi; e'lon qilish va arxivlash
Menejer/Superadmin huquqi bilan (rollar admin paneldan sozlanadi, shu ruxsatni "faq.publish" deb
ajrat). Har o'zgarish audit jurnaliga yozilsin (kim, qachon, nima edi, nima bo'ldi).

Funksiyalar:
1. **Bo'limlar:** yaratish, tahrirlash, tartibini sudrab (drag & drop) o'zgartirish, faol/nofaol,
   auditoriya tanlash. Bo'lim ichida savollar bo'lsa, o'chirish o'rniga nofaol qilish.
2. **Savol-javoblar:** yaratish va tahrirlash formasi: bo'lim, savol (uz/ru), javob (uz/ru),
   slug (savoldan avtomatik, o'zgartirsa bo'ladi), auditoriya, "mashhur" belgisi,
   "shuningdek o'qing" bog'lash, tartib raqami.
3. **Markdown tahrirlagich:** yonida jonli ko'rinish (preview) paneli, asboblar paneli
   (qalin, ro'yxat, havola, rasm, jadval), o'zgaruvchi qo'shish tugmasi. Rasm yuklash (hajm va tur
   cheklovi, nomi tasodifiy, EXIF o'chiriladi, alt matn maydoni).
4. **Holatlar:** qoralama, e'lon qilingan, arxiv. E'lon qilishdan oldin tekshiruv: uz matni
   to'ldirilganmi, ruxsat etilmagan o'zgaruvchi yo'qmi, buzilgan havola yo'qmi.
5. **Versiyalar tarixi:** har saqlashda yangi versiya; ikki versiya farqi (diff) ko'rinishi; eski
   versiyaga qaytarish (rollback, yangi versiya sifatida yoziladi).
6. **Ommaviy amallar:** bir nechta savolni tanlab bo'limga ko'chirish, e'lon qilish, arxivga olish.
7. **Qidiruv va filtr:** matn bo'yicha, bo'lim, holat, auditoriya, "yangilanmagan N oydan beri"
   (eskirgan javoblarni topish uchun).
8. **Statistika:** eng ko'p ko'rilgan savollar; "foydali emas" ulushi yuqori savollar (tuzatish
   kerak); izohlar ro'yxati; natijasiz qidiruvlar ro'yxati (mijoz nimani qidirib topolmayapti,
   shu asosida yangi savol qo'shiladi); haftalik/oylik grafik.
9. **Import/Eksport:** savol-javoblarni JSON yoki CSV ga eksport; JSON dan import (mavjud slug
   bo'lsa yangilash/o'tkazib yuborish tanlovi bilan, xatolar hisoboti).
10. **Sozlamalar:** o'zgaruvchilar qiymatlari (4-bo'lim) va aloqa bloki shu yerda.
11. **Bog'lanishlar:** savol qaysi sahifalardan havola qilinganini ko'rish (3-bo'limdagi "Yordam"
    bloklari), savol o'chirilsa/slug o'zgarsa eski havolaga yo'naltirish (redirect) yozuvi.

# 7. Boshlang'ich ma'lumot (seed)

Shu faylning B qismidagi bo'limlar va savol-javoblarni data migration yoki management command
(`python manage.py seed_faq`) orqali yukla. Hammasi "qoralama" (draft) holatida yuklansin, shunda
admin o'qib chiqib [___] joylarni to'ldirib e'lon qiladi. Komanda takroriy ishga tushirilsa,
mavjud savollarni ustidan yozmasin (slug bo'yicha tekshirsin).

# 8. Xavfsizlik va sifat

- Mijozlar sahifasi faqat e'lon qilingan va faol bo'lim ichidagi savollarni ko'rsatsin.
- Admin formalari CSRF bilan himoyalangan, faqat tegishli ruxsati borlar kiradi.
- Markdown va rasm yuklashda XSS va fayl turi xavfini oldini ol.
- Feedback va qidiruv uchun rate limit.
- Pul va huquqiy mazmunli javoblar (qaytarish, keshbek, partnyor) o'zgartirilsa, audit jurnalida
  alohida belgilansin va "Menejer tasdig'i" talab qilinsin.

# 9. Testlar (pytest)

- Qoralama va arxivdagi savol ochiq sahifada ko'rinmasligi.
- Auditoriya filtri (mijozlar saytida partnyor savoli ko'rinmasligi va aksincha).
- O'zgaruvchilar to'g'ri almashishi; noma'lum o'zgaruvchi xato bermasligi; sozlama o'zgarsa javob
  yangilanishi.
- Har saqlashda versiya yozilishi, rollback ishlashi.
- E'lon qilish ruxsati faqat tegishli rolda.
- Qidiruv: lotin/kirill, xatoli yozuv, natija bo'lmaganda log yozilishi.
- Feedback takroriy ovoz cheklovi.
- Markdown ichidagi <script> tozalanishi.
- Slug o'zgarsa eski havola yo'naltirilishi.
- Seed komanda takroriy ishga tushirilganda ma'lumotni buzmasligi.

# 10. Ish tartibi (bosqichlar)

1. Modellar, migratsiya, o'zgaruvchilar servisi, seed komanda + testlar.
2. Ochiq sahifalar (/help/, bo'lim sahifasi, qidiruv, feedback, SEO, kesh) + testlar.
3. Admin: bo'limlar va savol-javoblar CRUD, Markdown tahrirlagich, holatlar, tartib.
4. Admin: versiya tarixi, diff, rollback, ommaviy amallar, import/eksport.
5. Admin: statistika, natijasiz qidiruvlar, eskirgan javoblar, audit integratsiyasi.
6. Partnyor saytidagi /help/ va saytning boshqa joylariga "Yordam" bloklarini ulash.

Har bosqich oxirida: nima qilding, qaysi testlar o'tdi, nima qoldi, TASKS.md va PROGRESS.md ni
yangila. Keyingi bosqichga "davom et" deyilgandan keyin o't.
````

---

# B QISM: BOSHLANG'ICH SAVOL-JAVOBLAR (seed)

Qoidalar:

- Hammasi **qoralama**. `[___]` va `{{...}}` joylarni admin panelda to'ldirasiz.
- Qaytarilmaydigan tovarlar ro'yxati va qonuniy muddatlar yurist tomonidan tasdiqlangandan keyingina e'lon qiling.
- Matnlar o'zbek tilida, qisqa va aniq. Kerak bo'lsa ruscha tarjima qo'shiladi.

## 1. Ro'yxatdan o'tish (mijoz)

**Ro'yxatdan o'tish uchun nima kerak?**
Telefon raqamingiz kifoya. Saytga kirib «Kirish» tugmasini bosing, raqamingizni kiriting va SMS orqali kelgan kodni yozing. Ro'yxatdan o'tishda Maxfiylik siyosati va Ommaviy ofertaga rozilik belgisini qo'yishingiz kerak bo'ladi.

**SMS kod kelmasa nima qilish kerak?**
Raqamni to'g'ri kiritganingizni tekshiring va bir daqiqa kuting. Kod kelmasa, qayta so'rang. Hali ham kelmasa, `{{support_telegram}}` ga yozing.

**Profil ma'lumotlarini qanday o'zgartiraman?**
Shaxsiy kabinetga kiring va «Sozlamalar» bo'limida ism, manzil va boshqa ma'lumotlarni tahrirlang. Telefon raqamini o'zgartirish uchun qo'llab-quvvatlash xizmatiga murojaat qiling.

**Rozilik tarixim qayerda ko'rinadi?**
Kabinetdagi «Mening rozilik tarixim» bo'limida qaysi hujjatning qaysi versiyasiga qachon rozilik berganingiz ko'rinadi. U yerdan rozilikni qaytarib olish yoki ma'lumotni o'chirishni so'rash mumkin.

## 2. Buyurtma berish

**Qanday buyurtma beraman?**
Tovarni savatga qo'shing, savatga o'ting va «Rasmiylashtirish» tugmasini bosing. Yetkazib berish viloyati, manzil va qabul qiluvchi ma'lumotlarini kiriting, pochta narxini ko'ring va to'lang.

**Mening viloyatimga yetkaziladimi?**
Har bir do'kon yetkazib berish hududini belgilaydi: faqat ayrim viloyatlarga yoki butun O'zbekistonga. Bosh sahifada viloyatingizni tanlang, siz uchun mavjud do'kon va tovarlar ko'rinadi.

**Buyurtmani qanday bekor qilaman?**
«Mening buyurtmalarim» bo'limida buyurtmani tanlab, bekor qilish tugmasini bosing. Buyurtma yuborilgan bo'lsa, bekor qilib bo'lmaydi, lekin tovarni qaytarish qoidalari amal qiladi. To'langan bo'lsa, pul qaytariladi.

**Buyurtmaga tovar qo'shib yoki olib tashlab bo'ladimi?**
To'langan buyurtmani o'zgartirib bo'lmaydi. Qo'shimcha tovar kerak bo'lsa, alohida buyurtma bering.

## 3. To'lov

**Qanday to'lov usullari bor?**
[Click, Payme, Uzum] orqali onlayn to'lov. Boshqa usullar qo'shilsa, shu yerda ko'rsatiladi.

**To'lov o'tdi, lekin buyurtma holati o'zgarmadi. Nima qilaman?**
Holat bir necha daqiqada yangilanadi. Yangilanmasa, to'lov cheki va buyurtma raqami bilan `{{support_telegram}}` ga yozing.

**Kartamdan pul yechildi, buyurtma bekor bo'ldi. Pul qachon qaytadi?**
Pul to'lov qilingan kartaga qaytariladi. Muddat [___ ish kuni], bankka bog'liq. Kechiksa, buyurtma raqami bilan murojaat qiling.

## 4. Yetkazib berish

**Tovar qanday yetkaziladi?**
[BTS Pochta] orqali Sizning manzilingizga yoki topshirish punktiga yuboriladi. Buyurtma yuborilgach, kabinetda treking raqami ko'rinadi.

**Yetkazib berish qancha turadi?**
Pochta haqi tovar narxidan **alohida** hisoblanadi va buyurtma rasmiylashtirishda ko'rsatiladi. U viloyat va tovar og'irligiga bog'liq.

**Yetkazib berish qancha vaqt oladi?**
Odatda [___] kun, viloyatga qarab. Aniq muddat buyurtma rasmiylashtirishda ko'rsatiladi. Muddat pochta xizmatiga bog'liq va kafolatlanmaydi.

**Buyurtmamni qanday kuzataman?**
«Mening buyurtmalarim» bo'limida buyurtma holati va treking raqami ko'rinadi. Treking raqami bilan BTS saytida ham kuzatish mumkin.

**Yetkazib berish manzili yoki telefonini qanday o'zgartiraman?**
Buyurtma yuborilgunga qadar `{{support_telegram}}` ga buyurtma raqami bilan yozing. Yuborilgandan keyin o'zgartirish pochta xizmatiga bog'liq.

## 5. Buyurtmani qabul qilish

**Buyurtmani qanday qabul qilaman?**
Tovarni olishda qadoqni tekshiring. Zarar yoki nomuvofiqlik bo'lsa, topshirish punktida shu zahoti xodimga ayting va ariza yozdiring, keyin bizga murojaat qiling.

**Tovarni olishga ulgurmasam nima bo'ladi?**
Buyurtma punktda [___] kun saqlanadi. Muddatdan keyin tovar qaytarib yuborilishi mumkin. Muddat uzaytirilishi kerak bo'lsa, oldindan `{{support_telegram}}` ga yozing.

## 6. Tovar va pulni qaytarish

**Tovar mos kelmadi. Uni qaytarish mumkinmi?**
Ha. Sifatli tovarni olganingizdan keyin **{{return_days}} kun** ichida qaytarishingiz mumkin. Shart: tovar ishlatilmagan, ko'rinishi, yorliqlari va qadog'i saqlangan, xarid tasdig'i bor. Qaytarish uchun kabinetdagi «Qaytarish» bo'limida ariza qoldiring.

**Tovar nuqsonli chiqdi. Nima qilaman?**
Nuqsonli tovarni qonunda belgilangan muddat ichida qaytarishingiz yoki almashtirishingiz mumkin. Buyurtma raqami va nuqson rasmi bilan murojaat qiling. Nuqsonli tovarda qaytarish xarajatini biz qoplaymiz.

**Qanday tovarlar qaytarilmaydi?**
Qonunda belgilangan ro'yxatga kiruvchi sifatli tovarlar qaytarilmaydi va almashtirilmaydi: [atir-upa va kosmetika va boshqalar; yurist ro'yxatni tasdiqlagandan keyin to'ldiring]. Bunday tovar kartochkasida «sifatli bo'lsa qaytarilmaydi» deb yozilgan bo'ladi. Nuqsonli bo'lsa, qaytarish mumkin.

**Sifat e'tirozi nima?**
Sifat e'tirozi, tovarda boshidan bo'lgan nuqson. Masalan, yangi quloqchin ishlamasa, bu nuqson. Foydalanish davomida tushirib sindirilgan bo'lsa, bu nuqson emas va bunday tovar qaytarilmaydi.

**Qaytarishda pochta haqi kim to'laydi?**
Sifatli tovarni qaytarishda pochta xarajatini xaridor to'laydi. Nuqsonli tovarda xarajatni biz qoplaymiz.

**Tovar qaytarilsa pulim qachon qaytadi?**
Qaytarish tasdiqlangach, pul to'lov qilgan usulingizga qaytariladi, taxminan [___ ish kuni] ichida. Bankka qarab hisobingizga kechroq tushishi mumkin.

**Qaytarsam keshbek nima bo'ladi?**
Tovar qaytarilsa, shu buyurtmadan hisoblangan keshbek va partnyor mukofoti bekor qilinadi. Agar siz shu buyurtmada keshbek ishlatgan bo'lsangiz, ishlatilgan summa balansingizga qaytariladi.

## 7. Keshbek

**Keshbek nima?**
Keshbek, do'stingiz bizdan tovar sotib olsa, balansingizga tushadigan bonus. Bu naqd pul emas, uni faqat saytimizdagi xaridda ishlatasiz.

**Keshbek qanday ishlaydi?**
Referal havolangiz orqali do'stingiz ro'yxatdan o'tib, «keshbek paketi» deb belgilangan tovarni sotib olsa va to'lovni amalga oshirsa, sizga tovar narxining **{{cashback_percent}}%** miqdorida keshbek hisoblanadi. 10 ta do'st shu paketni olsa, paket narxigacha (100% gacha) keshbek yig'ishingiz mumkin.

**Keshbek qaysi tovarlarga beriladi?**
Faqat «keshbek paketi» belgisi bor tovarlarga. Belgi tovar kartochkasida ko'rinadi.

**Keshbek qachon tushadi?**
Do'stingiz to'lovni amalga oshirgandan keyin keshbek «kutilmoqda» holatida ko'rinadi. Qaytarish muddati (**{{cashback_hold_days}} kun**) o'tgach, tovar qaytarilmagan bo'lsa, balansingizda ishlatish mumkin bo'ladi.

**Keshbekni qanday ishlataman?**
Buyurtma rasmiylashtirishda «Keshbek ishlatish» ni tanlang. Keshbek bilan tovar narxining 100% gacha to'lash mumkin (tegishli keshbek paketi narxigacha). Pochta haqi keshbek bilan to'lanmaydi.

**Keshbekni naqd pulga yechib olsam bo'ladimi?**
Yo'q. Keshbek faqat saytdagi xaridda ishlatiladi va boshqa odamga berilmaydi.

**Keshbek qancha vaqt amal qiladi?**
Hisoblangan kundan boshlab **{{cashback_expire_months}} oy**. Muddat o'tgach, ishlatilmagan qism bekor bo'ladi.

**Do'stim qaytarsa, keshbegim nima bo'ladi?**
Do'stingiz tovarni qaytarsa yoki buyurtma bekor bo'lsa, shu buyurtmadan hisoblangan keshbek bekor qilinadi. Agar u allaqachon ishlatilgan bo'lsa, summa keyingi buyurtmalaringizdan ushlab qolinishi mumkin.

**Do'stim buyurtma bergan, keshbek kelmadi. Nega?**
Ehtimol, buyurtma hali to'lanmagan yoki qaytarish muddati o'tmagan, yoki do'stingiz boshqa tovar sotib olgan (keshbek paketi emas). Referal havolangiz orqali ro'yxatdan o'tganini tekshiring. Muammo hal bo'lmasa, `{{support_telegram}}` ga yozing.

**Referal havolamni qayerdan olaman?**
Kabinetdagi «Keshbek» bo'limida shaxsiy havola va kodingiz ko'rinadi.

## 8. Partnyorlik dasturi (mijoz va partnyor sahifalarida)

**Partnyorlik dasturi nima?**
Bu alohida dastur: sizning havolangiz orqali ro'yxatdan o'tgan odam keyinchalik nima sotib olishidan qat'i nazar, sizga uning xaridlaridan **{{partner_percent}}%** to'lanadi. Dasturda ishtirok etish uchun ariza beriladi.

**Partnyor bo'lish uchun nima qilaman?**
`partner.keshbekmarket.uz` saytida ro'yxatdan o'ting va ariza qoldiring. Arizani ko'rib chiqamiz va natijani xabar qilamiz. Tasdiqlansa, shaxsiy havolangiz beriladi.

**Partnyor foizi qaysi summadan hisoblanadi?**
Faqat tovar narxidan. Pochta haqidan foiz hisoblanmaydi.

**Mukofot qachon to'lanadi?**
Ulangan odam to'lovni amalga oshirgach mukofot «kutilmoqda» holatida turadi. Qaytarish muddati o'tgach to'lashga tayyor bo'ladi. To'lov [oyiga bir marta, har oyning ___-sanasigacha] siz ko'rsatgan kartaga amalga oshiriladi.

**Ulangan mijozning ma'lumotlarini ko'raman?**
Yo'q. Maxfiylik uchun mijozning telefoni, manzili va to'liq ismi ko'rsatilmaydi. Siz anonim identifikator, buyurtma sanasi, summa va o'z mukofotingizni ko'rasiz.

**Mijoz qaytarsa, mukofotim bekor bo'ladimi?**
Ha. Tovar qaytarilsa, shu buyurtmadan hisoblangan partnyor mukofoti bekor qilinadi.

## 9. Mahsulotlar

**Tovar haqida qo'shimcha ma'lumotni qayerdan olaman?**
Tovar kartochkasidagi tavsifda xususiyatlari va foydalanish qoidalari yoziladi. Savolingiz qolsa, `{{support_telegram}}` ga yozing.

**Tovar sifatiga kafolat bormi?**
Kafolat muddati tovar kartochkasida ko'rsatilgan. Ko'rsatilmagan bo'lsa, qonunda belgilangan muddatlar amal qiladi.

**Tovar omborda tugab qolsa nima bo'ladi?**
Buyurtma berilganda qoldiq yetishmasa, buyurtma bekor qilinadi va to'langan pul to'liq qaytariladi.

**Xitoydan kelgan tovarlar sifatiga ishonsa bo'ladimi?**
Biz tovarni yuborishdan oldin tekshiramiz. Nuqson aniqlansa, tovarni almashtiramiz yoki pulni qaytaramiz. [Sifat nazorati tartibini bu yerda qisqacha yozing.]

## 10. Sharhlar

**Qanday sharh qoldiraman?**
Kabinetdagi «Mening buyurtmalarim» bo'limida kerakli tovarni tanlab, «Sharh qoldirish» tugmasini bosing, baho bering va matn yozing.

**Nega sharhim ko'rinmayapti?**
Sharhlar avval ko'rib chiqiladi. Haqorat, reklama yoki tovarga aloqasiz matn nashr etilmaydi. Buyurtma bilan bog'liq muammolar uchun `{{support_telegram}}` ga yozing.

## 11. Xavfsizlik va firibgarlar

**Firibgarlardan qanday ehtiyot bo'laman?**
Biz sizdan hech qachon kartaga pul o'tkazishni yoki karta kodini (CVV, SMS kod) so'ramaymiz. To'lov faqat rasmiy saytimiz `keshbekmarket.uz` da amalga oshiriladi. Keshbek yoki partnyorlik evaziga oldindan pul so'rasa, bu firibgarlik.

**Rasmiy sahifalaringiz qaysilar?**
Rasmiy sayt: `keshbekmarket.uz`. Rasmiy Telegram va Instagram: [___]. Boshqa nomdagi sahifalar bizniki emas.

**Aldangan bo'lsam nima qilaman?**
Skrinshot va havolalarni saqlang, kartangiz ma'lumotini kiritgan bo'lsangiz bankka murojaat qilib kartani bloklang, huquqni muhofaza qilish organlariga murojaat qiling va bizga ham xabar bering.

## 12. Aloqa

**Qo'llab-quvvatlash bilan qanday bog'lanaman?**
Telegram: `{{support_telegram}}`. Telefon: `{{support_phone}}`. Ish vaqti: `{{support_hours}}`. Murojaatda buyurtma raqamingizni yozing.

---

## Qo'shimcha eslatmalar

- **Uzum matnlarini nusxa ko'chirmang.** Yuqoridagi javoblar sizning qoidalaringizga mos o'z so'zlarim bilan yozilgan. Namuna sifatida faqat tuzilish (bo'limlar, savollar tartibi) olingan.
- **Raqamlar bir joyda:** qaytarish, keshbek va partnyor raqamlari o'zgarsa, faqat admin paneldagi "Sozlamalar" o'zgartiriladi, FAQ avtomatik yangilanadi. Oferta matnini esa alohida (huquqiy hujjatlar bo'limidan) yangi versiya qilib e'lon qilishni unutmang.
- **Yurist:** qaytarilmaydigan tovarlar ro'yxati, qonuniy muddatlar va firibgarlik haqidagi ogohlantirishlar e'lon qilishdan oldin tekshirilsin.
- **Yangilab turing:** admin panelda "foydali emas" ulushi yuqori va natijasiz qidiruv ro'yxatlariga qarab, har hafta yangi savol qo'shib boring. Bu yordam markazini haqiqiy mijoz savollariga moslaydi.

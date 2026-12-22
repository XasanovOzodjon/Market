from django.http import Http404
from django.shortcuts import render

LANGUAGES = {"uz": "O'zbekcha", "ru": "Русский", "en": "English"}

DEMO_CONTENT = {
    "uz": {
        "title": "Yordam markazi",
        "subtitle": "KeshbekMarket haqida eng ko'p so'raladigan savollarga javoblar.",
        "search": "Savolingizni qidiring...",
        "search_label": "Savollar ichidan qidiring",
        "empty": "Mos savol topilmadi. Boshqa so'z bilan qidirib ko'ring.",
        "contact_title": "Javob topmadingizmi?",
        "contact_text": "Qo'llab-quvvatlash jamoamizga murojaat qiling.",
        "contact_button": "Biz bilan bog'lanish",
        "categories": [
            {
                "slug": "buyurtmalar",
                "title": "Buyurtmalar va yetkazib berish",
                "items": [
                    {
                        "slug": "buyurtma-berish",
                        "question": "Qanday buyurtma beraman?",
                        "answer": "Kerakli tovarni savatga qo'shing, yetkazib berish ma'lumotlarini kiriting va buyurtmani to'lov bilan tasdiqlang. Buyurtma holatini shaxsiy kabinetingizda kuzatishingiz mumkin.",
                    },
                    {
                        "slug": "yetkazish-narxi",
                        "question": "Yetkazib berish qancha turadi?",
                        "answer": "Yetkazib berish narxi viloyat va buyurtma og'irligiga qarab hisoblanadi. Yakuniy narx buyurtmani rasmiylashtirishdan oldin ko'rsatiladi.",
                    },
                    {
                        "slug": "buyurtmani-kuzatish",
                        "question": "Buyurtmamni qanday kuzataman?",
                        "answer": "Buyurtma yuborilgach, treking raqami shaxsiy kabinetingizdagi buyurtma sahifasida chiqadi.",
                    },
                ],
            },
            {
                "slug": "keshbek",
                "title": "Keshbek",
                "items": [
                    {
                        "slug": "keshbek-nima",
                        "question": "Keshbek nima?",
                        "answer": "Keshbek — sayt ichidagi xaridlarda ishlatiladigan bonus. U naqd pul emas va faqat tegishli shartlar asosida beriladi.",
                    },
                    {
                        "slug": "keshbekni-ishlatish",
                        "question": "Keshbekni qanday ishlataman?",
                        "answer": "Buyurtmani rasmiylashtirish paytida keshbek ishlatish imkoniyati mavjud bo'lsa, uni tanlang. Pochta haqi keshbek bilan to'lanmaydi.",
                    },
                ],
            },
            {
                "slug": "hamkorlik",
                "title": "Hamkorlik dasturi",
                "items": [
                    {
                        "slug": "hamkor-bolish",
                        "question": "Hamkor bo'lish uchun nima qilish kerak?",
                        "answer": "Hamkorlar saytida ro'yxatdan o'tib, ariza yuboring. Arizangiz ko'rib chiqilgach, natija va keyingi qadamlar haqida xabar beramiz.",
                    },
                ],
            },
        ],
    },
    "ru": {
        "title": "Центр помощи",
        "subtitle": "Ответы на популярные вопросы о KeshbekMarket.",
        "search": "Найти вопрос...",
        "search_label": "Поиск по вопросам",
        "empty": "Ничего не найдено. Попробуйте другое слово.",
        "contact_title": "Не нашли ответ?",
        "contact_text": "Напишите нашей службе поддержки.",
        "contact_button": "Связаться с нами",
        "categories": [
            {
                "slug": "buyurtmalar",
                "title": "Заказы и доставка",
                "items": [
                    {"slug": "buyurtma-berish", "question": "Как оформить заказ?", "answer": "Добавьте товар в корзину, укажите данные доставки и подтвердите заказ оплатой. Статус заказа можно проверить в личном кабинете."},
                    {"slug": "yetkazish-narxi", "question": "Сколько стоит доставка?", "answer": "Стоимость зависит от региона и веса заказа. Итоговая сумма будет показана до оформления заказа."},
                    {"slug": "buyurtmani-kuzatish", "question": "Как отследить заказ?", "answer": "После отправки номер отслеживания появится на странице заказа в личном кабинете."},
                ],
            },
            {
                "slug": "keshbek",
                "title": "Кешбэк",
                "items": [
                    {"slug": "keshbek-nima", "question": "Что такое кешбэк?", "answer": "Кешбэк — бонус для покупок на сайте. Это не наличные деньги; он начисляется на установленных условиях."},
                    {"slug": "keshbekni-ishlatish", "question": "Как использовать кешбэк?", "answer": "Выберите использование кешбэка при оформлении заказа, если эта возможность доступна. Доставка кешбэком не оплачивается."},
                ],
            },
            {
                "slug": "hamkorlik",
                "title": "Партнёрская программа",
                "items": [
                    {"slug": "hamkor-bolish", "question": "Как стать партнёром?", "answer": "Зарегистрируйтесь на сайте для партнёров и отправьте заявку. Мы рассмотрим её и сообщим результат."},
                ],
            },
        ],
    },
    "en": {
        "title": "Help center",
        "subtitle": "Answers to common questions about KeshbekMarket.",
        "search": "Search questions...",
        "search_label": "Search questions",
        "empty": "No matching questions. Try another search term.",
        "contact_title": "Still need help?",
        "contact_text": "Get in touch with our support team.",
        "contact_button": "Contact us",
        "categories": [
            {
                "slug": "buyurtmalar",
                "title": "Orders and delivery",
                "items": [
                    {"slug": "buyurtma-berish", "question": "How do I place an order?", "answer": "Add an item to your cart, enter delivery details, and confirm the order with payment. You can check its status in your account."},
                    {"slug": "yetkazish-narxi", "question": "How much is delivery?", "answer": "Delivery cost depends on your region and the order weight. The final amount is shown before you place the order."},
                    {"slug": "buyurtmani-kuzatish", "question": "How can I track my order?", "answer": "After dispatch, the tracking number will appear on the order page in your account."},
                ],
            },
            {
                "slug": "keshbek",
                "title": "Cashback",
                "items": [
                    {"slug": "keshbek-nima", "question": "What is cashback?", "answer": "Cashback is a bonus for purchases on the site. It is not cash and is awarded under the applicable terms."},
                    {"slug": "keshbekni-ishlatish", "question": "How do I use cashback?", "answer": "Choose to use cashback at checkout when the option is available. Delivery charges cannot be paid with cashback."},
                ],
            },
            {
                "slug": "hamkorlik",
                "title": "Partner program",
                "items": [
                    {"slug": "hamkor-bolish", "question": "How do I become a partner?", "answer": "Register on the partner site and submit an application. We will review it and let you know the result."},
                ],
            },
        ],
    },
}


def faq_demo(request, language):
    if language not in DEMO_CONTENT:
        raise Http404
    return render(
        request,
        "faq/demo.html",
        {"language": language, "languages": LANGUAGES, **DEMO_CONTENT[language]},
    )

"""3 tilli (uz / ru / en) lokalizatsiya tizimi uchun avtomatik testlar."""

from __future__ import annotations

import gettext
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command
from django.test import Client
from django.utils import translation

from apps.accounts.models import User
from apps.backoffice.models import Role, StaffProfile
from apps.backoffice.services import ensure_default_roles
from apps.catalog.models import Category, Product
from apps.faq.models import Audience, FaqCategory, FaqItem
from apps.shops.models import Region, Shop

PUBLIC_HOST = "keshbekmarket.local"
ADMIN_HOST = "adm.keshbekmarket.local"
PARTNER_HOST = "partner.keshbekmarket.local"

pytestmark = pytest.mark.django_db


@pytest.fixture
def i18n_data(db):
    """Test uchun hudud, do'kon, tovar, FAQ va foydalanuvchilar yaratadi."""
    ensure_default_roles()
    region = Region.objects.create(name="Toshkent shahri", code="toshkent-shahri")
    shop = Shop.objects.create(name="Markaz Market", slug="markaz-market", is_active=True)
    shop.regions.add(region)
    category = Category.objects.create(name="Elektronika", slug="elektronika")
    product = Product.objects.create(
        shop=shop,
        category=category,
        name="Smartfon Test",
        slug="smartfon-test",
        cost_price=1_000_000,
        shipping_cost=50_000,
        stock=10,
        is_cashback_package=True,
        is_active=True,
    )
    customer = User.objects.create_user(
        phone="+998901112233",
        first_name="Ali",
        last_name="Valiyev",
        region=region,
    )
    staff = User.objects.create_user(
        phone="+998901112244",
        password="StrongPassword123!",
        is_staff=True,
    )
    StaffProfile.objects.create(user=staff, role=Role.objects.get(code="operator"))
    faq_cat = FaqCategory.objects.create(
        slug="yetkazish",
        title_uz="Yetkazib berish",
        title_ru="Доставка",
        title_en="Delivery",
    )
    faq_item = FaqItem.objects.create(
        category=faq_cat,
        slug="yetkazish-muddati",
        question_uz="Buyurtma necha kunda yetadi?",
        question_ru="За сколько дней доставят заказ?",
        question_en="How many days does delivery take?",
        answer_uz="Odatda 1–5 kun ichida.",
        answer_ru="Обычно за 1–5 дней.",
        answer_en="Usually within 1–5 days.",
        audience=Audience.CUSTOMER,
        status=FaqItem.Status.PUBLISHED,
    )
    return {
        "region": region,
        "shop": shop,
        "product": product,
        "customer": customer,
        "staff": staff,
        "faq_cat": faq_cat,
        "faq_item": faq_item,
    }


def test_default_language_is_uz_ignoring_accept_language(i18n_data):
    """Brauzer Accept-Language ru/en yuborsa ham birinchi tashrifda til uz bo'lishi shart."""
    client = Client(HTTP_HOST=PUBLIC_HOST)
    resp = client.get("/", HTTP_ACCEPT_LANGUAGE="ru-RU,ru;q=0.9,en-US;q=0.8")
    assert resp.status_code == 200
    assert resp.headers.get("Content-Language") == "uz"
    body = resp.content.decode("utf-8")
    assert '<html lang="uz">' in body
    assert "Barcha tovarlar" in body


@pytest.mark.parametrize(
    ("host", "login_url", "expected"),
    [
        (PUBLIC_HOST, "/accounts/login/", {"uz": "SMS kod olish", "ru": "Получить SMS-код", "en": "Get SMS code"}),
        (ADMIN_HOST, "/login/", {"uz": "Xodimlar paneli", "ru": "Панель сотрудников", "en": "Staff panel"}),
        (PARTNER_HOST, "/login/", {"uz": "SMS kod olish", "ru": "Получить SMS-код", "en": "Get SMS code"}),
    ],
)
def test_set_language_switches_cookie_on_all_domains(i18n_data, host, login_url, expected):
    """3 ta domenda ham POST /i18n/setlang/ host-only cookie bilan tilni almashtiradi."""
    assert settings.LANGUAGE_COOKIE_DOMAIN is None
    client = Client(HTTP_HOST=host)
    for lang in ("ru", "en", "uz"):
        post_resp = client.post("/i18n/setlang/", {"language": lang, "next": login_url})
        assert post_resp.status_code == 302
        cookie = post_resp.cookies[settings.LANGUAGE_COOKIE_NAME]
        assert cookie.value == lang
        assert cookie["domain"] == ""

        page = client.get(login_url)
        assert page.status_code == 200
        assert page.headers.get("Content-Language") == lang
        body = page.content.decode("utf-8")
        assert f'<html lang="{lang}">' in body
        assert expected[lang] in body


def test_public_pages_render_translated_without_forbidden_words(i18n_data):
    """Public sahifalar 3 tilda ishlaydi va taqiqlangan so'zlarni ko'rsatmaydi."""
    client = Client(HTTP_HOST=PUBLIC_HOST)
    client.force_login(i18n_data["customer"])
    # Savatga tovar qo'shib checkout shablonini ham tekshiramiz
    client.post(f"/cart/add/{i18n_data['product'].id}/", {"qty": 1})

    expected_home = {
        "uz": "Barcha tovarlar",
        "ru": "Все товары",
        "en": "All products",
    }
    forbidden_public = {
        "uz": ["xitoy", "partnyor", "hamkorlik"],
        "ru": ["китай", "партнёр", "партнер"],
        "en": ["china", "chinese", "partner"],
    }
    urls = ["/", "/catalog/", "/favorites/", "/cabinet/", "/cabinet/cashback/", "/orders/", "/cart/", "/checkout/", "/faq/"]

    for lang in ("uz", "ru", "en"):
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
        for url in urls:
            resp = client.get(url)
            assert resp.status_code == 200, f"{lang} {url} -> {resp.status_code}"
            body = resp.content.decode("utf-8")
            assert f'<html lang="{lang}">' in body
            if url == "/":
                assert expected_home[lang] in body
            if url in ("/", "/favorites/", "/cabinet/", "/cabinet/cashback/", "/faq/"):
                low = body.lower()
                for bad in forbidden_public[lang]:
                    assert bad not in low, f"Taqiqlangan so'z '{bad}' topildi: {lang} {url}"


def test_checkout_blocktrans_asvar_renders_placeholder(i18n_data):
    """checkout.html dagi {% blocktrans ... asvar %} placeholder ichida to'g'ri chiqadi."""
    from apps.cashback.models import CashbackTransaction
    from apps.orders.models import Order

    order = Order.objects.create(
        user=i18n_data["customer"],
        shop=i18n_data["shop"],
        region=i18n_data["region"],
        items_total=100_000,
        delivery_cost=0,
        total=100_000,
        full_name="Ali Valiyev",
        phone=i18n_data["customer"].phone,
        address="Toshkent",
    )
    CashbackTransaction.objects.create(
        user=i18n_data["customer"],
        order=order,
        amount=50_000,
        kind=CashbackTransaction.Kind.EARN,
        status=CashbackTransaction.Status.AVAILABLE,
    )
    client = Client(HTTP_HOST=PUBLIC_HOST)
    client.force_login(i18n_data["customer"])
    client.post(f"/cart/add/{i18n_data['product'].id}/", {"qty": 1})
    client.cookies[settings.LANGUAGE_COOKIE_NAME] = "ru"

    resp = client.get("/checkout/")
    assert resp.status_code == 200
    body = resp.content.decode("utf-8")
    assert 'placeholder="Если оставить пустым, спишется максимум' in body


def test_faq_three_languages_and_prefixed_switch_redirect(i18n_data):
    """FAQ ma'lumotlari uz/ru/en da ko'rinadi va /ru/faq dan til almashtirish /faq/ ga yo'naltiradi."""
    client = Client(HTTP_HOST=PUBLIC_HOST)

    for path, expected_q, expected_cat in (
        ("/uz/faq", "Buyurtma necha kunda yetadi?", "Yetkazib berish"),
        ("/ru/faq", "За сколько дней доставят заказ?", "Доставка"),
        ("/en/faq", "How many days does delivery take?", "Delivery"),
    ):
        resp = client.get(path)
        assert resp.status_code == 200
        body = resp.content.decode("utf-8")
        assert expected_q in body
        assert expected_cat in body

    # /ru/faq sahifasida forma next qiymati /faq/ bo'lishi kerak
    ru_page = client.get("/ru/faq")
    assert 'name="next" value="/faq/"' in ru_page.content.decode("utf-8")

    # Cookie orqali /faq/ ni inglizcha ko'rish
    switch_resp = client.post("/i18n/setlang/", {"language": "en", "next": "/faq/"})
    assert switch_resp.status_code == 302
    assert switch_resp.headers["Location"].endswith("/faq/")
    en_faq = client.get("/faq/")
    assert en_faq.status_code == 200
    assert "How many days does delivery take?" in en_faq.content.decode("utf-8")


def test_compiled_mo_catalogs_and_compile_check():
    """Barcha .mo fayllar rasmiy GNUTranslations orqali ochiladi va compile_i18n --check o'tadi."""
    base_dir = Path(settings.BASE_DIR)
    for lang, expected in (
        ("uz", "Barcha tovarlar"),
        ("ru", "Все товары"),
        ("en", "All products"),
    ):
        mo_path = base_dir / "locale" / lang / "LC_MESSAGES" / "django.mo"
        assert mo_path.exists()
        with mo_path.open("rb") as fh:
            catalog = gettext.GNUTranslations(fh)
        assert catalog.gettext("Barcha tovarlar") == expected
        with translation.override(lang):
            assert translation.gettext("Barcha tovarlar") == expected

    call_command("compile_i18n", "--check")

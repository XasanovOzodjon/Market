"""Uzum uslubidagi mahsulot sahifasi (product_detail) va sharhlar uchun testlar."""

from __future__ import annotations

from decimal import Decimal
import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Category, Product, ProductReview
from apps.core.models import SiteSettings
from apps.delivery.models import DeliveryRate
from apps.orders.models import Order, OrderItem
from apps.shops.models import Region, Shop

PUBLIC_HOST = "keshbekmarket.local"
pytestmark = pytest.mark.django_db


@pytest.fixture
def pd_data(db):
    region = Region.objects.create(name="Toshkent shahri", code="toshkent-shahri")
    other_region = Region.objects.create(name="Xorazm viloyati", code="xorazm")
    DeliveryRate.objects.create(
        region=region,
        base_price=Decimal("15000"),
        per_kg_price=Decimal("5000"),
        days_min=1,
        days_max=3,
    )
    shop = Shop.objects.create(name="Melano Test", slug="melano-test", is_active=True)
    shop.regions.add(region)
    parent_cat = Category.objects.create(name="Kiyim", slug="kiyim")
    cat = Category.objects.create(name="Kurtkalar", slug="kurtkalar", parent=parent_cat)

    main_product = Product.objects.create(
        shop=shop,
        category=cat,
        name="Puxovik qishki oversize",
        slug="puxovik-pudra",
        description="Issiq va yengil qishki kurtka.",
        cost_price=Decimal("100000"),
        shipping_cost=Decimal("20000"),
        stock=12,
        weight_grams=900,
        old_price=Decimal("350000"),
        warranty_months=6,
        color_name="Pudra rang",
        color_group="puxovik-2026",
        sizes_info="M/L: 46/48\nXL/2XL: 50/52",
        characteristics="Mato: Suv o'tkazmaydigan\nMavsum: Qish",
        is_cashback_package=True,
        is_active=True,
    )
    sibling = Product.objects.create(
        shop=shop,
        category=cat,
        name="Puxovik qishki oversize qora",
        slug="puxovik-qora",
        cost_price=Decimal("100000"),
        shipping_cost=Decimal("20000"),
        stock=5,
        weight_grams=900,
        color_name="Qora",
        color_group="puxovik-2026",
        is_active=True,
    )
    customer = User.objects.create_user(
        phone="+998901234567",
        first_name="Ali",
        last_name="Valiyev",
        region=region,
    )
    return {
        "region": region,
        "other_region": other_region,
        "shop": shop,
        "parent_cat": parent_cat,
        "cat": cat,
        "product": main_product,
        "sibling": sibling,
        "customer": customer,
    }


def test_product_detail_renders_uzum_sections_and_real_stats(pd_data):
    """Breadcrumbs, chegirma, kafolat, rang variantlari, SKU va real buyurtma soni ko'rinadi."""
    site = SiteSettings.get_solo()
    site.faq_return_days = "10"
    site.save()

    p = pd_data["product"]
    # To'langan buyurtma hisoblanadi, yangi/to'lanmagan esa hisoblanmaydi
    paid_order = Order.objects.create(
        user=pd_data["customer"],
        shop=pd_data["shop"],
        region=pd_data["region"],
        status=Order.Status.PAID,
        items_total=p.sale_price * 2,
        delivery_cost=15000,
        total=p.sale_price * 2 + 15000,
        full_name="Ali Valiyev",
        phone=pd_data["customer"].phone,
        address="Toshkent",
    )
    OrderItem.objects.create(
        order=paid_order,
        product=p,
        qty=2,
        price=p.sale_price,
        cost=p.cost_price + p.shipping_cost,
        is_cashback_package=True,
        cashback_percent=p.cashback_percent,
        partner_percent=p.partner_percent,
    )
    unpaid_order = Order.objects.create(
        user=pd_data["customer"],
        shop=pd_data["shop"],
        region=pd_data["region"],
        status=Order.Status.NEW,
        items_total=p.sale_price,
        delivery_cost=15000,
        total=p.sale_price + 15000,
        full_name="Ali Valiyev",
        phone=pd_data["customer"].phone,
        address="Toshkent",
    )
    OrderItem.objects.create(
        order=unpaid_order,
        product=p,
        qty=5,
        price=p.sale_price,
        cost=p.cost_price + p.shipping_cost,
        is_cashback_package=True,
        cashback_percent=p.cashback_percent,
        partner_percent=p.partner_percent,
    )

    client = Client(HTTP_HOST=PUBLIC_HOST)
    session = client.session
    session["region_id"] = pd_data["region"].id
    session.save()

    resp = client.get(reverse("catalog:product_detail", args=[p.slug]))
    assert resp.status_code == 200
    body = resp.content.decode("utf-8")

    # Breadcrumbs (ota kategoriya bilan)
    assert "Kiyim" in body
    assert "Kurtkalar" in body
    # Kafolat, rang variantlari, chegirma, Artikul, return_days, buyurtma soni (2, emas 7!)
    assert "Kafolat 6 oy" in body
    assert "Pudra rang" in body
    assert f"/product/{pd_data['sibling'].slug}/" in body
    assert f"&darr;{p.discount_percent}%" in body
    assert p.display_sku in body
    assert "Qaytarish uchun 10 kun bor" in body
    assert "2+ buyurtma" in body
    assert "7+ buyurtma" not in body
    assert "1 klikda xarid qilish" in body
    assert "Savatga qo'shish" in body
    assert "Suv o&#x27;tkazmaydigan" in body or "Suv o'tkazmaydigan" in body


def test_one_click_buy_redirects_to_checkout(pd_data):
    """'1 klikda xarid qilish' tovarni savatga qo'shib to'g'ri checkout sahifasiga o'tkazadi."""
    client = Client(HTTP_HOST=PUBLIC_HOST)
    client.force_login(pd_data["customer"])
    p = pd_data["product"]

    resp = client.post(
        reverse("orders:cart_add", args=[p.id]),
        {"qty": "2", "next": reverse("orders:checkout")},
    )
    assert resp.status_code == 302
    assert resp.headers["Location"].endswith(reverse("orders:checkout"))


def test_product_review_submit_update_and_privacy(pd_data):
    """Sharh yaratish/yangilash, rasm validation va ism maxfiyligi (A***)."""
    client = Client(HTTP_HOST=PUBLIC_HOST)
    client.force_login(pd_data["customer"])
    p = pd_data["product"]
    submit_url = reverse("catalog:product_review_submit", args=[p.slug])

    # Noto'g'ri baho rad etiladi
    bad_rating = client.post(submit_url, {"rating": "9"})
    assert bad_rating.status_code == 302
    assert not ProductReview.objects.filter(product=p).exists()

    # Rasm bo'lmagan fayl rad etiladi
    bad_file = SimpleUploadedFile("bad.txt", b"hello", content_type="text/plain")
    bad_upload = client.post(submit_url, {"rating": "5", "photos": bad_file})
    assert bad_upload.status_code == 302
    assert not ProductReview.objects.filter(product=p).exists()

    # To'g'ri sharh qo'shish
    ok = client.post(
        submit_url,
        {"rating": "4", "pros": "Juda issiq", "cons": "Yo'q", "comment": "Tavsiya qilaman"},
    )
    assert ok.status_code == 302
    rev = ProductReview.objects.get(product=p, user=pd_data["customer"])
    assert rev.rating == 4
    assert rev.masked_author == "A***"

    # Qayta yuborish yangilaydi (dublikat yaratmaydi)
    client.post(submit_url, {"rating": "5", "pros": "Zo'r", "cons": "", "comment": "A'lo"})
    assert ProductReview.objects.filter(product=p).count() == 1
    rev.refresh_from_db()
    assert rev.rating == 5

    # Sahifada to'liq ism/telefon chiqmaydi, faqat A*** ko'rinadi
    page = client.get(reverse("catalog:product_detail", args=[p.slug]))
    assert page.status_code == 200
    body = page.content.decode("utf-8")
    assert "A***" in body
    assert "Zo&#x27;r" in body or "Zo'r" in body
    assert "Valiyev" not in body


def test_product_detail_renders_in_all_3_languages_cleanly(pd_data):
    """Mahsulot sahifasi uz/ru/en tillarida xatosiz va taqiqlangan so'zlarsiz ishlaydi."""
    client = Client(HTTP_HOST=PUBLIC_HOST)
    p = pd_data["product"]
    forbidden = {
        "uz": ["xitoy", "partnyor", "hamkorlik"],
        "ru": ["китай", "партнёр", "партнер"],
        "en": ["china", "chinese", "partner"],
    }
    expected = {
        "uz": "Savatga qo'shish",
        "ru": "Добавить в корзину",
        "en": "Add to cart",
    }
    for lang in ("uz", "ru", "en"):
        client.cookies[settings.LANGUAGE_COOKIE_NAME] = lang
        resp = client.get(reverse("catalog:product_detail", args=[p.slug]))
        assert resp.status_code == 200, f"{lang} failed"
        body = resp.content.decode("utf-8")
        assert f'<html lang="{lang}">' in body
        assert expected[lang] in body
        low = body.lower()
        for bad in forbidden[lang]:
            assert bad not in low, f"Forbidden '{bad}' in {lang}"

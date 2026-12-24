from datetime import timedelta
from decimal import Decimal
import base64
import json
import pytest
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import send_otp, verify_otp_and_login
from apps.cashback.models import CashbackTransaction
from apps.cashback.services import (
    get_balance,
    max_cashback_for_cart,
    release_pending,
)
from apps.catalog.models import Category, Product
from apps.catalog.pricing import calc_prices, round_up_to
from apps.dashboard.stats import sales_stats
from apps.delivery.models import DeliveryRate
from apps.orders.cart import Cart
from apps.orders.models import Order, OrderItem
from apps.orders.services import (
    create_order_from_cart,
    mark_delivered,
    mark_paid,
    mark_returned,
)
from apps.partners.models import Partner, PartnerEarning
from apps.partners.services import release_partner_earnings
from apps.payments.models import Payment
from apps.payments.services import sign_click, sign_uzum
from apps.shops.models import Region, Shop


@pytest.fixture
def setup_data(db):
    toshkent = Region.objects.create(name="Toshkent shahri", code="toshkent")
    samarqand = Region.objects.create(name="Samarqand viloyati", code="samarqand")
    buxoro = Region.objects.create(name="Buxoro viloyati", code="buxoro")

    DeliveryRate.objects.create(
        region=toshkent, base_price=Decimal("20000"), per_kg_price=Decimal("5000")
    )
    DeliveryRate.objects.create(
        region=samarqand, base_price=Decimal("30000"), per_kg_price=Decimal("7000")
    )

    shop_all = Shop.objects.create(
        name="Xitoy Savdo", slug="xitoy-savdo", delivers_everywhere=True
    )
    shop_toshkent = Shop.objects.create(
        name="Toshkent Do'kon", slug="toshkent-dokon", delivers_everywhere=False
    )
    shop_toshkent.regions.add(toshkent)

    cat = Category.objects.create(name="Elektronika", slug="elektronika")

    pkg_product = Product.objects.create(
        shop=shop_all,
        category=cat,
        name="Smart Soat Paketi",
        slug="smart-soat-paketi",
        cost_price=Decimal("80000"),
        shipping_cost=Decimal("20000"),
        markup=Decimal("1.80"),
        is_cashback_package=True,
        cashback_percent=Decimal("10"),
        partner_percent=Decimal("7"),
        stock=10,
        weight_grams=500,
    )
    regular_product = Product.objects.create(
        shop=shop_all,
        category=cat,
        name="Oddiy Quloqchin",
        slug="oddiy-quloqchin",
        cost_price=Decimal("40000"),
        shipping_cost=Decimal("10000"),
        markup=Decimal("2.00"),
        is_cashback_package=False,
        cashback_percent=Decimal("10"),
        partner_percent=Decimal("7"),
        stock=10,
        weight_grams=500,
    )
    local_product = Product.objects.create(
        shop=shop_toshkent,
        category=cat,
        name="Faqat Toshkent Tovari",
        slug="faqat-toshkent",
        cost_price=Decimal("50000"),
        shipping_cost=Decimal("10000"),
        markup=Decimal("1.50"),
        stock=5,
    )

    referrer = User.objects.create_user(phone="+998901111111", first_name="Ali")
    partner_user = User.objects.create_user(phone="+998902222222", first_name="Vali")
    approved_partner = Partner.objects.create(
        user=partner_user,
        status=Partner.Status.APPROVED,
        about="Telegram kanal",
    )
    buyer = User.objects.create_user(
        phone="+998903333333",
        first_name="Sardor",
        referred_by=referrer,
        partner=approved_partner,
        region=samarqand,
    )

    return {
        "toshkent": toshkent,
        "samarqand": samarqand,
        "buxoro": buxoro,
        "shop_all": shop_all,
        "shop_toshkent": shop_toshkent,
        "cat": cat,
        "pkg_product": pkg_product,
        "regular_product": regular_product,
        "local_product": local_product,
        "referrer": referrer,
        "partner_user": partner_user,
        "approved_partner": approved_partner,
        "buyer": buyer,
    }


def _make_order(user, product, region, qty=1, cashback_used=Decimal("0")):
    items_total = product.sale_price * qty
    rate = DeliveryRate.objects.filter(region=region).first()
    delivery_cost = rate.cost_for(product.weight_grams * qty) if rate else Decimal("0")
    order = Order.objects.create(
        user=user,
        shop=product.shop,
        region=region,
        items_total=items_total,
        cashback_used=cashback_used,
        delivery_cost=delivery_cost,
        total=items_total - cashback_used + delivery_cost,
        full_name="Test Buyer",
        phone=user.phone,
        address="Test manzil 1",
    )
    OrderItem.objects.create(
        order=order,
        product=product,
        qty=qty,
        price=product.sale_price,
        cost=product.cost_price + product.shipping_cost,
        cashback_percent=product.cashback_percent if product.is_cashback_package else Decimal("0"),
        partner_percent=product.partner_percent,
        is_cashback_package=product.is_cashback_package,
    )
    return order


# 1. calc_prices hisob-kitob testi
def test_calc_prices_exact_example():
    res = calc_prices(80000, 20000, "1.80", 10, 7)
    assert res["total_cost"] == Decimal("100000")
    assert res["sale_price"] == Decimal("180000")
    assert res["cashback"] == Decimal("18000")
    assert res["partner"] == Decimal("12600")
    assert res["profit"] == Decimal("49400")
    assert res["profit_percent"] == Decimal("27.4")
    assert round_up_to(180400, 1000) == Decimal("181000")


# 2 & 3. To'lamaguncha keshbek yozilmaydi; to'langach pending bo'ladi, balansda ko'rinmaydi
def test_cashback_not_earned_before_payment_and_pending_after_paid(setup_data):
    d = setup_data
    order = _make_order(d["buyer"], d["pkg_product"], d["samarqand"])
    assert CashbackTransaction.objects.filter(order=order).count() == 0
    assert get_balance(d["referrer"]) == Decimal("0")

    mark_paid(order)
    tx = CashbackTransaction.objects.get(
        user=d["referrer"], order=order, kind=CashbackTransaction.Kind.EARN
    )
    assert tx.status == CashbackTransaction.Status.PENDING
    assert tx.amount == Decimal("18000")
    assert get_balance(d["referrer"]) == Decimal("0")


# 4. Qaytarish muddati o'tgach available bo'ladi va balansga qo'shiladi
def test_cashback_and_partner_released_after_hold_period(setup_data):
    d = setup_data
    order = _make_order(d["buyer"], d["pkg_product"], d["samarqand"])
    mark_paid(order)
    mark_delivered(order)

    # Muddat hali kelmagan
    release_pending()
    release_partner_earnings()
    assert get_balance(d["referrer"]) == Decimal("0")

    # Muddatni o'tkazamiz
    past = timezone.now() - timedelta(days=1)
    CashbackTransaction.objects.filter(order=order).update(available_at=past)
    PartnerEarning.objects.filter(order=order).update(available_at=past)

    release_pending()
    release_partner_earnings()

    assert get_balance(d["referrer"]) == Decimal("18000")
    earning = PartnerEarning.objects.get(order=order)
    assert earning.status == PartnerEarning.Status.AVAILABLE
    assert earning.amount == Decimal("12600")


# 5. Tovar qaytarilsa keshbek va partnyor daromadi cancelled bo'ladi, qoldiq tiklanadi
def test_return_cancels_cashback_and_partner_earning_and_restores_stock(setup_data):
    d = setup_data
    order = _make_order(d["buyer"], d["pkg_product"], d["samarqand"], qty=2)
    mark_paid(order)
    d["pkg_product"].refresh_from_db()
    assert d["pkg_product"].stock == 8

    mark_returned(order)
    d["pkg_product"].refresh_from_db()
    assert d["pkg_product"].stock == 10

    tx = CashbackTransaction.objects.get(order=order, kind=CashbackTransaction.Kind.EARN)
    earning = PartnerEarning.objects.get(order=order)
    assert tx.status == CashbackTransaction.Status.CANCELLED
    assert earning.status == PartnerEarning.Status.CANCELLED


# 6. Keshbek paket narxidan oshib ishlatilmaydi va pochta puliga ishlatilmaydi
def test_cashback_capped_at_package_total_not_delivery(setup_data):
    d = setup_data
    # Referrer balansiga 500 000 keshbek beramiz
    seed_order = _make_order(d["buyer"], d["pkg_product"], d["samarqand"])
    CashbackTransaction.objects.create(
        user=d["buyer"],
        order=seed_order,
        kind=CashbackTransaction.Kind.EARN,
        status=CashbackTransaction.Status.AVAILABLE,
        amount=Decimal("500000"),
        available_at=timezone.now() - timedelta(days=1),
        expires_at=timezone.now() + timedelta(days=100),
    )

    # Cartda: 1 ta oddiy tovar (100 000) + 1 ta keshbek paketi (180 000), BTS pochta 30 000
    items = [
        {"is_cashback_package": False, "line_total": Decimal("100000")},
        {"is_cashback_package": True, "line_total": Decimal("180000")},
    ]
    assert max_cashback_for_cart(d["buyer"], items) == Decimal("180000")

    # Faqat oddiy tovar bo'lsa, 0 so'm ishlatiladi (pochta puliga ham ishlatilmaydi)
    non_pkg_items = [{"is_cashback_package": False, "line_total": Decimal("100000")}]
    assert max_cashback_for_cart(d["buyer"], non_pkg_items) == Decimal("0")


# 7. Keshbek paket bo'lmagan tovarga keshbek yozilmaydi, partnyor foizi hamma tovarga yoziladi
def test_regular_product_earns_partner_only_no_cashback_excluding_delivery(setup_data):
    d = setup_data
    order = _make_order(d["buyer"], d["regular_product"], d["samarqand"])
    # regular_product sale_price = (40000 + 10000) * 2 = 100 000; delivery = 30 000
    assert order.items_total == Decimal("100000")
    assert order.delivery_cost == Decimal("30000")

    mark_paid(order)
    assert CashbackTransaction.objects.filter(order=order, kind=CashbackTransaction.Kind.EARN).count() == 0
    earning = PartnerEarning.objects.get(order=order)
    # 7% of 100 000 = 7 000 (30 000 pochta puli hisobga kirmaydi)
    assert earning.amount == Decimal("7000")


# 8. Partnyor tasdiqlanmagan bo'lsa (pending/rejected) daromad yozilmaydi
def test_unapproved_partner_earns_nothing(setup_data):
    d = setup_data
    pending_p_user = User.objects.create_user(phone="+998904444444")
    pending_partner = Partner.objects.create(
        user=pending_p_user, status=Partner.Status.PENDING, about="Test"
    )
    customer = User.objects.create_user(phone="+998905555555", partner=pending_partner)
    order = _make_order(customer, d["pkg_product"], d["samarqand"])
    mark_paid(order)
    assert PartnerEarning.objects.filter(order=order).count() == 0

    pending_partner.status = Partner.Status.REJECTED
    pending_partner.save()
    order2 = _make_order(customer, d["pkg_product"], d["samarqand"])
    mark_paid(order2)
    assert PartnerEarning.objects.filter(order=order2).count() == 0


# 9. To'lov webhooki ikki marta kelsa buyurtma ikki marta to'langan bo'lmaydi
def test_payment_webhook_idempotency_and_signature(client, setup_data):
    d = setup_data
    order = _make_order(d["buyer"], d["pkg_product"], d["samarqand"])
    tx_id = "UZUM-TX-999"
    sig = sign_uzum(str(order.pk), str(order.total), tx_id)

    # Noto'g'ri imzo -> 403
    bad_resp = client.post(
        reverse("payments:webhook", args=["uzum"]),
        data=json.dumps({
            "order_id": order.pk,
            "amount": str(order.total),
            "transaction_id": tx_id,
            "signature": "wrong",
        }),
        content_type="application/json",
    )
    assert bad_resp.status_code == 403

    # To'g'ri webhook 1-marta
    payload = {
        "order_id": order.pk,
        "amount": str(order.total),
        "transaction_id": tx_id,
        "signature": sig,
    }
    resp1 = client.post(
        reverse("payments:webhook", args=["uzum"]),
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert resp1.status_code == 200
    assert resp1.json()["order_status"] == Order.Status.PAID

    # To'g'ri webhook 2-marta (takroriy chaqiruv)
    resp2 = client.post(
        reverse("payments:webhook", args=["uzum"]),
        data=json.dumps(payload),
        content_type="application/json",
    )
    assert resp2.status_code == 200

    d["pkg_product"].refresh_from_db()
    assert d["pkg_product"].stock == 9  # faqat 1 marta kamaygan
    assert CashbackTransaction.objects.filter(order=order, kind="earn").count() == 1
    assert PartnerEarning.objects.filter(order=order).count() == 1
    assert Payment.objects.filter(order=order).count() == 1


# 10. Muddati o'tgan keshbek balansga kirmaydi
def test_expired_cashback_excluded_from_balance(setup_data):
    d = setup_data
    order = _make_order(d["buyer"], d["pkg_product"], d["samarqand"])
    CashbackTransaction.objects.create(
        user=d["referrer"],
        order=order,
        kind=CashbackTransaction.Kind.EARN,
        status=CashbackTransaction.Status.AVAILABLE,
        amount=Decimal("18000"),
        available_at=timezone.now() - timedelta(days=200),
        expires_at=timezone.now() - timedelta(days=1),
    )
    assert get_balance(d["referrer"]) == Decimal("0")


# 11. Tovar narxi o'zgargach eski buyurtma hisobi o'zgarmaydi
def test_product_price_change_does_not_affect_existing_order(setup_data):
    d = setup_data
    order = _make_order(d["buyer"], d["pkg_product"], d["samarqand"])
    mark_paid(order)

    # Tovar narxini o'zgartiramiz
    d["pkg_product"].cost_price = Decimal("150000")
    d["pkg_product"].save()
    assert d["pkg_product"].sale_price == Decimal("306000")

    item = order.items.first()
    assert item.price == Decimal("180000")
    assert item.cost == Decimal("100000")

    today = timezone.localdate()
    stats = sales_stats(today, today)
    assert stats["revenue"] == Decimal("180000")
    assert stats["profit"] == Decimal("49400")


# 12. Do'kon yetkazmaydigan viloyat mijoziga tovar ko'rinmaydi
def test_region_filtering_hides_undeliverable_products(client, setup_data):
    d = setup_data
    samarqand_products = Product.objects.active().for_region(d["samarqand"])
    toshkent_products = Product.objects.active().for_region(d["toshkent"])

    assert d["local_product"] in toshkent_products
    assert d["local_product"] not in samarqand_products
    assert d["pkg_product"] in samarqand_products

    # HTTP darajasida viloyat tanlash
    client.post(reverse("shops:set_region"), {"region_id": d["samarqand"].pk})
    resp = client.get(reverse("catalog:catalog_list"))
    content = resp.content.decode("utf-8")
    assert "Smart Soat Paketi" in content
    assert "Faqat Toshkent Tovari" not in content


# 13. Qo'shimcha muhim testlar: Click/Payme webhook, OTP, self-referral, late-return clawback, single-shop cart
def test_click_and_payme_signatures(client, setup_data):
    d = setup_data
    order1 = _make_order(d["buyer"], d["pkg_product"], d["samarqand"])
    click_sig = sign_click("C1", "1", str(order1.pk), str(order1.total), "1", "2026-12-17")
    resp_click = client.post(
        reverse("payments:webhook", args=["click"]),
        data=json.dumps({
            "click_trans_id": "C1",
            "service_id": "1",
            "merchant_trans_id": str(order1.pk),
            "amount": str(order1.total),
            "action": "1",
            "sign_time": "2026-12-17",
            "sign_string": click_sig,
        }),
        content_type="application/json",
    )
    assert resp_click.status_code == 200
    order1.refresh_from_db()
    assert order1.status == Order.Status.PAID

    order2 = _make_order(d["buyer"], d["pkg_product"], d["samarqand"])
    auth = base64.b64encode(b"Paycom:dev-payme-secret").decode("utf-8")
    resp_payme = client.post(
        reverse("payments:webhook", args=["payme"]),
        data=json.dumps({
            "order_id": order2.pk,
            "amount": str(order2.total),
            "transaction_id": "PM-1",
        }),
        content_type="application/json",
        HTTP_AUTHORIZATION=f"Basic {auth}",
    )
    assert resp_payme.status_code == 200
    order2.refresh_from_db()
    assert order2.status == Order.Status.PAID


def test_late_return_clawback_after_cashback_spent(setup_data):
    d = setup_data
    # 1. Do'st sotib oladi va keshbek available bo'ladi
    o1 = _make_order(d["buyer"], d["pkg_product"], d["samarqand"])
    mark_paid(o1)
    CashbackTransaction.objects.filter(order=o1).update(
        status=CashbackTransaction.Status.AVAILABLE
    )
    assert get_balance(d["referrer"]) == Decimal("18000")

    # 2. Referrer o'z xaridida 18 000 so'mni ishlatib yuboradi
    o2 = _make_order(d["referrer"], d["pkg_product"], d["samarqand"], cashback_used=Decimal("18000"))
    CashbackTransaction.objects.create(
        user=d["referrer"],
        order=o2,
        kind=CashbackTransaction.Kind.SPEND,
        status=CashbackTransaction.Status.AVAILABLE,
        amount=Decimal("18000"),
    )
    assert get_balance(d["referrer"]) == Decimal("0")

    # 3. Do'st o1 ni qaytaradi -> balans -18 000 bo'ladi (keyingi xariddan ushlab qolinadi)
    mark_returned(o1)
    assert get_balance(d["referrer"]) == Decimal("-18000")
    assert max_cashback_for_cart(d["referrer"], [{"is_cashback_package": True, "line_total": Decimal("180000")}]) == Decimal("0")


def test_single_shop_cart_and_checkout_flow(client, setup_data):
    d = setup_data
    client.force_login(d["buyer"])

    # Savatga 1-do'kondan qo'shamiz
    client.post(reverse("orders:cart_add", args=[d["pkg_product"].pk]), {"qty": 1})
    # 2-do'kondan qo'shishga urinish rad etiladi
    client.post(reverse("orders:cart_add", args=[d["local_product"].pk]), {"qty": 1})
    assert client.session["market_cart"]["shop_id"] == d["shop_all"].pk

    # Checkout sahifasi va buyurtma yaratish
    resp = client.post(
        reverse("orders:checkout"),
        {
            "full_name": "Sardor Test",
            "phone": "+998903333333",
            "region": d["samarqand"].pk,
            "address": "Registon 5",
        },
    )
    assert resp.status_code == 302
    order = Order.objects.latest("id")
    assert order.items_total == Decimal("180000")
    assert order.delivery_cost == Decimal("30000")
    assert order.total == Decimal("210000")


def test_otp_login_with_referral_and_partner_links(client, setup_data):
    d = setup_data
    client.get(reverse("referral_link", args=[d["referrer"].referral_code]))
    client.get(reverse("partner_link", args=[d["approved_partner"].code]))

    otp = send_otp("+998907778899")
    # Rate limit tekshiruvi
    with pytest.raises(ValidationError):
        send_otp("+998907778899")

    # 2-bosqich: faqat SMS kod tekshiriladi, yangi foydalanuvchi hali yaratilmaydi
    resp_verify = client.post(
        reverse("accounts:login"),
        {
            "action": "verify_otp",
            "phone": "+998907778899",
            "code": otp.code,
        },
    )
    assert resp_verify.status_code == 200
    assert not User.objects.filter(phone="+998907778899").exists()

    # 3-bosqich: yosh chegarasi tekshiruvi (18+)
    resp_age = client.post(
        reverse("accounts:login"),
        {
            "action": "verify_age",
            "birth_date": "1998-05-15",
        },
    )
    assert resp_age.status_code == 200
    assert not User.objects.filter(phone="+998907778899").exists()

    # 4-bosqich: ism, familiya, GPS viloyat va rozilik bilan ro'yxatdan o'tish
    resp = client.post(
        reverse("accounts:login"),
        {
            "action": "complete_registration",
            "first_name": "Yangi",
            "last_name": "Mijoz",
            "region_id": d["samarqand"].pk,
            "accept_terms": "1",
        },
    )
    assert resp.status_code == 302
    new_user = User.objects.get(phone="+998907778899")
    assert new_user.first_name == "Yangi"
    assert new_user.last_name == "Mijoz"
    assert str(new_user.birth_date) == "1998-05-15"
    assert new_user.region == d["samarqand"]
    assert new_user.referred_by == d["referrer"]
    assert new_user.partner == d["approved_partner"]
    assert new_user.terms_accepted_at is not None


@override_settings(ALLOW_SELF_REFERRAL=False)
def test_self_referral_disabled_blocks_cashback(setup_data):
    d = setup_data
    d["referrer"].referred_by = d["referrer"]
    d["referrer"].save()
    order = _make_order(d["referrer"], d["pkg_product"], d["samarqand"])
    mark_paid(order)
    assert CashbackTransaction.objects.filter(order=order, kind="earn").count() == 0


def test_pages_smoke_check(client, setup_data):
    d = setup_data
    for url in [
        reverse("catalog:home"),
        reverse("catalog:catalog_list"),
        reverse("catalog:category_detail", args=[d["cat"].slug]),
        reverse("catalog:product_detail", args=[d["pkg_product"].slug]),
        reverse("shops:shop_detail", args=[d["shop_all"].slug]),
        reverse("orders:cart_detail"),
        reverse("accounts:login"),
    ]:
        assert client.get(url).status_code == 200

    client.force_login(d["buyer"])
    for url in [
        reverse("accounts:cabinet"),
        reverse("cashback:wallet"),
        reverse("partners:apply"),
        reverse("orders:order_list"),
    ]:
        assert client.get(url).status_code == 200

    staff = User.objects.create_superuser(phone="+998909999999", password="secret")
    client.force_login(staff, backend="apps.accounts.backends.StaffAuthBackend")
    session = client.session
    session["_site_role"] = "admin"
    session["admin_2fa_verified"] = True
    session.save()
    from apps.backoffice.models import StaffProfile
    from apps.backoffice.totp import generate_totp_secret
    StaffProfile.objects.update_or_create(
        user=staff,
        defaults={"totp_secret": generate_totp_secret(), "totp_enabled": True},
    )
    assert client.get(
        reverse("dashboard:home", urlconf="config.urls_admin"),
        HTTP_HOST="adm.keshbekmarket.local",
    ).status_code == 200


def test_silent_region_selection_and_online_geolocation(client, setup_data):
    d = setup_data
    # 1. GPS koordinata orqali Samarqand aniqlanishi (xabarsiz)
    resp = client.post(
        reverse("shops:detect_region"),
        data=json.dumps({"lat": 39.6542, "lon": 66.9597}),
        content_type="application/json",
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["ok"] is True
    assert body["region_id"] == d["samarqand"].pk
    assert body["changed"] is True

    # 2. Foydalanuvchi qo'lda Toshkentni tanlasa, "Hudud tanlandi" xabari chiqmaydi
    set_resp = client.post(
        reverse("shops:set_region"),
        data=json.dumps({"region_id": d["toshkent"].pk}),
        content_type="application/json",
    )
    assert set_resp.status_code == 200
    assert set_resp.json()["region_id"] == d["toshkent"].pk
    # Flash messages bo'sh bo'lishi kerak
    home_resp = client.get(reverse("catalog:home"))
    assert "Hudud tanlandi" not in home_resp.content.decode("utf-8")

    # 3. Qo'lda tanlangan hududni avtomatik detect (force=False) buzib yubormasligi kerak
    skip_resp = client.post(
        reverse("shops:detect_region"),
        data=json.dumps({"city": "Samarkand"}),
        content_type="application/json",
    )
    assert skip_resp.json()["skipped"] is True
    assert skip_resp.json()["region_id"] == d["toshkent"].pk

    # 4. force=True (GPS tugmasi bosilganda) esa yangilaydi
    force_resp = client.post(
        reverse("shops:detect_region"),
        data=json.dumps({"city": "Samarkand", "force": True}),
        content_type="application/json",
    )
    assert force_resp.json()["region_id"] == d["samarqand"].pk


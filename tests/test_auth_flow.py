import json
from decimal import Decimal
import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.services import send_otp
from apps.catalog.models import Category, Product
from apps.shops.models import Region, Shop

PUBLIC_HOST = "keshbekmarket.local"


@pytest.fixture
def auth_data(db):
    samarqand = Region.objects.create(name="Samarqand viloyati", code="samarqand")
    shop = Shop.objects.create(name="Global Savdo", slug="global-savdo", delivers_everywhere=True)
    cat = Category.objects.create(name="Elektronika", slug="elektronika")
    product = Product.objects.create(
        shop=shop,
        category=cat,
        name="Promo Smart Soat",
        slug="promo-smart-soat",
        cost_price=Decimal("80000"),
        shipping_cost=Decimal("20000"),
        markup=Decimal("1.80"),
        is_cashback_package=True,
        stock=10,
    )
    existing_user = User.objects.create_user(
        phone="+998901230001", first_name="Eski", last_name="Mijoz", region=samarqand
    )
    return {"samarqand": samarqand, "product": product, "existing_user": existing_user}


def test_auth_page_is_standalone_with_animated_promo_showcase(client, auth_data):
    resp = client.get(reverse("accounts:login"), HTTP_HOST=PUBLIC_HOST)
    body = resp.content.decode("utf-8")
    assert resp.status_code == 200
    # Standalone layout (base.html dagi global qidiruv paneli yo'q)
    assert "Mahsulotlar va keshbek paketlarini qidirish" not in body
    # Animated showcase va reklama tovar ko'rinadi
    assert 'id="promo-showcase"' in body
    assert "Promo Smart Soat" in body
    assert "promo-slide" in body
    # Asosiy maqsad va Xavfsizlik tooltipi
    assert "100% ni Keshbek" in body
    assert "Keng tanlov" in body
    assert "Keshbek bonus" in body
    assert "Tez yetkazish" in body
    assert "Oson qaytarish" in body
    assert "Butun O'zbekiston bo'ylab" in body
    assert "Xavfsizlik" in body
    assert "Himoyalangan ulanish" in body
    assert "SMS kod orqali xavfsiz kirish" not in body
    assert "GPS orqali avtomatik" not in body
    # Partnyorlik haqida hech qanday matn yo'q
    low = body.lower()
    assert "partnyor" not in low
    assert "hamkorlik" not in low
    # Privacy va Offer havolalari
    assert "/privacy/" in body
    assert "/offer/" in body


def test_public_home_and_cabinet_have_no_partner_mentions(client, auth_data):
    home = client.get(reverse("catalog:home"), HTTP_HOST=PUBLIC_HOST).content.decode("utf-8").lower()
    assert "partnyor" not in home
    assert "hamkorlik" not in home

    client.force_login(auth_data["existing_user"], backend="apps.accounts.backends.CustomerAuthBackend")
    cab = client.get(reverse("accounts:cabinet"), HTTP_HOST=PUBLIC_HOST).content.decode("utf-8").lower()
    assert "partnyor" not in cab
    assert "hamkorlik" not in cab


def test_step2_asks_only_sms_code_not_name_or_region(client, auth_data):
    resp = client.post(
        reverse("accounts:login"),
        {"action": "send_otp", "phone": "+998909001122"},
        HTTP_HOST=PUBLIC_HOST,
    )
    body = resp.content.decode("utf-8")
    assert resp.status_code == 200
    assert 'name="code"' in body
    assert 'name="first_name"' not in body
    assert 'name="last_name"' not in body
    assert 'name="full_name"' not in body
    assert "<select" not in body
    # Qayta yuborish tugmasi bor va 2 daqiqa (120s) taymer bilan uzatilgan
    assert 'id="resend-btn"' in body
    assert 'action" value="resend_otp"' in body
    assert resp.context["resend_wait_seconds"] >= 115


def test_page_refresh_resets_login_to_phone_step(client, auth_data):
    phone = "+998909002233"
    # 1. Step 2 (verify) da sahifani yangilash (GET) -> Step 1 ga qaytadi
    client.post(
        reverse("accounts:login"),
        {"action": "send_otp", "phone": phone},
        HTTP_HOST=PUBLIC_HOST,
    )
    assert client.session.get("otp_step") == "verify"

    refreshed = client.get(reverse("accounts:login"), HTTP_HOST=PUBLIC_HOST)
    body = refreshed.content.decode("utf-8")
    assert refreshed.status_code == 200
    assert 'name="phone"' in body
    assert 'name="code"' not in body
    assert "otp_step" not in client.session
    assert "otp_phone" not in client.session

    # 2. Step 3 (age_check) da sahifani yangilash (GET) -> Step 1 ga qaytadi
    session = client.session
    session["otp_step"] = "age_check"
    session["otp_verified_phone"] = phone
    session.save()
    client.get(reverse("accounts:login"), HTTP_HOST=PUBLIC_HOST)
    assert "otp_verified_phone" not in client.session
    assert "otp_step" not in client.session

    # 3. Step 4 (complete_profile) da sahifani yangilash (GET) -> Step 1 ga qaytadi
    session = client.session
    session["otp_step"] = "complete_profile"
    session["otp_verified_phone"] = phone
    session["otp_birth_date"] = "2000-01-15"
    session.save()
    client.get(reverse("accounts:login"), HTTP_HOST=PUBLIC_HOST)
    assert "otp_verified_phone" not in client.session
    assert "otp_birth_date" not in client.session
    assert "otp_step" not in client.session


def test_expired_or_used_otp_resets_to_phone_step(client, auth_data):
    from datetime import timedelta
    from django.utils import timezone
    from apps.accounts.models import PhoneOTP

    phone = "+998909004455"
    otp = send_otp(phone)
    # 1. Muddati tugagan kod -> 1-bosqichga (telefon kiritish) qaytadi
    PhoneOTP.objects.filter(pk=otp.pk).update(expires_at=timezone.now() - timedelta(minutes=1))
    session = client.session
    session["otp_step"] = "verify"
    session["otp_phone"] = phone
    session.save()

    resp = client.post(
        reverse("accounts:login"),
        {"action": "verify_otp", "phone": phone, "code": otp.code},
        HTTP_HOST=PUBLIC_HOST,
    )
    body = resp.content.decode("utf-8")
    assert resp.status_code == 200
    assert 'name="phone"' in body
    assert 'name="code"' not in body
    assert "otp_step" not in client.session
    assert "otp_phone" not in client.session

    # 2. Ishlatilgan kodni qayta yuborish (refresh replay) -> 1-bosqichga qaytadi
    PhoneOTP.objects.filter(pk=otp.pk).update(
        is_used=True,
        expires_at=timezone.now() + timedelta(minutes=5),
    )
    resp2 = client.post(
        reverse("accounts:login"),
        {"action": "verify_otp", "phone": phone, "code": otp.code},
        HTTP_HOST=PUBLIC_HOST,
    )
    body2 = resp2.content.decode("utf-8")
    assert resp2.status_code == 200
    assert 'name="phone"' in body2
    assert 'name="code"' not in body2
    assert "otp_step" not in client.session


def test_resend_cooldown_2_minutes_and_3_sms_per_30_minutes(client, auth_data):
    from datetime import timedelta
    from django.core.exceptions import ValidationError
    from django.utils import timezone
    from apps.accounts.models import PhoneOTP
    from apps.accounts.services import get_resend_wait_seconds

    phone = "+998903214567"
    now = timezone.now()

    # 1-SMS yuboriladi
    o1 = send_otp(phone)
    assert 115 <= get_resend_wait_seconds(phone) <= 120

    # 2 daqiqa o'tmasdan qayta yuborish rad etiladi
    with pytest.raises(ValidationError):
        send_otp(phone)

    # 1-SMS ni 3 daqiqa oldin qilamiz -> 2-SMS ruxsat etiladi
    PhoneOTP.objects.filter(pk=o1.pk).update(created_at=now - timedelta(minutes=3))
    o2 = send_otp(phone)

    # 1-SMS 6 daqiqa, 2-SMS 3 daqiqa oldin -> 3-SMS ruxsat etiladi
    PhoneOTP.objects.filter(pk=o1.pk).update(created_at=now - timedelta(minutes=6))
    PhoneOTP.objects.filter(pk=o2.pk).update(created_at=now - timedelta(minutes=3))
    o3 = send_otp(phone)

    # 3-SMS dan 3 daqiqa o'tsa ham (cooldown tugagan!), 30 daqiqada 3 ta SMS limiti ishlaydi!
    PhoneOTP.objects.filter(pk=o1.pk).update(created_at=now - timedelta(minutes=9))
    PhoneOTP.objects.filter(pk=o2.pk).update(created_at=now - timedelta(minutes=6))
    PhoneOTP.objects.filter(pk=o3.pk).update(created_at=now - timedelta(minutes=3))
    with pytest.raises(ValidationError) as exc_info:
        send_otp(phone)
    assert "30 daqiqa ichida" in exc_info.value.message
    assert "3 ta SMS" in exc_info.value.message

    # Eng eski SMS 31 daqiqa oldinga o'tgach 4-SMS ruxsat etiladi
    PhoneOTP.objects.filter(pk=o1.pk).update(created_at=now - timedelta(minutes=31))
    o4 = send_otp(phone)
    assert o4.pk is not None


def test_existing_user_logs_in_immediately_after_otp(client, auth_data):
    u = auth_data["existing_user"]
    otp = send_otp(u.phone)
    resp = client.post(
        reverse("accounts:login"),
        {"action": "verify_otp", "phone": u.phone, "code": otp.code},
        HTTP_HOST=PUBLIC_HOST,
    )
    assert resp.status_code == 302
    assert resp.url == reverse("catalog:home")
    assert int(client.session["_auth_user_id"]) == u.pk
    assert client.session["_site_role"] == "public"


def test_new_user_step3_age_check_then_step4_gps_and_consent(client, auth_data):
    from datetime import date
    from django.utils import timezone

    phone = "+998908887766"
    today = timezone.localdate()
    allowed_birth_date = date(today.year - 14, today.month, today.day)
    otp = send_otp(phone)

    # 1. OTP tasdiqlanadi -> yangi user hali DBda yo'q, avval yosh tekshiruvi (age_check) ochiladi
    r_verify = client.post(
        reverse("accounts:login"),
        {"action": "verify_otp", "phone": phone, "code": otp.code},
        HTTP_HOST=PUBLIC_HOST,
    )
    body = r_verify.content.decode("utf-8")
    assert r_verify.status_code == 200
    assert not User.objects.filter(phone=phone).exists()
    assert 'name="birth_date"' in body
    assert 'name="first_name"' not in body
    assert client.session.get("otp_step") == "age_check"

    # 1b. Yosh bosqichini chetlab o'tib to'g'ridan-to'g'ri complete_registration yuborib bo'lmaydi
    r_skip = client.post(
        reverse("accounts:login"),
        {
            "action": "complete_registration",
            "first_name": "Dilshod",
            "last_name": "Karimov",
            "accept_terms": "1",
        },
        HTTP_HOST=PUBLIC_HOST,
    )
    assert r_skip.status_code == 200
    assert not User.objects.filter(phone=phone).exists()
    assert 'name="birth_date"' in r_skip.content.decode("utf-8")

    # 1c. Aynan 14 yoshga to'lgan sana -> 4-bosqich (complete_profile) ochiladi
    r_age = client.post(
        reverse("accounts:login"),
        {"action": "verify_age", "birth_date": allowed_birth_date.isoformat()},
        HTTP_HOST=PUBLIC_HOST,
    )
    body_profile = r_age.content.decode("utf-8")
    assert r_age.status_code == 200
    assert client.session.get("otp_step") == "complete_profile"
    assert client.session.get("otp_birth_date") == allowed_birth_date.isoformat()
    assert 'name="first_name"' in body_profile
    assert 'name="last_name"' in body_profile
    assert "<select" not in body_profile  # Viloyat qo'lda dropdown emas!
    assert 'id="signup-region-id"' in body_profile
    assert "detectSignupLocation" in body_profile
    # Rozilik checkbox oldindan belgilanmagan
    assert 'name="accept_terms"' in body_profile
    assert "checked" not in body_profile.split('name="accept_terms"')[1][:60]

    # 2. GPS orqali hudud aniqlanadi
    gps = client.post(
        reverse("shops:detect_region"),
        data=json.dumps({"lat": 39.6542, "lon": 66.9597, "force": True}),
        content_type="application/json",
        HTTP_HOST=PUBLIC_HOST,
    )
    assert gps.status_code == 200
    assert gps.json()["region_id"] == auth_data["samarqand"].pk

    # 3. Rozilik belgilanmasa server rad etadi
    r_no_consent = client.post(
        reverse("accounts:login"),
        {
            "action": "complete_registration",
            "first_name": "Dilshod",
            "last_name": "Karimov",
            "region_id": auth_data["samarqand"].pk,
        },
        HTTP_HOST=PUBLIC_HOST,
    )
    assert r_no_consent.status_code == 200
    assert not User.objects.filter(phone=phone).exists()
    assert "rozilik" in r_no_consent.content.decode("utf-8").lower()

    # 4. Ism/familiya bo'sh bo'lsa server rad etadi
    r_no_name = client.post(
        reverse("accounts:login"),
        {
            "action": "complete_registration",
            "first_name": "Dilshod",
            "last_name": "",
            "accept_terms": "1",
        },
        HTTP_HOST=PUBLIC_HOST,
    )
    assert r_no_name.status_code == 200
    assert not User.objects.filter(phone=phone).exists()

    # 5. Barchasi to'g'ri -> foydalanuvchi yaratiladi, tug'ilgan sana, rozilik va GPS hududi yoziladi
    r_ok = client.post(
        reverse("accounts:login"),
        {
            "action": "complete_registration",
            "first_name": "Dilshod",
            "last_name": "Karimov",
            "accept_terms": "1",
        },
        HTTP_HOST=PUBLIC_HOST,
    )
    assert r_ok.status_code == 302
    assert r_ok.url == reverse("catalog:home")
    msgs = [m.message for m in list(r_ok.wsgi_request._messages)] if hasattr(r_ok.wsgi_request, "_messages") else []
    assert all("Xush kelibsiz" not in m for m in msgs)
    user = User.objects.get(phone=phone)
    assert user.first_name == "Dilshod"
    assert user.last_name == "Karimov"
    assert user.birth_date == allowed_birth_date
    assert user.region == auth_data["samarqand"]
    assert user.terms_accepted_at is not None
    assert user.terms_accepted_ip is not None
    assert int(client.session["_auth_user_id"]) == user.pk


def test_underage_registration_is_blocked_and_resets_to_phone(client, auth_data):
    from datetime import date, timedelta
    from django.utils import timezone

    phone = "+998905554433"
    today = timezone.localdate()
    # 14 yoshga 1 kun yetmagan sana -> bloklanishi shart
    underage_date = date(today.year - 14, today.month, today.day) + timedelta(days=1)

    otp = send_otp(phone)
    r_verify = client.post(
        reverse("accounts:login"),
        {"action": "verify_otp", "phone": phone, "code": otp.code},
        HTTP_HOST=PUBLIC_HOST,
    )
    assert r_verify.status_code == 200
    assert client.session.get("otp_step") == "age_check"

    # Kelajakdagi sana -> age_check bosqichida xatolik
    future_date = today + timedelta(days=10)
    r_future = client.post(
        reverse("accounts:login"),
        {"action": "verify_age", "birth_date": future_date.isoformat()},
        HTTP_HOST=PUBLIC_HOST,
    )
    assert r_future.status_code == 200
    assert client.session.get("otp_step") == "age_check"

    # 14 yoshdan kichik -> bloklanadi, sessiya tozalanadi va phone bosqichiga qaytadi
    r_underage = client.post(
        reverse("accounts:login"),
        {"action": "verify_age", "birth_date": underage_date.isoformat()},
        HTTP_HOST=PUBLIC_HOST,
    )
    body = r_underage.content.decode("utf-8")
    assert r_underage.status_code == 200
    assert not User.objects.filter(phone=phone).exists()
    assert "14 yosh" in body
    assert 'name="phone"' in body
    assert "otp_verified_phone" not in client.session
    assert "otp_step" not in client.session
    assert "otp_birth_date" not in client.session


def test_reset_phone_clears_verified_state(client, auth_data):
    phone = "+998907771122"
    otp = send_otp(phone)
    client.post(
        reverse("accounts:login"),
        {"action": "verify_otp", "phone": phone, "code": otp.code},
        HTTP_HOST=PUBLIC_HOST,
    )
    assert client.session.get("otp_verified_phone") == phone

    client.post(reverse("accounts:login"), {"action": "reset_phone"}, HTTP_HOST=PUBLIC_HOST)
    assert "otp_verified_phone" not in client.session
    assert "otp_step" not in client.session


def test_legal_placeholder_pages_return_200(client, auth_data):
    assert client.get(reverse("accounts:privacy"), HTTP_HOST=PUBLIC_HOST).status_code == 200
    assert client.get(reverse("accounts:offer"), HTTP_HOST=PUBLIC_HOST).status_code == 200


def test_no_xitoy_mentions_and_admin_configurable_login_settings(client, auth_data):
    from apps.backoffice.models import AuditLog, Role, StaffProfile
    from apps.backoffice.services import ensure_default_roles
    from apps.backoffice.totp import generate_totp_secret
    from apps.core.models import SiteSettings

    # Public sahifalarda "Xitoy" / "Xitoydan" yozuvi yo'q
    for url in (reverse("accounts:login"), reverse("catalog:home")):
        html = client.get(url, HTTP_HOST=PUBLIC_HOST).content.decode("utf-8").lower()
        assert "xitoy" not in html

    # Ikkinchi tovar yaratamiz (admin panelda faqat buni tanlaymiz)
    other_prod = Product.objects.create(
        shop=auth_data["product"].shop,
        category=auth_data["product"].category,
        name="Tanlangan Maxsus Tovar",
        slug="tanlangan-maxsus-tovar",
        cost_price=Decimal("50000"),
        shipping_cost=Decimal("10000"),
        markup=Decimal("1.80"),
        is_cashback_package=False,
        stock=5,
    )

    ensure_default_roles()
    superadmin = User.objects.create_superuser(phone="+998901112233", password="StrongPassword123!")
    StaffProfile.objects.update_or_create(
        user=superadmin,
        defaults={
            "role": Role.objects.get(code="superadmin"),
            "totp_secret": generate_totp_secret(),
            "totp_enabled": True,
        },
    )

    admin_client = client
    admin_client.force_login(superadmin, backend="apps.accounts.backends.StaffAuthBackend")
    sess = admin_client.session
    sess["_site_role"] = "admin"
    sess["admin_2fa_verified"] = True
    sess.save()

    # Admin panel /settings/ ochiladi va saqlanadi
    assert admin_client.get("/settings/", HTTP_HOST="adm.keshbekmarket.local").status_code == 200
    resp_save = admin_client.post(
        "/settings/",
        {
            "site_tagline": "Yangi shior 2026",
            "auth_trust_items": "Payme • Uzum • Pochta Express",
            "security_tooltip_title": "SSL Himoya",
            "security_tooltip_text": "Ma'lumotlar 256-bit shifrlangan.",
            "featured_products": [str(other_prod.pk)],
        },
        HTTP_HOST="adm.keshbekmarket.local",
    )
    assert resp_save.status_code == 302

    cfg = SiteSettings.get_solo()
    assert cfg.auth_trust_items == "Payme • Uzum • Pochta Express"
    assert AuditLog.objects.filter(action="update_site_settings").exists()

    # Endi kirish sahifasida yangi yozuv va aynan tanlangan tovar chiqadi
    import html as html_mod
    admin_client.logout()
    login_html = html_mod.unescape(
        admin_client.get(reverse("accounts:login"), HTTP_HOST=PUBLIC_HOST).content.decode("utf-8")
    )
    assert "Payme • Uzum • Pochta Express" in login_html
    assert "Yangi shior 2026" in login_html
    assert "SSL Himoya" in login_html
    assert "Ma'lumotlar 256-bit shifrlangan." in login_html
    assert "Tanlangan Maxsus Tovar" in login_html
    assert "Promo Smart Soat" not in login_html

    # Operator /settings/ ga kira olmaydi (403)
    operator = User.objects.create_user(phone="+998901112244", password="OpPassword123!", is_staff=True)
    StaffProfile.objects.create(
        user=operator,
        role=Role.objects.get(code="operator"),
        totp_secret=generate_totp_secret(),
        totp_enabled=True,
    )
    admin_client.force_login(operator, backend="apps.accounts.backends.StaffAuthBackend")
    sess = admin_client.session
    sess["_site_role"] = "admin"
    sess["admin_2fa_verified"] = True
    sess.save()
    assert admin_client.get("/settings/", HTTP_HOST="adm.keshbekmarket.local").status_code == 403


def test_debug_mode_always_uses_123466_otp(db):
    from django.test import override_settings
    from apps.accounts.services import generate_otp_code

    with override_settings(DEBUG=True):
        assert generate_otp_code() == "123466"
        otp = send_otp("+998901239988")
        assert otp.code == "123466"

    with override_settings(DEBUG=False):
        code = generate_otp_code()
        assert len(code) == 6 and code.isdigit()


def test_otp_attempts_decrement_and_block_ip_for_30_minutes(client, auth_data):
    from datetime import timedelta
    from django.test import override_settings
    from django.utils import timezone
    from apps.accounts.models import OTPBlockedIP, PhoneOTP

    phone = "+998904445566"
    bad_ip = "203.0.113.10"
    other_ip = "203.0.113.20"

    with override_settings(DEBUG=True):
        otp = send_otp(phone, ip=bad_ip)
        assert otp.code == "123466"

        # 4 marta noto'g'ri kod -> qolgan urinishlar 4 -> 3 -> 2 -> 1 bo'lib kamayadi
        for expected_remaining in (4, 3, 2, 1):
            resp = client.post(
                reverse("accounts:login"),
                {"action": "verify_otp", "phone": phone, "code": "000000"},
                HTTP_HOST=PUBLIC_HOST,
                REMOTE_ADDR=bad_ip,
            )
            html = resp.content.decode("utf-8")
            assert f"Qolgan urinishlar: {expected_remaining}" in html
            otp.refresh_from_db()
            assert otp.attempts == 5 - expected_remaining
            assert not OTPBlockedIP.objects.filter(ip=bad_ip).exists()

        # 5-noto'g'ri urinish -> OTP yopiladi va IP 30 daqiqaga bloklanadi
        resp_block = client.post(
            reverse("accounts:login"),
            {"action": "verify_otp", "phone": phone, "code": "000000"},
            HTTP_HOST=PUBLIC_HOST,
            REMOTE_ADDR=bad_ip,
        )
        assert "30 daqiqaga bloklandi" in resp_block.content.decode("utf-8")
        otp.refresh_from_db()
        assert otp.attempts == 5
        assert otp.is_used is True

        block = OTPBlockedIP.objects.get(ip=bad_ip)
        diff_min = (block.blocked_until - timezone.now()).total_seconds() / 60
        assert 28 <= diff_min <= 31

        # Bloklangan IP boshqa raqamga ham SMS so'ray olmaydi
        resp_send_blocked = client.post(
            reverse("accounts:login"),
            {"action": "send_otp", "phone": "+998909998877"},
            HTTP_HOST=PUBLIC_HOST,
            REMOTE_ADDR=bad_ip,
        )
        assert "bloklangan" in resp_send_blocked.content.decode("utf-8").lower()

        # Boshqa IP bemalol SMS ola oladi
        otp_other = send_otp("+998909998877", ip=other_ip)
        assert otp_other.code == "123466"

        # Blok muddati o'tgach eski IP yana ishlaydi
        OTPBlockedIP.objects.filter(ip=bad_ip).update(blocked_until=timezone.now() - timedelta(minutes=1))
        otp_after = send_otp("+998905556611", ip=bad_ip)
        assert otp_after.code == "123466"

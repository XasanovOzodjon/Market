from io import BytesIO
from datetime import date, timedelta
import pytest
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts.models import User
from apps.shops.models import Region

PUBLIC_HOST = "keshbekmarket.local"


@pytest.fixture
def profile_data(db):
    toshkent = Region.objects.create(name="Toshkent shahri", code="toshkent")
    samarqand = Region.objects.create(name="Samarqand viloyati", code="samarqand")
    user = User.objects.create_user(
        phone="+998901112233",
        first_name="Ozodjon",
        last_name="Hasanov",
        email="old@example.com",
        region=toshkent,
    )
    return {"user": user, "toshkent": toshkent, "samarqand": samarqand}


def _make_png_bytes():
    buf = BytesIO()
    Image.new("RGB", (64, 64), color=(112, 0, 255)).save(buf, format="PNG")
    return buf.getvalue()


def test_profile_view_and_edit_pages_render(client, profile_data):
    user = profile_data["user"]
    client.force_login(user, backend="apps.accounts.backends.CustomerAuthBackend")

    resp = client.get(reverse("accounts:cabinet"), HTTP_HOST=PUBLIC_HOST)
    assert resp.status_code == 200
    body = resp.content.decode("utf-8")
    assert "Mening ma'lumotlarim" in body
    assert f"ID: {user.id}" in body
    assert "Ozodjon Hasanov" in body
    assert "old@example.com" in body
    assert "Profilni tahrirlash" in body
    assert "partnyor" not in body.lower()
    assert "hamkorlik" not in body.lower()

    edit_resp = client.get(f"{reverse('accounts:cabinet')}?edit=1", HTTP_HOST=PUBLIC_HOST)
    assert edit_resp.status_code == 200
    edit_body = edit_resp.content.decode("utf-8")
    assert "Shaxsiy ma'lumotlar" in edit_body
    assert 'enctype="multipart/form-data"' in edit_body
    assert 'name="passport_series"' in edit_body
    assert 'name="birth_date"' in edit_body
    assert 'name="gender"' in edit_body
    assert 'name="address"' in edit_body
    assert 'name="work_address"' in edit_body
    assert "O'zgarishlarni saqlash" in edit_body
    assert "Bekor qilish" in edit_body


def test_profile_update_saves_all_fields_and_avatar(client, profile_data, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    user = profile_data["user"]
    samarqand = profile_data["samarqand"]
    client.force_login(user, backend="apps.accounts.backends.CustomerAuthBackend")

    avatar = SimpleUploadedFile("avatar.png", _make_png_bytes(), content_type="image/png")
    resp = client.post(
        reverse("accounts:cabinet"),
        {
            "first_name": "Ali",
            "last_name": "Valiyev",
            "email": "ali@example.com",
            "passport_series": "ab1234567",
            "birth_date": "1998-05-14",
            "gender": "male",
            "address": "Amir Temur 10",
            "work_address": "IT Park 5",
            "region": str(samarqand.id),
            "avatar": avatar,
        },
        HTTP_HOST=PUBLIC_HOST,
    )
    assert resp.status_code == 302
    assert resp.url == reverse("accounts:cabinet")

    user.refresh_from_db()
    assert user.first_name == "Ali"
    assert user.last_name == "Valiyev"
    assert user.email == "ali@example.com"
    assert user.passport_series == "AB1234567"
    assert user.birth_date == date(1998, 5, 14)
    assert user.gender == "male"
    assert user.address == "Amir Temur 10"
    assert user.work_address == "IT Park 5"
    assert user.region_id == samarqand.id
    assert bool(user.avatar) is True

    view_body = client.get(reverse("accounts:cabinet"), HTTP_HOST=PUBLIC_HOST).content.decode("utf-8")
    assert "Ali Valiyev" in view_body
    assert "AB1234567" in view_body
    assert "14-05-1998" in view_body
    assert "Erkak" in view_body
    assert "Amir Temur 10" in view_body
    assert "IT Park 5" in view_body
    assert user.avatar.url in view_body


def test_profile_update_rejects_invalid_inputs_and_preserves_edit_form(client, profile_data):
    user = profile_data["user"]
    client.force_login(user, backend="apps.accounts.backends.CustomerAuthBackend")

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    bad_file = SimpleUploadedFile("fake.png", b"not-an-image", content_type="image/png")

    resp = client.post(
        reverse("accounts:cabinet"),
        {
            "first_name": "TestIsm",
            "last_name": "TestFam",
            "email": "not-an-email",
            "birth_date": tomorrow,
            "gender": "invalid",
            "avatar": bad_file,
        },
        HTTP_HOST=PUBLIC_HOST,
    )
    assert resp.status_code == 200
    assert resp.context["is_editing"] is True
    assert resp.context["form_values"]["first_name"] == "TestIsm"

    user.refresh_from_db()
    assert user.first_name == "Ozodjon"
    assert user.email == "old@example.com"
    assert not user.avatar


def test_order_list_empty_state_and_tabs(client, profile_data):
    from apps.orders.models import Order
    from apps.shops.models import Shop

    user = profile_data["user"]
    region = profile_data["toshkent"]
    shop = Shop.objects.create(name="Test Shop", slug="test-shop", delivers_everywhere=True)
    client.force_login(user, backend="apps.accounts.backends.CustomerAuthBackend")

    # 1. Bo'sh holat
    empty_resp = client.get(reverse("orders:order_list"), HTTP_HOST=PUBLIC_HOST)
    assert empty_resp.status_code == 200
    empty_body = empty_resp.content.decode("utf-8")
    assert "Mening buyurtmalarim" in empty_body
    assert "Faol" in empty_body
    assert "Barchasi" in empty_body
    assert "Sizda hali xaridlar yo'q" in empty_body
    assert "Tovarlarga o'tish" in empty_body
    assert "partnyor" not in empty_body.lower()

    # 2. Faqat yakunlangan buyurtma bor -> "Faol" da bo'sh, "Barchasi" da ko'rinadi
    delivered = Order.objects.create(
        user=user,
        shop=shop,
        region=region,
        status=Order.Status.DELIVERED,
        full_name="Ozodjon",
        phone=user.phone,
        address="Manzil 1",
        total=50000,
    )
    active_resp = client.get(f"{reverse('orders:order_list')}?tab=active", HTTP_HOST=PUBLIC_HOST)
    assert active_resp.context["active_count"] == 0
    assert active_resp.context["all_count"] == 1
    assert "Sizda hozircha faol xaridlar yo'q" in active_resp.content.decode("utf-8")

    all_resp = client.get(f"{reverse('orders:order_list')}?tab=all", HTTP_HOST=PUBLIC_HOST)
    assert f"Buyurtma #{delivered.id}" in all_resp.content.decode("utf-8")

    # 3. Faol buyurtma qo'shilganda "Faol" da ko'rinadi
    paid = Order.objects.create(
        user=user,
        shop=shop,
        region=region,
        status=Order.Status.PAID,
        full_name="Ozodjon",
        phone=user.phone,
        address="Manzil 2",
        total=75000,
    )
    active_resp2 = client.get(f"{reverse('orders:order_list')}?tab=active", HTTP_HOST=PUBLIC_HOST)
    body2 = active_resp2.content.decode("utf-8")
    assert active_resp2.context["active_count"] == 1
    assert f"Buyurtma #{paid.id}" in body2
    assert f"Buyurtma #{delivered.id}" not in body2

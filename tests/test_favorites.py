from decimal import Decimal
import pytest
from django.urls import reverse

from apps.accounts.models import User
from apps.catalog.models import Category, Favorite, Product
from apps.shops.models import Shop

PUBLIC_HOST = "keshbekmarket.local"


@pytest.fixture
def fav_data(db):
    shop = Shop.objects.create(name="Test Do'kon", slug="test-dokon", delivers_everywhere=True)
    cat = Category.objects.create(name="Gadjetlar", slug="gadjetlar")
    p1 = Product.objects.create(
        shop=shop,
        category=cat,
        name="Smart Soat Test",
        slug="smart-soat-test",
        cost_price=Decimal("80000"),
        shipping_cost=Decimal("20000"),
        markup=Decimal("1.80"),
        stock=5,
    )
    p2 = Product.objects.create(
        shop=shop,
        category=cat,
        name="Quloqchin Test",
        slug="quloqchin-test",
        cost_price=Decimal("50000"),
        shipping_cost=Decimal("10000"),
        markup=Decimal("1.80"),
        stock=8,
    )
    user = User.objects.create_user(phone="+998901234455", first_name="Ozodjon")
    return {"user": user, "p1": p1, "p2": p2}


def test_favorites_empty_state_guest_and_auth(client, fav_data):
    resp_guest = client.get(reverse("catalog:favorites_list"), HTTP_HOST=PUBLIC_HOST)
    assert resp_guest.status_code == 200
    body_guest = resp_guest.content.decode("utf-8")
    assert "Sevimlilar ro'yxati hozircha bo'sh" in body_guest
    assert "Tovarlarga o'tish" in body_guest
    assert "partnyor" not in body_guest.lower()

    client.force_login(fav_data["user"], backend="apps.accounts.backends.CustomerAuthBackend")
    resp_auth = client.get(reverse("catalog:favorites_list"), HTTP_HOST=PUBLIC_HOST)
    assert resp_auth.status_code == 200
    body_auth = resp_auth.content.decode("utf-8")
    assert "Sevimlilar ro'yxati hozircha bo'sh" in body_auth
    assert "Keshbek hamyoni" in body_auth  # sidebar mavjud
    assert "partnyor" not in body_auth.lower()


def test_authenticated_favorite_toggle_and_clear(client, fav_data):
    user = fav_data["user"]
    p1, p2 = fav_data["p1"], fav_data["p2"]
    client.force_login(user, backend="apps.accounts.backends.CustomerAuthBackend")

    # JSON toggle add
    r1 = client.post(
        reverse("catalog:favorite_toggle", args=[p1.id]),
        HTTP_HOST=PUBLIC_HOST,
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert r1.status_code == 200
    data1 = r1.json()
    assert data1["ok"] is True
    assert data1["is_favorited"] is True
    assert data1["favorites_count"] == 1
    assert Favorite.objects.filter(user=user, product=p1).exists()

    # Detail & list show active state
    detail_html = client.get(reverse("catalog:product_detail", args=[p1.slug]), HTTP_HOST=PUBLIC_HOST).content.decode("utf-8")
    assert 'data-fav-active="true"' in detail_html

    fav_html = client.get(reverse("catalog:favorites_list"), HTTP_HOST=PUBLIC_HOST).content.decode("utf-8")
    assert p1.name in fav_html
    assert p2.name not in fav_html

    # Add second, then toggle off first
    client.post(reverse("catalog:favorite_toggle", args=[p2.id]), HTTP_HOST=PUBLIC_HOST)
    r_remove = client.post(
        reverse("catalog:favorite_toggle", args=[p1.id]),
        HTTP_HOST=PUBLIC_HOST,
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert r_remove.json()["is_favorited"] is False
    assert r_remove.json()["favorites_count"] == 1

    # Clear all
    r_clear = client.post(reverse("catalog:favorites_clear"), HTTP_HOST=PUBLIC_HOST)
    assert r_clear.status_code == 302
    assert Favorite.objects.filter(user=user).count() == 0


def test_guest_favorite_toggle_persists_in_session(client, fav_data):
    p1 = fav_data["p1"]

    r_add = client.post(
        reverse("catalog:favorite_toggle", args=[p1.id]),
        HTTP_HOST=PUBLIC_HOST,
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert r_add.status_code == 200
    assert r_add.json()["is_favorited"] is True
    assert r_add.json()["favorites_count"] == 1

    fav_html = client.get(reverse("catalog:favorites_list"), HTTP_HOST=PUBLIC_HOST).content.decode("utf-8")
    assert p1.name in fav_html

    r_clear = client.post(reverse("catalog:favorites_clear"), HTTP_HOST=PUBLIC_HOST)
    assert r_clear.status_code == 302
    assert "Sevimlilar ro'yxati hozircha bo'sh" in client.get(
        reverse("catalog:favorites_list"), HTTP_HOST=PUBLIC_HOST
    ).content.decode("utf-8")

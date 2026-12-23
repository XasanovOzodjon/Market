from .models import Favorite, Product

SESSION_KEY = "favorite_product_ids"


def get_favorite_ids(request) -> set[int]:
    """Foydalanuvchi (DB) yoki mehmon (sessiya) sevimli tovar ID larini qaytaradi."""
    if request.user.is_authenticated:
        return set(
            Favorite.objects.filter(
                user=request.user,
                product__is_active=True,
                product__shop__is_active=True,
            ).values_list("product_id", flat=True)
        )
    raw = request.session.get(SESSION_KEY) or []
    ids = [int(x) for x in raw if str(x).isdigit()]
    if not ids:
        return set()
    return set(
        Product.objects.active().filter(pk__in=ids).values_list("id", flat=True)
    )


def favorites_context(request):
    fav_ids = get_favorite_ids(request)
    return {
        "favorite_ids": fav_ids,
        "favorites_count": len(fav_ids),
    }

import json
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from .context_processors import get_current_region
from .geo import match_region
from .models import Region, Shop


def set_region(request):
    """Hududni jimgina (xabarnoma chiqarmasdan) sessiya va profilga saqlaydi."""
    if request.content_type == "application/json":
        try:
            data = json.loads(request.body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            data = {}
        region_id = data.get("region_id")
    else:
        region_id = request.POST.get("region_id") or request.GET.get("region_id")

    request.session["region_manual"] = True
    request.session["region_auto_checked"] = True
    selected = None

    if str(region_id) == "all":
        request.session.pop("region_id", None)
    elif region_id:
        selected = get_object_or_404(Region, pk=region_id)
        request.session["region_id"] = selected.pk
        if request.user.is_authenticated:
            request.user.region = selected
            request.user.save(update_fields=["region"])

    if (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or request.content_type == "application/json"
    ):
        return JsonResponse(
            {
                "ok": True,
                "region_id": selected.pk if selected else None,
                "region_name": _(selected.name) if selected else _("Butun O'zbekiston"),
            }
        )

    next_url = (
        request.POST.get("next")
        or request.GET.get("next")
        or request.META.get("HTTP_REFERER")
        or "/"
    )
    return redirect(next_url)


@require_POST
def detect_region(request):
    """Onlayn lokatsiya (GPS koordinata yoki IP shahar/viloyat) bo'yicha hududni aniqlaydi."""
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        data = request.POST.dict()

    force = bool(data.get("force", False))
    if request.session.get("region_manual") and not force:
        current = get_current_region(request)
        return JsonResponse(
            {
                "ok": True,
                "skipped": True,
                "changed": False,
                "region_id": current.pk if current else None,
                "region_name": _(current.name) if current else _("Butun O'zbekiston"),
            }
        )

    request.session["region_auto_checked"] = True
    if force:
        request.session["region_manual"] = True

    region = match_region(
        lat=data.get("lat"),
        lon=data.get("lon"),
        region_name=data.get("region", ""),
        city=data.get("city", ""),
    )

    prev_id = request.session.get("region_id")
    if region is not None:
        request.session["region_id"] = region.pk
        if request.user.is_authenticated and (force or request.user.region_id is None):
            request.user.region = region
            request.user.save(update_fields=["region"])
        return JsonResponse(
            {
                "ok": True,
                "changed": prev_id != region.pk,
                "region_id": region.pk,
                "region_name": _(region.name),
            }
        )

    return JsonResponse(
        {
            "ok": True,
            "changed": False,
            "region_id": prev_id,
            "region_name": _("Butun O'zbekiston"),
        }
    )


def shop_detail(request, slug):
    shop = get_object_or_404(Shop, slug=slug, is_active=True)
    current_region = get_current_region(request)
    delivers = True if current_region is None else shop.delivers_to(current_region)

    products = (
        shop.products.filter(is_active=True)
        .select_related("category")
        .prefetch_related("images")
    )
    if not delivers:
        products = products.none()

    return render(
        request,
        "shops/shop_detail.html",
        {
            "shop": shop,
            "products": products,
            "delivers_to_current_region": delivers,
        },
    )

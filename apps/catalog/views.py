from django.contrib import messages
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.delivery.models import DeliveryRate
from apps.shops.context_processors import get_current_region
from apps.shops.models import Shop
from .context_processors import SESSION_KEY, get_favorite_ids
from .models import Category, Favorite, Product


def home(request):
    current_region = get_current_region(request)
    base_qs = (
        Product.objects.active()
        .for_region(current_region)
        .select_related("shop", "category")
        .prefetch_related("images")
    )
    cashback_packages = base_qs.filter(is_cashback_package=True)[:4]
    products = base_qs[:12]
    categories = Category.objects.filter(parent__isnull=True)
    shops = Shop.objects.filter(is_active=True)
    if current_region is not None:
        shops = shops.filter(
            Q(delivers_everywhere=True) | Q(regions=current_region)
        ).distinct()

    return render(
        request,
        "catalog/home.html",
        {
            "products": products,
            "cashback_packages": cashback_packages,
            "categories": categories,
            "shops": shops[:6],
        },
    )


def catalog_list(request, slug=None):
    current_region = get_current_region(request)
    category = None
    qs = (
        Product.objects.active()
        .for_region(current_region)
        .select_related("shop", "category")
        .prefetch_related("images")
    )

    if slug:
        category = get_object_or_404(Category, slug=slug)
        child_ids = list(category.children.values_list("id", flat=True))
        qs = qs.filter(category_id__in=[category.id, *child_ids])

    q = request.GET.get("q", "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q))

    if request.GET.get("packages") == "1":
        qs = qs.filter(is_cashback_package=True)

    sort = request.GET.get("sort", "newest")
    if sort == "price_asc":
        qs = qs.order_by("sale_price")
    elif sort == "price_desc":
        qs = qs.order_by("-sale_price")
    else:
        qs = qs.order_by("-created_at")

    return render(
        request,
        "catalog/catalog_list.html",
        {
            "products": qs,
            "category": category,
            "categories": Category.objects.all(),
            "q": q,
            "sort": sort,
            "packages_only": request.GET.get("packages") == "1",
        },
    )


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.active().select_related("shop", "category").prefetch_related("images"),
        slug=slug,
    )
    current_region = get_current_region(request)
    delivers = True if current_region is None else product.shop.delivers_to(current_region)
    delivery_rate = None
    delivery_estimate = None
    if current_region:
        delivery_rate = DeliveryRate.objects.filter(region=current_region).first()
        if delivery_rate:
            delivery_estimate = delivery_rate.cost_for(product.weight_grams)

    related = (
        Product.objects.active()
        .for_region(current_region)
        .filter(category=product.category)
        .exclude(pk=product.pk)[:4]
    )

    return render(
        request,
        "catalog/product_detail.html",
        {
            "product": product,
            "prices": product.prices(),
            "delivers_to_current_region": delivers,
            "delivery_rate": delivery_rate,
            "delivery_estimate": delivery_estimate,
            "related_products": related,
        },
    )


def favorites_list(request):
    if request.user.is_authenticated:
        fav_qs = (
            Favorite.objects.filter(
                user=request.user,
                product__is_active=True,
                product__shop__is_active=True,
            )
            .select_related("product__shop", "product__category")
            .prefetch_related("product__images")
        )
        products = [fav.product for fav in fav_qs]
    else:
        raw = request.session.get(SESSION_KEY) or []
        ordered_ids = [int(x) for x in raw if str(x).isdigit()]
        if ordered_ids:
            prod_map = {
                p.id: p
                for p in Product.objects.active()
                .filter(pk__in=ordered_ids)
                .select_related("shop", "category")
                .prefetch_related("images")
            }
            products = [prod_map[pid] for pid in reversed(ordered_ids) if pid in prod_map]
        else:
            products = []

    return render(
        request,
        "catalog/favorites.html",
        {"products": products},
    )


@require_POST
def favorite_toggle(request, product_id):
    product = get_object_or_404(Product.objects.active(), pk=product_id)

    if request.user.is_authenticated:
        fav, created = Favorite.objects.get_or_create(user=request.user, product=product)
        if not created:
            fav.delete()
            is_favorited = False
        else:
            is_favorited = True
        count = len(get_favorite_ids(request))
    else:
        raw = request.session.get(SESSION_KEY) or []
        ids = [int(x) for x in raw if str(x).isdigit()]
        if product.id in ids:
            ids = [x for x in ids if x != product.id]
            is_favorited = False
        else:
            ids.append(product.id)
            is_favorited = True
        request.session[SESSION_KEY] = ids
        request.session.modified = True
        count = len(get_favorite_ids(request))

    msg = "Sevimlilarga qo'shildi" if is_favorited else "Sevimlilardan olib tashlandi"

    wants_json = (
        request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in (request.headers.get("Accept") or "")
    )
    if wants_json:
        return JsonResponse(
            {
                "ok": True,
                "product_id": product.id,
                "is_favorited": is_favorited,
                "favorites_count": count,
                "message": msg,
            }
        )

    messages.success(request, msg)
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER") or "catalog:favorites_list"
    return redirect(next_url)


@require_POST
def favorites_clear(request):
    if request.user.is_authenticated:
        Favorite.objects.filter(user=request.user).delete()
    else:
        request.session.pop(SESSION_KEY, None)
        request.session.modified = True
    messages.info(request, "Sevimlilar ro'yxati tozalandi.")
    return redirect("catalog:favorites_list")

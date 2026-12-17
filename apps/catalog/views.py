from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from apps.delivery.models import DeliveryRate
from apps.shops.context_processors import get_current_region
from apps.shops.models import Shop
from .models import Category, Product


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

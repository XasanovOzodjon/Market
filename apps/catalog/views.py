from datetime import timedelta
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from apps.core.models import SiteSettings
from apps.delivery.models import DeliveryRate
from apps.orders.models import Order, OrderItem
from apps.shops.context_processors import get_current_region
from apps.shops.models import Shop
from .context_processors import SESSION_KEY, get_favorite_ids
from .models import Category, Favorite, Product, ProductReview, ProductReviewImage


def home(request):
    current_region = get_current_region(request)
    base_qs = (
        Product.objects.active()
        .for_region(current_region)
        .select_related("shop", "category")
        .prefetch_related("images")
    )
    # Keng ekranlardagi 5 ustunli setka to'liq chiqishi uchun 5 ta paket va 10 ta tovar olinadi
    cashback_packages = base_qs.filter(is_cashback_package=True)[:5]
    products = base_qs[:10]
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
        Product.objects.active()
        .select_related("shop", "category", "category__parent")
        .prefetch_related("images"),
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

    # Kategoriya ierarxiyasi (breadcrumb uchun)
    category_breadcrumbs = []
    node = product.category
    seen_cats = set()
    while node and node.pk not in seen_cats:
        seen_cats.add(node.pk)
        category_breadcrumbs.append(node)
        node = node.parent
    category_breadcrumbs.reverse()

    # Bir rang guruhidagi boshqa faol tovarlar (Uzum uslubidagi rang tanlovi)
    color_variants = []
    if product.color_group:
        color_variants = list(
            Product.objects.active()
            .filter(color_group=product.color_group)
            .prefetch_related("images")
            .order_by("id")
        )

    # Real sotuv ko'rsatkichlari (faqat to'langan, yuborilgan va yetkazilgan buyurtmalar)
    paid_statuses = (Order.Status.PAID, Order.Status.SHIPPED, Order.Status.DELIVERED)
    week_ago = timezone.now() - timedelta(days=7)
    order_stats = OrderItem.objects.filter(
        product=product,
        order__status__in=paid_statuses,
    ).aggregate(total_qty=Sum("qty"))
    weekly_stats = OrderItem.objects.filter(
        product=product,
        order__status__in=paid_statuses,
        order__created_at__gte=week_ago,
    ).aggregate(week_qty=Sum("qty"))
    order_count = int(order_stats["total_qty"] or 0)
    weekly_order_count = int(weekly_stats["week_qty"] or 0)

    # Haqiqiy sharhlar, o'rtacha baho va mijoz rasmlari
    reviews_qs = (
        ProductReview.objects.filter(product=product, is_approved=True)
        .select_related("user")
        .prefetch_related("images")
    )
    reviews = list(reviews_qs)
    review_count = len(reviews)
    avg_rating = reviews_qs.aggregate(avg=Avg("rating"))["avg"]
    avg_rating_val = round(float(avg_rating), 1) if avg_rating is not None else 0.0

    # Yulduzlar kesimi (5 dan 1 gacha)
    counts_by_star = {
        row["rating"]: row["c"]
        for row in reviews_qs.values("rating").annotate(c=Count("id"))
    }
    rating_breakdown = [
        {
            "star": star,
            "count": counts_by_star.get(star, 0),
            "percent": int(round(counts_by_star.get(star, 0) * 100 / review_count)) if review_count else 0,
        }
        for star in (5, 4, 3, 2, 1)
    ]

    review_photos = []
    for rev in reviews:
        for img in rev.images.all():
            review_photos.append({"url": img.image.url, "author": rev.masked_author, "rating": rev.rating})

    user_review = None
    if request.user.is_authenticated:
        user_review = ProductReview.objects.filter(product=product, user=request.user).first()

    # Do'kon bo'yicha real statistikalar
    shop_product_count = Product.objects.active().filter(shop=product.shop).count()
    shop_rating_agg = ProductReview.objects.filter(
        product__shop=product.shop, is_approved=True
    ).aggregate(avg=Avg("rating"), count=Count("id"))
    shop_rating = round(float(shop_rating_agg["avg"]), 1) if shop_rating_agg["avg"] is not None else 0.0
    shop_review_count = int(shop_rating_agg["count"] or 0)

    # Qaytarish muddati (SiteSettings yoki CASHBACK_HOLD_DAYS dan olinadi)
    try:
        site_cfg = SiteSettings.get_solo()
        raw_days = (site_cfg.faq_return_days or "").strip()
        return_days = raw_days if raw_days.isdigit() else str(getattr(settings, "CASHBACK_HOLD_DAYS", 7))
    except Exception:
        return_days = str(getattr(settings, "CASHBACK_HOLD_DAYS", 7))

    related = (
        Product.objects.active()
        .for_region(current_region)
        .filter(category=product.category)
        .exclude(pk=product.pk)
        .select_related("shop", "category")
        .prefetch_related("images")[:8]
    )

    return render(
        request,
        "catalog/product_detail.html",
        {
            "product": product,
            "gallery_images": list(product.images.all()),
            "category_breadcrumbs": category_breadcrumbs,
            "color_variants": color_variants,
            "prices": product.prices(),
            "delivers_to_current_region": delivers,
            "delivery_rate": delivery_rate,
            "delivery_estimate": delivery_estimate,
            "order_count": order_count,
            "weekly_order_count": weekly_order_count,
            "reviews": reviews,
            "review_count": review_count,
            "avg_rating": avg_rating_val,
            "avg_rating_rounded": int(round(avg_rating_val)),
            "rating_breakdown": rating_breakdown,
            "review_photos": review_photos,
            "review_photo_count": len(review_photos),
            "review_photos_preview": review_photos[:8],
            "review_photos_extra": max(0, len(review_photos) - 8),
            "user_review": user_review,
            "shop_product_count": shop_product_count,
            "shop_rating": shop_rating,
            "shop_review_count": shop_review_count,
            "return_days": return_days,
            "spec_rows": product.parsed_characteristics,
            "related_products": related,
        },
    )


@login_required
@require_POST
def product_review_submit(request, slug):
    """Foydalanuvchi sharhini yaratadi yoki yangilaydi (ixtiyoriy 5 tagacha rasm bilan)."""
    product = get_object_or_404(Product.objects.active(), slug=slug)
    detail_url = reverse("catalog:product_detail", args=[product.slug]) + "#reviews"

    raw_rating = (request.POST.get("rating") or "").strip()
    if not raw_rating.isdigit() or not (1 <= int(raw_rating) <= 5):
        messages.error(request, _("Iltimos, 1 dan 5 gacha baho tanlang."))
        return redirect(detail_url)

    rating = int(raw_rating)
    pros = (request.POST.get("pros") or "").strip()[:300]
    cons = (request.POST.get("cons") or "").strip()[:300]
    comment = (request.POST.get("comment") or "").strip()[:2000]

    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    uploads = request.FILES.getlist("photos")[:5]
    for f in uploads:
        if f.size > 5 * 1024 * 1024:
            messages.error(request, _("Har bir sharh rasmi 5 MB dan katta bo'lmasligi kerak."))
            return redirect(detail_url)
        if getattr(f, "content_type", "") not in allowed_types:
            messages.error(request, _("Faqat rasm faylini (JPG, PNG, WEBP) yuklang."))
            return redirect(detail_url)

    review, created = ProductReview.objects.update_or_create(
        product=product,
        user=request.user,
        defaults={
            "rating": rating,
            "pros": pros,
            "cons": cons,
            "comment": comment,
            "is_approved": True,
        },
    )
    for f in uploads:
        ProductReviewImage.objects.create(review=review, image=f)

    if created:
        messages.success(request, _("Sharhingiz muvaffaqiyatli qo'shildi."))
    else:
        messages.success(request, _("Sharhingiz yangilandi."))
    return redirect(detail_url)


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

    msg = _("Sevimlilarga qo'shildi") if is_favorited else _("Sevimlilardan olib tashlandi")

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
    messages.info(request, _("Sevimlilar ro'yxati tozalandi."))
    return redirect("catalog:favorites_list")

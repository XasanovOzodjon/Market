from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST
from apps.cashback.services import get_balance, max_cashback_for_cart
from apps.catalog.models import Product
from apps.delivery.services import calculate_delivery_cost
from apps.shops.context_processors import get_current_region
from apps.shops.models import Region
from .cart import Cart
from .models import Order
from .services import create_order_from_cart


def cart_detail(request):
    cart = Cart(request)
    items = cart.items()
    current_region = get_current_region(request)
    delivery_cost, delivery_rate = calculate_delivery_cost(
        current_region, cart.total_weight()
    )
    return render(
        request,
        "orders/cart.html",
        {
            "cart": cart,
            "items": items,
            "shop": cart.shop(),
            "delivery_cost": delivery_cost,
            "delivery_rate": delivery_rate,
        },
    )


@require_POST
def cart_add(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    cart = Cart(request)
    qty = request.POST.get("qty", 1)
    try:
        cart.add(product, qty)
        messages.success(request, _("«%(name)s» savatga qo'shildi.") % {"name": product.name})
    except ValidationError as exc:
        messages.error(request, exc.message)

    if request.headers.get("HX-Request"):
        response = render(
            request,
            "orders/_cart_badge.html",
            {"cart_count": cart.count(), "cart_total": cart.total_price()},
        )
        # HTMX toast uchun event
        import json
        response["HX-Trigger"] = json.dumps({
            "showToast": {
                "message": _("«%(name)s» savatga qo'shildi") % {"name": product.name},
                "type": "success",
            }
        })
        return response
    return redirect(request.POST.get("next") or "orders:cart_detail")


@require_POST
def cart_update(request, product_id):
    cart = Cart(request)
    qty = request.POST.get("qty", 1)
    try:
        cart.update(product_id, qty)
    except ValidationError as exc:
        messages.error(request, exc.message)
    return redirect("orders:cart_detail")


@require_POST
def cart_remove(request, product_id):
    cart = Cart(request)
    cart.remove(product_id)
    messages.info(request, _("Tovar savatdan o'chirildi."))
    return redirect("orders:cart_detail")


@require_POST
def cart_clear(request):
    Cart(request).clear()
    messages.info(request, _("Savat tozalandi."))
    return redirect("orders:cart_detail")


@login_required
def checkout(request):
    cart = Cart(request)
    items = cart.items()
    if not items:
        messages.warning(request, _("Buyurtma berish uchun savatga tovar qo'shing."))
        return redirect("orders:cart_detail")

    shop = cart.shop()
    regions = Region.objects.all() if shop.delivers_everywhere else shop.regions.all()
    current_region = get_current_region(request)
    if current_region and not shop.delivers_to(current_region):
        current_region = regions.first()
    if current_region is None:
        current_region = regions.first()

    selected_region_id = request.POST.get("region") or request.GET.get("region")
    if selected_region_id:
        selected_region = Region.objects.filter(pk=selected_region_id).first()
        if selected_region:
            current_region = selected_region

    delivery_cost, delivery_rate = calculate_delivery_cost(
        current_region, cart.total_weight()
    )
    items_total = cart.total_price()
    cashback_balance = get_balance(request.user)
    max_cb = max_cashback_for_cart(request.user, items)

    if request.method == "POST":
        full_name = request.POST.get("full_name", "").strip()
        phone = request.POST.get("phone", "").strip()
        address = request.POST.get("address", "").strip()
        use_cashback = request.POST.get("use_cashback") == "1"
        cb_input = request.POST.get("cashback_amount", "").strip()
        region_id = request.POST.get("region")
        region = Region.objects.filter(pk=region_id).first() if region_id else current_region

        if not full_name or not phone or not address or not region:
            messages.error(request, _("Barcha manzil maydonlarini to'ldiring."))
        else:
            try:
                cb_val = Decimal(cb_input) if (use_cashback and cb_input) else None
                order = create_order_from_cart(
                    user=request.user,
                    cart=cart,
                    region=region,
                    full_name=full_name,
                    phone=phone,
                    address=address,
                    cashback_amount=cb_val,
                    use_max_cashback=use_cashback and not cb_input,
                )
                messages.success(
                    request,
                    _("Buyurtma #%(id)s yaratildi. Endi to'lovni amalga oshiring.") % {"id": order.pk},
                )
                return redirect("payments:start", order_id=order.pk)
            except (ValidationError, Exception) as exc:
                msg = getattr(exc, "message", str(exc))
                messages.error(request, msg)

    return render(
        request,
        "orders/checkout.html",
        {
            "shop": shop,
            "items": items,
            "regions": regions,
            "selected_region": current_region,
            "items_total": items_total,
            "delivery_cost": delivery_cost,
            "delivery_rate": delivery_rate,
            "cashback_balance": cashback_balance,
            "max_cashback": max_cb,
            "total_with_max_cb": items_total - max_cb + delivery_cost,
            "total_without_cb": items_total + delivery_cost,
        },
    )


@login_required
def order_list(request):
    tab = request.GET.get("tab", "active")
    if tab not in ("active", "all"):
        tab = "active"

    base_qs = (
        Order.objects.filter(user=request.user)
        .select_related("shop", "region")
        .prefetch_related("items__product")
    )
    active_statuses = (
        Order.Status.NEW,
        Order.Status.PAID,
        Order.Status.SHIPPED,
    )
    active_count = base_qs.filter(status__in=active_statuses).count()
    all_count = base_qs.count()
    orders = base_qs.filter(status__in=active_statuses) if tab == "active" else base_qs

    return render(
        request,
        "orders/order_list.html",
        {
            "orders": orders,
            "tab": tab,
            "active_count": active_count,
            "all_count": all_count,
        },
    )


@login_required
def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.select_related("shop", "region").prefetch_related("items__product", "payments"),
        pk=order_id,
        user=request.user,
    )
    return render(request, "orders/order_detail.html", {"order": order})

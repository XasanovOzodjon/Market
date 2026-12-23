from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from apps.cashback import services as cashback
from apps.delivery.services import calculate_delivery_cost
from apps.partners import services as partners
from apps.partners.models import PartnerEarning
from .models import Order, OrderItem


@transaction.atomic
def create_order_from_cart(
    user,
    cart,
    region,
    full_name: str,
    phone: str,
    address: str,
    cashback_amount=None,
    use_max_cashback: bool = False,
) -> Order:
    items = cart.items()
    if not items:
        raise ValidationError(_("Savat bo'sh."))
    shop = cart.shop()
    if not shop or not shop.is_active:
        raise ValidationError(_("Do'kon faol emas."))
    if not region or not shop.delivers_to(region):
        raise ValidationError(
            _("%(shop)s %(region)sga yetkazib bermaydi.")
            % {"shop": shop.name, "region": _(region.name) if region else _("tanlangan hudud")}
        )

    for entry in items:
        if entry["product"].stock < entry["qty"]:
            raise ValidationError(
                _("%(product)s omborda yetarli emas.") % {"product": entry["product"].name}
            )

    items_total = sum((entry["line_total"] for entry in items), Decimal("0"))
    total_weight = sum(entry["weight_grams"] for entry in items)
    delivery_cost, _delivery_meta = calculate_delivery_cost(region, total_weight)

    max_cb = cashback.max_cashback_for_cart(user, items)
    if use_max_cashback:
        cb_used = max_cb
    elif cashback_amount is not None:
        cb_used = min(max(Decimal(cashback_amount), Decimal("0")), max_cb)
    else:
        cb_used = Decimal("0")

    order = Order.objects.create(
        user=user,
        shop=shop,
        region=region,
        items_total=items_total,
        cashback_used=cb_used,
        delivery_cost=delivery_cost,
        total=items_total - cb_used + delivery_cost,
        full_name=full_name.strip(),
        phone=phone.strip(),
        address=address.strip(),
    )

    for entry in items:
        p = entry["product"]
        OrderItem.objects.create(
            order=order,
            product=p,
            qty=entry["qty"],
            price=p.sale_price,
            cost=p.cost_price + p.shipping_cost,
            cashback_percent=p.cashback_percent if p.is_cashback_package else Decimal("0"),
            partner_percent=p.partner_percent,
            is_cashback_package=p.is_cashback_package,
        )

    if cb_used > 0:
        cashback.spend_cashback(order, cb_used)

    cart.clear()
    return order


@transaction.atomic
def mark_paid(order: Order) -> Order:
    """To'lov tizimi tasdiqlaganda chaqiriladi. Idempotent."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.NEW:
        return order
    order.status = Order.Status.PAID
    order.paid_at = timezone.now()
    order.save(update_fields=["status", "paid_at"])

    for item in order.items.select_related("product"):
        p = item.product
        p.stock = max(0, p.stock - item.qty)
        p.save(update_fields=["stock"])

    cashback.register_earning_on_paid(order)
    partners.register_partner_earning(order)
    return order


@transaction.atomic
def mark_shipped(order: Order, tracking: str = "") -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status not in (Order.Status.PAID, Order.Status.SHIPPED):
        raise ValidationError(_("Faqat to'langan buyurtmani yuborilgan deb belgilash mumkin."))
    order.status = Order.Status.SHIPPED
    if tracking:
        order.bts_tracking = tracking.strip()
    order.save(update_fields=["status", "bts_tracking"])
    return order


@transaction.atomic
def mark_delivered(order: Order) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status == Order.Status.DELIVERED:
        return order
    if order.status not in (Order.Status.PAID, Order.Status.SHIPPED):
        raise ValidationError(_("Buyurtma avval to'langan yoki yuborilgan bo'lishi kerak."))
    now = timezone.now()
    hold_days = getattr(settings, "CASHBACK_HOLD_DAYS", 7)
    order.status = Order.Status.DELIVERED
    order.delivered_at = now
    order.return_deadline = now + timedelta(days=hold_days)
    order.save(update_fields=["status", "delivered_at", "return_deadline"])

    order.cashback_tx.filter(kind="earn", status="pending").update(
        available_at=order.return_deadline
    )
    PartnerEarning.objects.filter(order=order, status="pending").update(
        available_at=order.return_deadline
    )
    return order


@transaction.atomic
def mark_returned(order: Order) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status == Order.Status.RETURNED:
        return order
    was_stock_deducted = order.status in (
        Order.Status.PAID,
        Order.Status.SHIPPED,
        Order.Status.DELIVERED,
    )
    order.status = Order.Status.RETURNED
    order.save(update_fields=["status"])

    cashback.cancel_on_return(order)
    partners.cancel_partner_earning(order)

    if was_stock_deducted:
        for item in order.items.select_related("product"):
            p = item.product
            p.stock += item.qty
            p.save(update_fields=["stock"])
    return order


@transaction.atomic
def mark_cancelled(order: Order) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status == Order.Status.CANCELLED:
        return order
    was_stock_deducted = order.status in (
        Order.Status.PAID,
        Order.Status.SHIPPED,
        Order.Status.DELIVERED,
    )
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status"])

    cashback.cancel_on_return(order)
    partners.cancel_partner_earning(order)

    if was_stock_deducted:
        for item in order.items.select_related("product"):
            p = item.product
            p.stock += item.qty
            p.save(update_fields=["stock"])
    return order

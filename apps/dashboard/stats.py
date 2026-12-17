from decimal import Decimal
from django.contrib.auth import get_user_model
from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.utils import timezone
from apps.cashback.models import CashbackTransaction
from apps.catalog.models import Product
from apps.orders.models import Order, OrderItem
from apps.partners.models import PartnerEarning
from .models import AdSpend

User = get_user_model()


def sales_stats(date_from, date_to):
    items = OrderItem.objects.filter(
        order__status__in=[
            Order.Status.PAID,
            Order.Status.SHIPPED,
            Order.Status.DELIVERED,
        ],
        order__paid_at__date__range=(date_from, date_to),
    )
    revenue = Decimal(
        items.aggregate(s=Sum(F("price") * F("qty")))["s"] or 0
    )
    cost = Decimal(
        items.aggregate(s=Sum(F("cost") * F("qty")))["s"] or 0
    )
    cashback_expr = ExpressionWrapper(
        F("price") * F("qty") * F("cashback_percent") / Decimal("100"),
        output_field=DecimalField(max_digits=14, decimal_places=2),
    )
    partner_expr = ExpressionWrapper(
        F("price") * F("qty") * F("partner_percent") / Decimal("100"),
        output_field=DecimalField(max_digits=14, decimal_places=2),
    )
    cashback = Decimal(
        items.filter(is_cashback_package=True).aggregate(s=Sum(cashback_expr))["s"] or 0
    ).quantize(Decimal("1"))
    partner = Decimal(
        items.aggregate(s=Sum(partner_expr))["s"] or 0
    ).quantize(Decimal("1"))
    profit = revenue - cost - cashback - partner
    return {
        "revenue": revenue,
        "cost": cost,
        "cashback": cashback,
        "partner": partner,
        "profit": profit,
    }


def liability_stats():
    now = timezone.now()
    cb_pending = Decimal(
        CashbackTransaction.objects.filter(
            kind=CashbackTransaction.Kind.EARN,
            status=CashbackTransaction.Status.PENDING,
        ).aggregate(s=Sum("amount"))["s"]
        or 0
    )
    cb_earned_avail = Decimal(
        CashbackTransaction.objects.filter(
            kind=CashbackTransaction.Kind.EARN,
            status=CashbackTransaction.Status.AVAILABLE,
        )
        .exclude(expires_at__lt=now)
        .aggregate(s=Sum("amount"))["s"]
        or 0
    )
    cb_spent = Decimal(
        CashbackTransaction.objects.filter(
            kind=CashbackTransaction.Kind.SPEND,
            status=CashbackTransaction.Status.AVAILABLE,
        ).aggregate(s=Sum("amount"))["s"]
        or 0
    )
    partner_pending = Decimal(
        PartnerEarning.objects.filter(
            status=PartnerEarning.Status.PENDING
        ).aggregate(s=Sum("amount"))["s"]
        or 0
    )
    partner_available = Decimal(
        PartnerEarning.objects.filter(
            status=PartnerEarning.Status.AVAILABLE
        ).aggregate(s=Sum("amount"))["s"]
        or 0
    )
    return {
        "cashback_pending": cb_pending,
        "cashback_available": max(Decimal("0"), cb_earned_avail - cb_spent),
        "partner_pending": partner_pending,
        "partner_available": partner_available,
    }


def returns_stats(date_from, date_to):
    qs = Order.objects.filter(
        status=Order.Status.RETURNED,
        created_at__date__range=(date_from, date_to),
    )
    return {
        "count": qs.count(),
        "total": Decimal(qs.aggregate(s=Sum("items_total"))["s"] or 0),
    }


def low_stock_products(threshold: int = 5):
    return Product.objects.filter(is_active=True, stock__lte=threshold).select_related(
        "shop"
    ).order_by("stock")


def top_products(date_from, date_to, limit: int = 8):
    return (
        OrderItem.objects.filter(
            order__status__in=[
                Order.Status.PAID,
                Order.Status.SHIPPED,
                Order.Status.DELIVERED,
            ],
            order__paid_at__date__range=(date_from, date_to),
        )
        .values("product__id", "product__name", "product__slug")
        .annotate(
            total_qty=Sum("qty"),
            total_revenue=Sum(F("price") * F("qty")),
        )
        .order_by("-total_qty")[:limit]
    )


def ad_spend_stats(date_from, date_to):
    spend = Decimal(
        AdSpend.objects.filter(date__range=(date_from, date_to)).aggregate(
            s=Sum("amount")
        )["s"]
        or 0
    )
    new_customers = User.objects.filter(date_joined__date__range=(date_from, date_to)).count()
    cac = (spend / new_customers).quantize(Decimal("1")) if new_customers > 0 else Decimal("0")
    return {
        "spend": spend,
        "new_customers": new_customers,
        "cac": cac,
    }

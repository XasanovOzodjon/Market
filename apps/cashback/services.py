from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from .models import CashbackTransaction as Tx


def get_balance(user) -> Decimal:
    if not user or not getattr(user, "is_authenticated", True):
        return Decimal("0")
    now = timezone.now()
    earned = (
        Tx.objects.filter(
            user=user, kind=Tx.Kind.EARN, status=Tx.Status.AVAILABLE
        )
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gte=now))
        .aggregate(s=Sum("amount"))["s"]
        or 0
    )
    spent = (
        Tx.objects.filter(
            user=user, kind=Tx.Kind.SPEND, status=Tx.Status.AVAILABLE
        ).aggregate(s=Sum("amount"))["s"]
        or 0
    )
    return Decimal(earned) - Decimal(spent)


def get_pending_balance(user) -> Decimal:
    if not user or not getattr(user, "is_authenticated", True):
        return Decimal("0")
    pending = (
        Tx.objects.filter(
            user=user, kind=Tx.Kind.EARN, status=Tx.Status.PENDING
        ).aggregate(s=Sum("amount"))["s"]
        or 0
    )
    return Decimal(pending)


def max_cashback_for_cart(user, items) -> Decimal:
    """Faqat keshbek paketlari summasigacha (100%) ishlatiladi. Pochta puliga ishlatilmaydi."""
    package_total = Decimal("0")
    for item in items:
        if isinstance(item, dict):
            is_pkg = item.get("is_cashback_package", False)
            line_total = Decimal(item.get("line_total", 0))
        else:
            is_pkg = item.is_cashback_package
            line_total = Decimal(item.line_total)
        if is_pkg:
            package_total += line_total
    balance = get_balance(user)
    if balance <= 0 or package_total <= 0:
        return Decimal("0")
    return min(balance, package_total)


@transaction.atomic
def spend_cashback(order, amount):
    amount = Decimal(amount)
    if amount <= 0:
        return None
    return Tx.objects.create(
        user=order.user,
        order=order,
        kind=Tx.Kind.SPEND,
        status=Tx.Status.AVAILABLE,
        amount=amount,
    )


def referrer_id_is_self(order) -> bool:
    return order.user.referred_by_id == order.user_id


@transaction.atomic
def register_earning_on_paid(order):
    """Do'st paketni sotib olib, PUL TO'LAGANDAN keyin chaqiriladi.
    Keshbek 'kutilmoqda' holatida yoziladi, qaytarish muddati o'tgach ishlatiladigan bo'ladi."""
    referrer = order.user.referred_by
    if referrer is None:
        return None
    if referrer_id_is_self(order) and not getattr(settings, "ALLOW_SELF_REFERRAL", True):
        return None
    amount = sum(
        (Decimal(i.line_total) * Decimal(i.cashback_percent) / Decimal("100"))
        for i in order.items.all()
        if i.is_cashback_package
    )
    amount = Decimal(amount).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    if amount <= 0:
        return None
    now = timezone.now()
    tx, _ = Tx.objects.get_or_create(
        user=referrer,
        order=order,
        kind=Tx.Kind.EARN,
        defaults={
            "from_user": order.user,
            "status": Tx.Status.PENDING,
            "amount": amount,
            "available_at": order.return_deadline
            or now + timedelta(days=getattr(settings, "CASHBACK_HOLD_DAYS", 7)),
            "expires_at": now
            + timedelta(days=getattr(settings, "CASHBACK_EXPIRE_DAYS", 180)),
        },
    )
    return tx


@transaction.atomic
def cancel_on_return(order):
    """Tovar qaytarilsa: shu buyurtmadan tushgan keshbek bekor, shu buyurtmada ishlatilgani qaytariladi."""
    order.cashback_tx.filter(kind=Tx.Kind.EARN).exclude(
        status=Tx.Status.CANCELLED
    ).update(status=Tx.Status.CANCELLED)
    order.cashback_tx.filter(kind=Tx.Kind.SPEND).exclude(
        status=Tx.Status.CANCELLED
    ).update(status=Tx.Status.CANCELLED)


def release_pending():
    """Celery har kuni ishga tushiradi: muddati kelganlarni 'ishlatish mumkin' qiladi."""
    return (
        Tx.objects.filter(
            kind=Tx.Kind.EARN,
            status=Tx.Status.PENDING,
            available_at__lte=timezone.now(),
        )
        .exclude(order__status__in=["returned", "cancelled"])
        .update(status=Tx.Status.AVAILABLE)
    )

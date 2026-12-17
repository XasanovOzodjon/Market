from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from .models import Partner, PartnerEarning as E


@transaction.atomic
def register_partner_earning(order):
    """Ulangan odam NIMA sotib olsa ham (keshbek paketi bo'lishi shart emas) partnyor foizi.
    Faqat TOVAR narxidan, pochta puli hisobga kirmaydi."""
    partner = order.user.partner
    if not partner or partner.status != Partner.Status.APPROVED:
        return None
    amount = sum(
        Decimal(i.line_total) * Decimal(i.partner_percent) / Decimal("100")
        for i in order.items.all()
    )
    amount = Decimal(amount).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    if amount <= 0:
        return None
    now = timezone.now()
    available_at = order.return_deadline or (
        (order.paid_at or now) + timedelta(days=getattr(settings, "CASHBACK_HOLD_DAYS", 7))
    )
    earning, _ = E.objects.get_or_create(
        partner=partner,
        order=order,
        defaults={
            "amount": amount,
            "available_at": available_at,
        },
    )
    return earning


def cancel_partner_earning(order):
    E.objects.filter(order=order).exclude(status=E.Status.PAID).update(
        status=E.Status.CANCELLED
    )


def release_partner_earnings():
    return (
        E.objects.filter(
            status=E.Status.PENDING, available_at__lte=timezone.now()
        )
        .exclude(order__status__in=["returned", "cancelled"])
        .update(status=E.Status.AVAILABLE)
    )


@transaction.atomic
def mark_earnings_paid(queryset):
    now = timezone.now()
    return queryset.filter(status=E.Status.AVAILABLE).update(
        status=E.Status.PAID, paid_at=now
    )

from datetime import date, timedelta
from decimal import Decimal
from django.contrib import messages
from apps.backoffice.decorators import staff_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from apps.orders.models import Order
from apps.orders.services import mark_delivered, mark_returned, mark_shipped
from apps.partners.models import Partner, PartnerEarning
from apps.partners.services import mark_earnings_paid
from .models import AdSpend
from .stats import (
    ad_spend_stats,
    liability_stats,
    low_stock_products,
    returns_stats,
    sales_stats,
    top_products,
)


@staff_required("dashboard", "view")
def dashboard_home(request):
    today = timezone.localdate()
    default_from = today - timedelta(days=30)

    date_from_str = request.GET.get("date_from")
    date_to_str = request.GET.get("date_to")
    try:
        date_from = date.fromisoformat(date_from_str) if date_from_str else default_from
        date_to = date.fromisoformat(date_to_str) if date_to_str else today
    except ValueError:
        date_from, date_to = default_from, today

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_ad_spend":
            channel = request.POST.get("channel", "Telegram/Instagram").strip()
            amount = request.POST.get("amount", "0").strip()
            spend_date = request.POST.get("date") or str(today)
            note = request.POST.get("note", "").strip()
            try:
                AdSpend.objects.create(
                    date=date.fromisoformat(spend_date),
                    channel=channel,
                    amount=Decimal(amount),
                    note=note,
                )
                messages.success(request, _("Reklama xarajati qo'shildi."))
            except Exception as exc:
                messages.error(request, _("Xato: %(err)s") % {"err": exc})
            return redirect("dashboard:home")

        elif action == "ship_order":
            order = get_object_or_404(Order, pk=request.POST.get("order_id"))
            tracking = request.POST.get("bts_tracking", "")
            mark_shipped(order, tracking=tracking)
            messages.success(request, _("Buyurtma #%(id)s yuborildi.") % {"id": order.pk})
            return redirect("dashboard:home")

        elif action == "deliver_order":
            order = get_object_or_404(Order, pk=request.POST.get("order_id"))
            mark_delivered(order)
            messages.success(request, _("Buyurtma #%(id)s yetkazildi.") % {"id": order.pk})
            return redirect("dashboard:home")

        elif action == "return_order":
            order = get_object_or_404(Order, pk=request.POST.get("order_id"))
            mark_returned(order)
            messages.warning(request, _("Buyurtma #%(id)s qaytarildi.") % {"id": order.pk})
            return redirect("dashboard:home")

        elif action == "approve_partner":
            partner = get_object_or_404(Partner, pk=request.POST.get("partner_id"))
            partner.status = Partner.Status.APPROVED
            partner.save(update_fields=["status"])
            messages.success(request, _("Partnyor %(code)s tasdiqlandi.") % {"code": partner.code})
            return redirect("dashboard:home")

        elif action == "pay_partner_earnings":
            partner_id = request.POST.get("partner_id")
            qs = PartnerEarning.objects.filter(
                partner_id=partner_id, status=PartnerEarning.Status.AVAILABLE
            )
            count = mark_earnings_paid(qs)
            messages.success(request, _("%(count)s ta partnyor daromadi to'langan deb belgilandi.") % {"count": count})
            return redirect("dashboard:home")

    recent_orders = (
        Order.objects.select_related("user", "shop", "region")
        .order_by("-created_at")[:15]
    )
    pending_partners = Partner.objects.filter(status=Partner.Status.PENDING).select_related("user")
    ready_partner_payouts = (
        PartnerEarning.objects.filter(status=PartnerEarning.Status.AVAILABLE)
        .select_related("partner", "partner__user", "order")
        .order_by("partner")
    )

    return render(
        request,
        "dashboard/index.html",
        {
            "date_from": date_from,
            "date_to": date_to,
            "sales": sales_stats(date_from, date_to),
            "liabilities": liability_stats(),
            "returns": returns_stats(date_from, date_to),
            "ad_stats": ad_spend_stats(date_from, date_to),
            "low_stock": low_stock_products(),
            "top_products": top_products(date_from, date_to),
            "recent_orders": recent_orders,
            "pending_partners": pending_partners,
            "ready_partner_payouts": ready_partner_payouts,
            "ad_spends": AdSpend.objects.filter(date__range=(date_from, date_to))[:10],
        },
    )

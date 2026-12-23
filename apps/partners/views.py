from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from .models import Partner, PartnerEarning


@login_required
def partner_apply(request):
    existing = getattr(request.user, "partner_profile", None)
    if existing:
        return redirect("partners:cabinet")

    if request.method == "POST":
        about = request.POST.get("about", "").strip()
        card_number = request.POST.get("card_number", "").strip()
        if not about:
            messages.error(request, _("Iltimos, qanday tarqatishingiz haqida yozing."))
        else:
            Partner.objects.create(
                user=request.user,
                about=about,
                card_number=card_number,
            )
            messages.success(request, _("Partnyorlik arizangiz yuborildi. Admin ko'rib chiqadi."))
            return redirect("partners:cabinet")

    return render(
        request,
        "partners/apply.html",
        {"base_template": "partner_base.html" if getattr(request, "site_role", "public") == "partner" else "base.html"},
    )


@login_required
def partner_cabinet(request):
    partner = getattr(request.user, "partner_profile", None)
    if not partner:
        return redirect("partners:apply")

    if request.method == "POST" and "card_number" in request.POST:
        partner.card_number = request.POST.get("card_number", "").strip()
        partner.save(update_fields=["card_number"])
        messages.success(request, _("Karta raqami yangilandi."))
        return redirect("partners:cabinet")

    earnings = partner.earnings.select_related("order", "order__user")
    pending_sum = (
        earnings.filter(status=PartnerEarning.Status.PENDING).aggregate(s=Sum("amount"))["s"] or 0
    )
    available_sum = (
        earnings.filter(status=PartnerEarning.Status.AVAILABLE).aggregate(s=Sum("amount"))["s"] or 0
    )
    paid_sum = (
        earnings.filter(status=PartnerEarning.Status.PAID).aggregate(s=Sum("amount"))["s"] or 0
    )
    customers_count = partner.customers.count()
    partner_url = request.build_absolute_uri(
        reverse("partner_link", args=[partner.code])
    )

    return render(
        request,
        "partners/cabinet.html",
        {
            "partner": partner,
            "partner_url": partner_url,
            "earnings": earnings,
            "pending_sum": pending_sum,
            "available_sum": available_sum,
            "paid_sum": paid_sum,
            "customers_count": customers_count,
            "orders_count": earnings.exclude(status=PartnerEarning.Status.CANCELLED).count(),
            "base_template": "partner_base.html" if getattr(request, "site_role", "public") == "partner" else "base.html",
        },
    )

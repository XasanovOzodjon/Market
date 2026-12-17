from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from apps.shops.models import Region
from .models import normalize_phone
from .services import register_or_get_user, send_otp, verify_otp_and_login


def referral_redirect(request, code):
    request.session["referral_code"] = code.strip().upper()
    messages.info(request, f"Taklif kodi saqlandi: {request.session['referral_code']}")
    if request.user.is_authenticated:
        return redirect("catalog:home")
    return redirect("accounts:login")


def partner_redirect(request, code):
    request.session["partner_code"] = code.strip().upper()
    messages.info(request, f"Partnyor kodi saqlandi: {request.session['partner_code']}")
    if request.user.is_authenticated:
        return redirect("catalog:home")
    return redirect("accounts:login")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:cabinet")

    regions = Region.objects.order_by("name")
    step = request.session.get("otp_step", "phone")
    phone_value = request.session.get("otp_phone", "")
    debug_otp = None

    if request.method == "POST":
        action = request.POST.get("action", "send_otp")

        if action == "send_otp":
            phone = normalize_phone(request.POST.get("phone", ""))
            if not phone or len(phone) < 9:
                messages.error(request, "To'g'ri telefon raqam kiriting (masalan +998901234567).")
            else:
                try:
                    otp = send_otp(phone)
                    request.session["otp_phone"] = phone
                    request.session["otp_step"] = "verify"
                    step = "verify"
                    phone_value = phone
                    if settings.DEBUG:
                        debug_otp = otp.code
                    messages.success(request, f"{phone} raqamiga tasdiqlash kodi yuborildi.")
                except ValidationError as exc:
                    messages.error(request, exc.message)

        elif action == "verify_otp":
            phone = normalize_phone(request.POST.get("phone") or phone_value)
            code = request.POST.get("code", "")
            full_name = request.POST.get("full_name", "")
            region_id = request.POST.get("region")
            region = Region.objects.filter(pk=region_id).first() if region_id else None
            try:
                user, created = verify_otp_and_login(
                    request, phone=phone, code=code, full_name=full_name, region=region
                )
                request.session.pop("otp_step", None)
                request.session.pop("otp_phone", None)
                if user.region_id:
                    request.session["region_id"] = user.region_id
                messages.success(
                    request,
                    "Xush kelibsiz! Ro'yxatdan o'tish yakunlandi."
                    if created
                    else "Tizimga muvaffaqiyatli kirdingiz.",
                )
                next_url = request.GET.get("next") or request.POST.get("next") or "accounts:cabinet"
                return redirect(next_url)
            except ValidationError as exc:
                messages.error(request, exc.message)
                step = "verify"
                phone_value = phone

        elif action == "reset_phone":
            request.session.pop("otp_step", None)
            request.session.pop("otp_phone", None)
            step = "phone"
            phone_value = ""

        elif action == "password_login":
            phone = normalize_phone(request.POST.get("phone", ""))
            password = request.POST.get("password", "")
            user = authenticate(request, username=phone, password=password)
            if user is not None:
                login(request, user)
                return redirect(request.GET.get("next") or "accounts:cabinet")
            messages.error(request, "Telefon raqam yoki parol noto'g'ri.")

    return render(
        request,
        "accounts/login.html",
        {
            "step": step,
            "phone": phone_value,
            "regions": regions,
            "debug_otp": debug_otp,
            "ref_code": request.session.get("referral_code"),
            "partner_code": request.session.get("partner_code"),
        },
    )


def logout_view(request):
    logout(request)
    return redirect("catalog:home")


@login_required
def cabinet_view(request):
    if request.method == "POST":
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        region_id = request.POST.get("region")
        request.user.first_name = first_name
        request.user.last_name = last_name
        if region_id:
            region = Region.objects.filter(pk=region_id).first()
            request.user.region = region
            if region:
                request.session["region_id"] = region.pk
        request.user.save(update_fields=["first_name", "last_name", "region"])
        messages.success(request, "Profil ma'lumotlari saqlandi.")
        return redirect("accounts:cabinet")

    from apps.cashback.services import get_balance
    from apps.orders.models import Order

    recent_orders = Order.objects.filter(user=request.user).select_related("shop", "region").order_by("-created_at")[:5]
    return render(
        request,
        "accounts/cabinet.html",
        {
            "regions": Region.objects.order_by("name"),
            "cashback_balance": get_balance(request.user),
            "recent_orders": recent_orders,
        },
    )

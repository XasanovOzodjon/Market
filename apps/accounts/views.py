import time
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from apps.catalog.models import Product
from apps.core.models import SiteSettings
from apps.core.utils import get_client_ip
from apps.shops.context_processors import get_current_region
from apps.shops.models import Region
from .models import normalize_phone
from .services import (
    complete_registration,
    get_active_ip_block,
    get_resend_wait_seconds,
    send_otp,
    verify_otp_code,
)

User = get_user_model()
OTP_VERIFIED_TTL_SECONDS = 900  # 15 daqiqa


def _safe_next_url(request, fallback="accounts:cabinet"):
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return fallback


def _clear_otp_session(session):
    for key in ("otp_step", "otp_phone", "otp_verified_phone", "otp_verified_at"):
        session.pop(key, None)


def _get_verified_phone(session):
    phone = session.get("otp_verified_phone")
    verified_at = session.get("otp_verified_at")
    if not phone or not verified_at:
        return None
    if (time.time() - float(verified_at)) > OTP_VERIFIED_TTL_SECONDS:
        _clear_otp_session(session)
        return None
    return phone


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

    site_role = getattr(request, "site_role", "public")
    debug_otp = None
    first_name_val = ""
    last_name_val = ""
    next_url = request.GET.get("next") or request.POST.get("next") or ""

    # Sahifa yangilanganda (GET) kirish jarayoni bekor bo'lib, telefon kiritish bosqichiga qaytadi
    if request.method == "GET":
        _clear_otp_session(request.session)
        step = "phone"
        phone_value = ""
    else:
        step = request.session.get("otp_step", "phone")
        phone_value = request.session.get("otp_phone", "")

    # 3-bosqich muddatini tekshirish
    if step == "complete_profile":
        verified_phone = _get_verified_phone(request.session)
        if not verified_phone:
            step = "phone"
            phone_value = ""
        else:
            phone_value = verified_phone

    if request.method == "POST":
        action = request.POST.get("action", "send_otp")
        client_ip = get_client_ip(request)

        if action == "send_otp":
            phone = normalize_phone(request.POST.get("phone", ""))
            if not phone or len(phone) < 9:
                messages.error(request, "To'g'ri telefon raqam kiriting (masalan +998901234567).")
            else:
                try:
                    otp = send_otp(phone, ip=client_ip)
                    request.session["otp_phone"] = phone
                    request.session["otp_step"] = "verify"
                    request.session.pop("otp_verified_phone", None)
                    request.session.pop("otp_verified_at", None)
                    step = "verify"
                    phone_value = phone
                    if settings.DEBUG:
                        debug_otp = otp.code
                    messages.success(request, f"{phone} raqamiga tasdiqlash kodi yuborildi.")
                except ValidationError as exc:
                    messages.error(request, exc.message)

        elif action == "resend_otp":
            phone = normalize_phone(request.POST.get("phone") or phone_value)
            if not phone:
                step = "phone"
            else:
                try:
                    otp = send_otp(phone, ip=client_ip)
                    step = "verify"
                    phone_value = phone
                    if settings.DEBUG:
                        debug_otp = otp.code
                    messages.success(request, f"{phone} raqamiga yangi kod yuborildi.")
                except ValidationError as exc:
                    step = "verify"
                    phone_value = phone
                    messages.error(request, exc.message)

        elif action == "verify_otp":
            phone = normalize_phone(request.POST.get("phone") or phone_value)
            code = request.POST.get("code", "")
            try:
                verify_otp_code(phone, code, ip=client_ip)
            except ValidationError as exc:
                messages.error(request, exc.message)
                # Agar IP bloklangan bo'lsa, 1-bosqichga qaytaramiz
                if get_active_ip_block(client_ip):
                    _clear_otp_session(request.session)
                    step = "phone"
                    phone_value = ""
                else:
                    step = "verify"
                    phone_value = phone
            else:
                existing = User.objects.filter(phone=phone).first()
                if existing is not None:
                    if existing.is_staff or existing.is_superuser:
                        _clear_otp_session(request.session)
                        messages.error(request, "Bu telefon raqam bilan ushbu saytga kirish mumkin emas.")
                        step = "phone"
                        phone_value = ""
                    else:
                        login(request, existing, backend="apps.accounts.backends.CustomerAuthBackend")
                        request.session["_site_role"] = site_role
                        _clear_otp_session(request.session)
                        if existing.region_id:
                            request.session["region_id"] = existing.region_id
                        messages.success(request, "Tizimga muvaffaqiyatli kirdingiz.")
                        return redirect(_safe_next_url(request))
                else:
                    # Yangi foydalanuvchi: hali bazaga yozmaymiz, avval 3-bosqich (ism, familiya, GPS, rozilik)
                    request.session["otp_verified_phone"] = phone
                    request.session["otp_verified_at"] = time.time()
                    request.session["otp_step"] = "complete_profile"
                    step = "complete_profile"
                    phone_value = phone

        elif action == "complete_registration":
            verified_phone = _get_verified_phone(request.session)
            if not verified_phone:
                messages.error(request, "Tasdiqlash muddati tugagan. Qaytadan telefon raqamingizni kiriting.")
                step = "phone"
                phone_value = ""
            else:
                first_name_val = request.POST.get("first_name", "").strip()
                last_name_val = request.POST.get("last_name", "").strip()
                accept_terms = request.POST.get("accept_terms") in ("1", "on", "true", "yes")
                region_id = request.POST.get("region_id") or request.session.get("region_id")
                region = Region.objects.filter(pk=region_id).first() if region_id else None
                try:
                    user, _ = complete_registration(
                        request=request,
                        phone=verified_phone,
                        first_name=first_name_val,
                        last_name=last_name_val,
                        region=region,
                        accept_terms=accept_terms,
                    )
                except ValidationError as exc:
                    messages.error(request, exc.message)
                    step = "complete_profile"
                    phone_value = verified_phone
                else:
                    _clear_otp_session(request.session)
                    if user.region_id:
                        request.session["region_id"] = user.region_id
                    messages.success(request, "Xush kelibsiz! Ro'yxatdan o'tish muvaffaqiyatli yakunlandi.")
                    return redirect(_safe_next_url(request))

        elif action == "reset_phone":
            _clear_otp_session(request.session)
            step = "phone"
            phone_value = ""

    # Kompyuter ko'rinishi uchun reklama tovarlar (admin paneldan tanlanganlari ustuvor)
    site_cfg = SiteSettings.get_solo()
    featured_products = []
    if site_role != "partner":
        selected_qs = (
            site_cfg.auth_featured_products.active()
            .select_related("shop", "category")
            .prefetch_related("images")
            .order_by("-is_cashback_package", "-created_at")
        )
        featured_products = list(selected_qs[:6])
        if not featured_products:
            featured_products = list(
                Product.objects.active()
                .select_related("shop", "category")
                .prefetch_related("images")
                .order_by("-is_cashback_package", "-created_at")[:6]
            )

    detected_region = get_current_region(request)

    return render(
        request,
        "accounts/login.html",
        {
            "step": step,
            "phone": phone_value,
            "first_name": first_name_val,
            "last_name": last_name_val,
            "next_url": next_url,
            "debug_otp": debug_otp,
            "detected_region": detected_region,
            "featured_products": featured_products,
            "site_settings": site_cfg,
            "ref_code": request.session.get("referral_code"),
            "partner_code": request.session.get("partner_code"),
            "site_role": site_role,
            "resend_wait_seconds": get_resend_wait_seconds(phone_value) if (step == "verify" and phone_value) else 0,
        },
    )


def logout_view(request):
    site_role = getattr(request, "site_role", "public")
    logout(request)
    if site_role == "partner":
        return redirect("partner_login")
    return redirect("catalog:home")


def privacy_view(request):
    return render(
        request,
        "accounts/legal_placeholder.html",
        {
            "doc_title": "Shaxsiy ma'lumotlarni qayta ishlash siyosati",
            "doc_code": "privacy",
        },
    )


def offer_view(request):
    return render(
        request,
        "accounts/legal_placeholder.html",
        {
            "doc_title": "Ommaviy oferta (Foydalanish shartlari)",
            "doc_code": "offer",
        },
    )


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

    recent_orders = (
        Order.objects.filter(user=request.user)
        .select_related("shop", "region")
        .order_by("-created_at")[:5]
    )
    return render(
        request,
        "accounts/cabinet.html",
        {
            "regions": Region.objects.order_by("name"),
            "cashback_balance": get_balance(request.user),
            "recent_orders": recent_orders,
        },
    )

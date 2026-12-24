import time
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from apps.catalog.models import Product
from apps.core.models import SiteSettings
from apps.core.utils import get_client_ip
from apps.shops.context_processors import get_current_region
from apps.shops.models import Region
from .models import normalize_phone
from .services import (
    calculate_age,
    complete_registration,
    get_active_ip_block,
    get_min_registration_age,
    get_resend_wait_seconds,
    send_otp,
    validate_registration_birth_date,
    verify_otp_code,
)

User = get_user_model()
OTP_VERIFIED_TTL_SECONDS = 900  # 15 daqiqa


def _safe_next_url(request, fallback="catalog:home"):
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if candidate and url_has_allowed_host_and_scheme(
        url=candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return candidate
    return fallback


def _clear_otp_session(session):
    for key in ("otp_step", "otp_phone", "otp_verified_phone", "otp_verified_at", "otp_birth_date"):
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
    messages.info(request, _("Taklif kodi saqlandi: %(code)s") % {"code": request.session["referral_code"]})
    if request.user.is_authenticated:
        return redirect("catalog:home")
    return redirect("accounts:login")


def partner_redirect(request, code):
    request.session["partner_code"] = code.strip().upper()
    messages.info(request, _("Partnyor kodi saqlandi: %(code)s") % {"code": request.session["partner_code"]})
    if request.user.is_authenticated:
        return redirect("catalog:home")
    return redirect("accounts:login")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("catalog:home")

    site_role = getattr(request, "site_role", "public")
    debug_otp = None
    first_name_val = ""
    last_name_val = ""
    birth_date_val = request.session.get("otp_birth_date", "")
    min_age = get_min_registration_age()
    next_url = request.GET.get("next") or request.POST.get("next") or ""

    # Sahifa yangilanganda (GET) kirish jarayoni bekor bo'lib, telefon kiritish bosqichiga qaytadi
    if request.method == "GET":
        _clear_otp_session(request.session)
        step = "phone"
        phone_value = ""
        birth_date_val = ""
    else:
        step = request.session.get("otp_step", "phone")
        phone_value = request.session.get("otp_phone", "")

    # 3-bosqich (yosh tekshiruvi) va 4-bosqich (profil) muddatini tekshirish
    if step in ("age_check", "complete_profile"):
        verified_phone = _get_verified_phone(request.session)
        if not verified_phone:
            step = "phone"
            phone_value = ""
            birth_date_val = ""
        else:
            phone_value = verified_phone

    if request.method == "POST":
        action = request.POST.get("action", "send_otp")
        client_ip = get_client_ip(request)

        if action == "send_otp":
            phone = normalize_phone(request.POST.get("phone", ""))
            if not phone or len(phone) < 9:
                messages.error(request, _("To'g'ri telefon raqam kiriting (masalan +998901234567)."))
            else:
                try:
                    otp = send_otp(phone, ip=client_ip)
                    request.session["otp_phone"] = phone
                    request.session["otp_step"] = "verify"
                    request.session.pop("otp_verified_phone", None)
                    request.session.pop("otp_verified_at", None)
                    request.session.pop("otp_birth_date", None)
                    step = "verify"
                    phone_value = phone
                    if settings.DEBUG:
                        debug_otp = otp.code
                    messages.success(request, _("%(phone)s raqamiga tasdiqlash kodi yuborildi.") % {"phone": phone})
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
                    messages.success(request, _("%(phone)s raqamiga yangi kod yuborildi.") % {"phone": phone})
                except ValidationError as exc:
                    step = "verify"
                    phone_value = phone
                    messages.error(request, exc.message)

        elif action == "verify_otp":
            from django.utils import timezone
            from .models import PhoneOTP

            phone = normalize_phone(request.POST.get("phone") or phone_value)
            code = request.POST.get("code", "")
            try:
                verify_otp_code(phone, code, ip=client_ip)
            except ValidationError as exc:
                messages.error(request, exc.message)
                has_active_otp = PhoneOTP.objects.filter(
                    phone=phone,
                    is_used=False,
                    expires_at__gt=timezone.now(),
                ).exists()
                # IP bloklangan bo'lsa yoki kod eskirgan/ishlatilgan/topilmagan bo'lsa,
                # jarayon bekor qilinib 1-bosqichga (telefon kiritish) qaytariladi.
                if get_active_ip_block(client_ip) or not has_active_otp:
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
                        messages.error(request, _("Bu telefon raqam bilan ushbu saytga kirish mumkin emas."))
                        step = "phone"
                        phone_value = ""
                    else:
                        login(request, existing, backend="apps.accounts.backends.CustomerAuthBackend")
                        request.session["_site_role"] = site_role
                        _clear_otp_session(request.session)
                        if existing.region_id:
                            request.session["region_id"] = existing.region_id
                        messages.success(request, _("Tizimga muvaffaqiyatli kirdingiz."))
                        return redirect(_safe_next_url(request))
                else:
                    # Yangi foydalanuvchi: avval 3-bosqich (yosh chegarasi tekshiruvi, faqat birinchi marta)
                    request.session["otp_verified_phone"] = phone
                    request.session["otp_verified_at"] = time.time()
                    request.session.pop("otp_birth_date", None)
                    request.session["otp_step"] = "age_check"
                    step = "age_check"
                    phone_value = phone

        elif action == "verify_age":
            verified_phone = _get_verified_phone(request.session)
            if not verified_phone:
                messages.error(request, _("Tasdiqlash muddati tugagan. Qaytadan telefon raqamingizni kiriting."))
                step = "phone"
                phone_value = ""
            else:
                birth_date_val = request.POST.get("birth_date", "").strip()
                try:
                    birth_date_obj = validate_registration_birth_date(birth_date_val)
                except ValidationError as exc:
                    messages.error(request, exc.message)
                    # Yosh chegarasidan kichik bo'lsa ro'yxatdan o'tish bloklanadi va 1-bosqichga qaytariladi
                    from datetime import date as _date
                    from django.utils import timezone as _tz

                    is_underage = False
                    try:
                        parsed = _date.fromisoformat(birth_date_val)
                        is_underage = (
                            parsed <= _tz.localdate()
                            and parsed.year >= _tz.localdate().year - 120
                            and calculate_age(parsed, today=_tz.localdate()) < min_age
                        )
                    except ValueError:
                        is_underage = False

                    if is_underage:
                        _clear_otp_session(request.session)
                        step = "phone"
                        phone_value = ""
                        birth_date_val = ""
                    else:
                        step = "age_check"
                        phone_value = verified_phone
                else:
                    request.session["otp_birth_date"] = birth_date_obj.isoformat()
                    request.session["otp_step"] = "complete_profile"
                    step = "complete_profile"
                    phone_value = verified_phone
                    birth_date_val = birth_date_obj.isoformat()

        elif action == "complete_registration":
            verified_phone = _get_verified_phone(request.session)
            saved_birth_date = request.session.get("otp_birth_date") or ""
            if not verified_phone:
                messages.error(request, _("Tasdiqlash muddati tugagan. Qaytadan telefon raqamingizni kiriting."))
                step = "phone"
                phone_value = ""
            elif not saved_birth_date:
                # 3-bosqich (yosh tekshiruvi) bajarilmasdan 4-bosqichga to'g'ridan-to'g'ri o'tishga ruxsat yo'q
                messages.error(request, _("Avval tug'ilgan sanangizni kiriting."))
                request.session["otp_step"] = "age_check"
                step = "age_check"
                phone_value = verified_phone
            else:
                first_name_val = request.POST.get("first_name", "").strip()
                last_name_val = request.POST.get("last_name", "").strip()
                accept_terms = request.POST.get("accept_terms") in ("1", "on", "true", "yes")
                region_id = request.POST.get("region_id") or request.session.get("region_id")
                region = Region.objects.filter(pk=region_id).first() if region_id else None
                try:
                    user, _created = complete_registration(
                        request=request,
                        phone=verified_phone,
                        first_name=first_name_val,
                        last_name=last_name_val,
                        birth_date=saved_birth_date,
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

    from django.utils import timezone as _tz

    return render(
        request,
        "accounts/login.html",
        {
            "step": step,
            "phone": phone_value,
            "first_name": first_name_val,
            "last_name": last_name_val,
            "birth_date": birth_date_val,
            "min_age": min_age,
            "today_iso": _tz.localdate().isoformat(),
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
            "doc_title": _("Shaxsiy ma'lumotlarni qayta ishlash siyosati"),
            "doc_code": "privacy",
        },
    )


def offer_view(request):
    return render(
        request,
        "accounts/legal_placeholder.html",
        {
            "doc_title": _("Ommaviy oferta (Foydalanish shartlari)"),
            "doc_code": "offer",
        },
    )


@login_required
def cabinet_view(request):
    from datetime import date
    from django.core.validators import validate_email
    from apps.cashback.services import get_balance
    from apps.orders.models import Order

    is_editing = request.GET.get("edit") == "1"
    form_values = None

    if request.method == "POST":
        first_name = request.POST.get("first_name", "").strip()[:150]
        last_name = request.POST.get("last_name", "").strip()[:150]
        email = request.POST.get("email", "").strip()
        passport_series = request.POST.get("passport_series", "").strip().upper()[:20]
        birth_date_raw = request.POST.get("birth_date", "").strip()
        gender = request.POST.get("gender", "").strip()
        address = request.POST.get("address", "").strip()[:255]
        work_address = request.POST.get("work_address", "").strip()[:255]
        region_id = request.POST.get("region", "").strip()

        errors = []

        if email:
            try:
                validate_email(email)
            except ValidationError:
                errors.append(_("Email manzil noto'g'ri kiritilgan."))

        birth_date_obj = None
        if birth_date_raw:
            try:
                birth_date_obj = date.fromisoformat(birth_date_raw)
                if birth_date_obj > date.today():
                    errors.append(_("Tug'ilgan kun kelajakda bo'lishi mumkin emas."))
            except ValueError:
                errors.append(_("Tug'ilgan kun formati noto'g'ri."))

        allowed_genders = {
            "",
            request.user.GENDER_MALE,
            request.user.GENDER_FEMALE,
        }
        if gender not in allowed_genders:
            errors.append(_("Jins qiymati noto'g'ri."))

        avatar_file = request.FILES.get("avatar")
        if avatar_file:
            if avatar_file.size > 5 * 1024 * 1024:
                errors.append(_("Profil rasmi 5 MB dan katta bo'lmasligi kerak."))
            else:
                try:
                    from PIL import Image

                    img = Image.open(avatar_file)
                    img.verify()
                    avatar_file.seek(0)
                except Exception:
                    errors.append(_("Faqat rasm faylini (JPG, PNG, WEBP) yuklang."))

        if errors:
            for err in errors:
                messages.error(request, err)
            is_editing = True
            form_values = {
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "passport_series": passport_series,
                "birth_date": birth_date_raw,
                "gender": gender,
                "address": address,
                "work_address": work_address,
                "region_id": region_id,
            }
        else:
            request.user.first_name = first_name
            request.user.last_name = last_name
            request.user.email = email
            request.user.passport_series = passport_series
            request.user.birth_date = birth_date_obj
            request.user.gender = gender
            request.user.address = address
            request.user.work_address = work_address

            update_fields = [
                "first_name",
                "last_name",
                "email",
                "passport_series",
                "birth_date",
                "gender",
                "address",
                "work_address",
            ]

            if "region" in request.POST:
                if region_id:
                    region = Region.objects.filter(pk=region_id).first()
                    request.user.region = region
                    if region:
                        request.session["region_id"] = region.pk
                else:
                    request.user.region = None
                update_fields.append("region")

            if avatar_file:
                request.user.avatar = avatar_file
                update_fields.append("avatar")

            request.user.save(update_fields=update_fields)
            messages.success(request, _("Profil ma'lumotlari saqlandi."))
            return redirect("accounts:cabinet")

    orders_qs = Order.objects.filter(user=request.user).select_related("shop", "region")
    orders_count = orders_qs.count()
    recent_orders = orders_qs.order_by("-created_at")[:5]

    if form_values is None:
        form_values = {
            "first_name": request.user.first_name,
            "last_name": request.user.last_name,
            "email": request.user.email,
            "passport_series": request.user.passport_series,
            "birth_date": request.user.birth_date.isoformat() if request.user.birth_date else "",
            "gender": request.user.gender,
            "address": request.user.address,
            "work_address": request.user.work_address,
            "region_id": str(request.user.region_id) if request.user.region_id else "",
        }

    return render(
        request,
        "accounts/cabinet.html",
        {
            "regions": Region.objects.order_by("name"),
            "cashback_balance": get_balance(request.user),
            "orders_count": orders_count,
            "recent_orders": recent_orders,
            "is_editing": is_editing,
            "form_values": form_values,
        },
    )

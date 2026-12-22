import time
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, logout
from django.contrib.auth import login as auth_login
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import redirect, render
from apps.accounts.models import normalize_phone
from apps.catalog.models import Product
from apps.core.models import SiteSettings
from apps.core.utils import get_client_ip
from .decorators import staff_required
from .models import AuditLog, Role, StaffProfile
from .services import (
    MODULES,
    clear_failed_login_attempts,
    ensure_default_roles,
    get_or_create_staff_profile,
    is_login_rate_limited,
    log_audit,
    record_login_attempt,
    user_has_perm,
)
from .totp import build_otpauth_uri, generate_totp_secret, verify_totp_code

User = get_user_model()
PREAUTH_TTL_SECONDS = 300


def _get_preauth_user(request):
    uid = request.session.get("admin_preauth_user_id")
    started = request.session.get("admin_preauth_at")
    if not uid:
        return None
    if started and (time.time() - float(started)) > PREAUTH_TTL_SECONDS:
        request.session.pop("admin_preauth_user_id", None)
        request.session.pop("admin_preauth_at", None)
        return None
    user = User.objects.filter(pk=uid, is_active=True).first()
    if not user or not (user.is_staff or user.is_superuser):
        return None
    return user


def _complete_admin_login(request, user, profile: StaffProfile, verified_2fa: bool):
    auth_login(request, user, backend="apps.accounts.backends.StaffAuthBackend")
    request.session.pop("admin_preauth_user_id", None)
    request.session.pop("admin_preauth_at", None)
    request.session.pop("admin_totp_setup_secret", None)
    request.session["_site_role"] = "admin"
    request.session["admin_2fa_verified"] = bool(verified_2fa)
    request.session.set_expiry(getattr(settings, "ADMIN_SESSION_MAX_AGE", 8 * 3600))

    profile.last_login_ip = get_client_ip(request)
    profile.save(update_fields=["last_login_ip"])
    log_audit(request, actor=user, action="login_success", object_type="user", object_id=user.pk, object_repr=user.phone)


def admin_login(request):
    if (
        request.user.is_authenticated
        and (request.user.is_staff or request.user.is_superuser)
        and request.session.get("_site_role") == "admin"
    ):
        return redirect("backoffice:home")

    ip = get_client_ip(request)

    if request.method == "POST":
        phone = normalize_phone(request.POST.get("phone", ""))
        password = request.POST.get("password", "")

        if is_login_rate_limited(phone, ip, kind="password"):
            log_audit(
                request,
                action="login_rate_limited",
                object_type="user",
                object_repr=phone,
            )
            messages.error(request, "Juda ko'p noto'g'ri urinish. 15 daqiqadan keyin qayta urinib ko'ring.")
            return render(request, "backoffice/login.html", {"phone": phone}, status=429)

        user = authenticate(request, username=phone, password=password)
        if user is None:
            record_login_attempt(phone, ip, succeeded=False, kind="password")
            log_audit(
                request,
                action="login_failed",
                object_type="user",
                object_repr=phone,
            )
            messages.error(request, "Telefon raqam yoki parol noto'g'ri.")
            return render(request, "backoffice/login.html", {"phone": phone}, status=401)

        clear_failed_login_attempts(phone, ip, kind="password")
        record_login_attempt(phone, ip, succeeded=True, kind="password")
        profile = get_or_create_staff_profile(user)

        if not getattr(settings, "ADMIN_REQUIRE_2FA", True):
            _complete_admin_login(request, user, profile, verified_2fa=False)
            return redirect("backoffice:home")

        request.session["admin_preauth_user_id"] = user.pk
        request.session["admin_preauth_at"] = time.time()

        if profile.totp_enabled and profile.totp_secret:
            return redirect("backoffice:2fa_verify")
        return redirect("backoffice:2fa_setup")

    return render(request, "backoffice/login.html")


def admin_2fa_setup(request):
    user = _get_preauth_user(request)
    if user is None and request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser):
        user = request.user
    if user is None:
        return redirect("backoffice:login")

    profile = get_or_create_staff_profile(user)
    if profile.totp_enabled and profile.totp_secret:
        return redirect("backoffice:2fa_verify")

    secret = request.session.get("admin_totp_setup_secret")
    if not secret:
        secret = generate_totp_secret()
        request.session["admin_totp_setup_secret"] = secret

    otpauth_uri = build_otpauth_uri(secret, user.phone, issuer="KeshbekMarket Admin")

    if request.method == "POST":
        code = request.POST.get("code", "").strip()
        if not verify_totp_code(secret, code):
            record_login_attempt(user.phone, get_client_ip(request), succeeded=False, kind="2fa")
            messages.error(request, "2FA kodi noto'g'ri. Authenticator ilovasidagi 6 raqamli kodni kiriting.")
            return render(
                request,
                "backoffice/2fa_setup.html",
                {"secret": secret, "otpauth_uri": otpauth_uri, "user_phone": user.phone},
                status=400,
            )

        profile.totp_secret = secret
        profile.totp_enabled = True
        profile.save(update_fields=["totp_secret", "totp_enabled"])
        log_audit(request, actor=user, action="2fa_enabled", object_type="staff_profile", object_id=profile.pk, object_repr=user.phone)
        _complete_admin_login(request, user, profile, verified_2fa=True)
        messages.success(request, "2FA muvaffaqiyatli yoqildi!")
        return redirect("backoffice:home")

    return render(
        request,
        "backoffice/2fa_setup.html",
        {"secret": secret, "otpauth_uri": otpauth_uri, "user_phone": user.phone},
    )


def admin_2fa_verify(request):
    user = _get_preauth_user(request)
    if user is None:
        return redirect("backoffice:login")

    profile = get_or_create_staff_profile(user)
    if not profile.totp_enabled or not profile.totp_secret:
        return redirect("backoffice:2fa_setup")

    ip = get_client_ip(request)
    if request.method == "POST":
        if is_login_rate_limited(user.phone, ip, kind="2fa"):
            log_audit(request, actor=user, action="2fa_rate_limited", object_type="user", object_id=user.pk, object_repr=user.phone)
            messages.error(request, "Juda ko'p noto'g'ri 2FA urinish. 15 daqiqa kuting.")
            return render(request, "backoffice/2fa_verify.html", {"user_phone": user.phone}, status=429)

        code = request.POST.get("code", "").strip()
        if not verify_totp_code(profile.totp_secret, code):
            record_login_attempt(user.phone, ip, succeeded=False, kind="2fa")
            log_audit(request, actor=user, action="2fa_failed", object_type="user", object_id=user.pk, object_repr=user.phone)
            messages.error(request, "2FA kodi noto'g'ri.")
            return render(request, "backoffice/2fa_verify.html", {"user_phone": user.phone}, status=401)

        clear_failed_login_attempts(user.phone, ip, kind="2fa")
        record_login_attempt(user.phone, ip, succeeded=True, kind="2fa")
        _complete_admin_login(request, user, profile, verified_2fa=True)
        return redirect("backoffice:home")

    return render(request, "backoffice/2fa_verify.html", {"user_phone": user.phone})


def admin_logout(request):
    if request.user.is_authenticated:
        log_audit(request, actor=request.user, action="logout", object_type="user", object_id=request.user.pk, object_repr=request.user.phone)
    logout(request)
    return redirect("backoffice:login")


@staff_required("dashboard", "view")
def backoffice_home(request):
    ensure_default_roles()
    profile = get_or_create_staff_profile(request.user)
    recent_audits = AuditLog.objects.select_related("actor")[:8] if user_has_perm(request.user, "audit", "view") else []
    return render(
        request,
        "backoffice/home.html",
        {
            "profile": profile,
            "role": profile.role,
            "roles_count": Role.objects.count(),
            "staff_count": User.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).count(),
            "audit_count": AuditLog.objects.count(),
            "recent_audits": recent_audits,
            "can_view_audit": user_has_perm(request.user, "audit", "view"),
            "can_view_staff": user_has_perm(request.user, "staff", "view"),
        },
    )


@staff_required("audit", "view")
def audit_log_list(request):
    qs = AuditLog.objects.select_related("actor").all()
    q = request.GET.get("q", "").strip()
    action = request.GET.get("action", "").strip()
    if q:
        qs = qs.filter(
            Q(actor_phone__icontains=q)
            | Q(object_repr__icontains=q)
            | Q(object_type__icontains=q)
            | Q(ip__icontains=q)
        )
    if action:
        qs = qs.filter(action=action)

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))
    actions = AuditLog.objects.values_list("action", flat=True).distinct().order_by("action")

    return render(
        request,
        "backoffice/audit_list.html",
        {
            "page_obj": page_obj,
            "q": q,
            "selected_action": action,
            "actions": actions,
        },
    )


@staff_required("staff", "view")
def role_list(request):
    ensure_default_roles()
    roles = Role.objects.all()
    staff_members = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).select_related(
        "staff_profile", "staff_profile__role"
    )
    return render(
        request,
        "backoffice/roles.html",
        {
            "roles": roles,
            "modules": MODULES,
            "staff_members": staff_members,
        },
    )


@staff_required("settings", "view")
def site_settings_edit(request):
    cfg = SiteSettings.get_solo()
    can_edit = user_has_perm(request.user, "settings", "edit")

    if request.method == "POST":
        if not can_edit:
            return render(
                request,
                "backoffice/403.html",
                {"module": "settings", "action": "edit"},
                status=403,
            )

        old_values = {
            "site_tagline": cfg.site_tagline,
            "auth_trust_items": cfg.auth_trust_items,
            "security_tooltip_title": cfg.security_tooltip_title,
            "security_tooltip_text": cfg.security_tooltip_text,
            "auth_featured_products": list(cfg.auth_featured_products.values_list("id", flat=True)),
        }

        cfg.site_tagline = request.POST.get("site_tagline", "").strip() or cfg.site_tagline
        cfg.auth_trust_items = request.POST.get("auth_trust_items", "").strip()
        cfg.security_tooltip_title = (
            request.POST.get("security_tooltip_title", "").strip() or "Himoyalangan ulanish"
        )
        cfg.security_tooltip_text = request.POST.get("security_tooltip_text", "").strip()
        cfg.company_name = request.POST.get("company_name", "").strip()
        cfg.support_telegram = request.POST.get("support_telegram", "").strip()
        cfg.support_phone = request.POST.get("support_phone", "").strip()
        cfg.support_hours = request.POST.get("support_hours", "").strip()
        cfg.faq_return_days = request.POST.get("faq_return_days", "").strip()
        cfg.save()

        selected_ids = []
        for raw_id in request.POST.getlist("featured_products"):
            if str(raw_id).isdigit():
                selected_ids.append(int(raw_id))
        products_qs = Product.objects.filter(id__in=selected_ids)
        cfg.auth_featured_products.set(products_qs)

        new_ids = list(cfg.auth_featured_products.values_list("id", flat=True))
        changes = {}
        for field in ("site_tagline", "auth_trust_items", "security_tooltip_title", "security_tooltip_text"):
            new_val = getattr(cfg, field)
            if old_values[field] != new_val:
                changes[field] = {"old": old_values[field], "new": new_val}
        if sorted(old_values["auth_featured_products"]) != sorted(new_ids):
            changes["auth_featured_products"] = {
                "old": old_values["auth_featured_products"],
                "new": new_ids,
            }

        log_audit(
            request,
            action="update_site_settings",
            object_type="site_settings",
            object_id=cfg.pk,
            object_repr="Sayt sozlamalari",
            changes=changes,
        )
        messages.success(request, "Sayt sozlamalari saqlandi.")
        return redirect("backoffice:settings")

    all_products = (
        Product.objects.filter(is_active=True)
        .select_related("shop", "category")
        .prefetch_related("images")
        .order_by("-is_cashback_package", "name")
    )
    selected_ids = set(cfg.auth_featured_products.values_list("id", flat=True))
    return render(
        request,
        "backoffice/settings.html",
        {
            "cfg": cfg,
            "all_products": all_products,
            "selected_ids": selected_ids,
            "can_edit": can_edit,
        },
    )

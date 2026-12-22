from functools import wraps
from django.conf import settings
from django.shortcuts import redirect, render
from .services import get_or_create_staff_profile, user_has_perm


def staff_required(module: str | None = None, action: str = "view"):
    """adm. domenidagi barcha boshqaruv paneli sahifalari uchun himoya."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("backoffice:login")
            if not (request.user.is_staff or request.user.is_superuser):
                return redirect("backoffice:login")
            if request.session.get("_site_role") != "admin":
                return redirect("backoffice:login")

            require_2fa = getattr(settings, "ADMIN_REQUIRE_2FA", True)
            if require_2fa:
                profile = get_or_create_staff_profile(request.user)
                if not profile.totp_enabled:
                    # Saytda 2FA ulash taqiqlangan — faqat terminal orqali (createsuperuser / setup_admin_2fa)
                    return redirect("backoffice:login")
                if not request.session.get("admin_2fa_verified"):
                    request.session["admin_preauth_user_id"] = request.user.pk
                    return redirect("backoffice:2fa_verify")

            if module and not user_has_perm(request.user, module, action):
                return render(
                    request,
                    "backoffice/403.html",
                    {"module": module, "action": action},
                    status=403,
                )
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator

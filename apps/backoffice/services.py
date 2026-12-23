from datetime import timedelta
from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from apps.core.utils import get_client_ip
from .models import AuditLog, LoginAttempt, Role, StaffProfile

MODULES = [
    ("dashboard", _("Bosh sahifa")),
    ("products", _("Tovarlar")),
    ("categories", _("Kategoriyalar")),
    ("shops", _("Do'konlar va hududlar")),
    ("orders", _("Buyurtmalar")),
    ("delivery", _("Yetkazib berish")),
    ("customers", _("Mijozlar")),
    ("cashback", _("Keshbek")),
    ("partners", _("Partnyorlar")),
    ("payments", _("To'lovlar")),
    ("legal", _("Huquqiy hujjatlar")),
    ("settings", _("Sozlamalar")),
    ("content", _("Kontent")),
    ("faq", _("Yordam markazi (FAQ)")),
    ("staff", _("Xodimlar va rollar")),
    ("audit", _("Audit jurnali")),
    ("reports", _("Hisobotlar")),
]

DEFAULT_ROLES = [
    {
        "code": "superadmin",
        "name": "Superadmin",
        "description": "Barcha bo'limlarga to'liq ruxsat, xodimlar va sozlamalar boshqaruvi.",
        "permissions": {"*": ["*"]},
    },
    {
        "code": "manager",
        "name": "Menejer",
        "description": "Tovar, do'kon, buyurtma, mijoz va hisobotlar.",
        "permissions": {
            "dashboard": ["view"],
            "products": ["view", "create", "edit", "delete", "export"],
            "categories": ["view", "create", "edit", "delete"],
            "shops": ["view", "create", "edit"],
            "orders": ["view", "edit", "export"],
            "delivery": ["view", "edit"],
            "customers": ["view", "edit", "export"],
            "faq": ["view", "create", "edit"],
            "reports": ["view", "export"],
        },
    },
    {
        "code": "operator",
        "name": "Operator",
        "description": "Buyurtma va mijozlar bilan ishlash, treking kiritish, qaytarishni ko'rib chiqish.",
        "permissions": {
            "dashboard": ["view"],
            "orders": ["view", "edit"],
            "delivery": ["view"],
            "customers": ["view"],
            "faq": ["view"],
        },
    },
    {
        "code": "accountant",
        "name": "Buxgalter",
        "description": "To'lovlar, keshbek va partnyor hisobi, partnyorga to'lov, hisobotlar va eksport.",
        "permissions": {
            "dashboard": ["view"],
            "orders": ["view", "export"],
            "payments": ["view", "edit", "export"],
            "cashback": ["view", "edit", "export"],
            "partners": ["view", "edit", "export"],
            "reports": ["view", "export"],
        },
    },
    {
        "code": "content_manager",
        "name": "Kontent menejer",
        "description": "Katalog, bannerlar va huquqiy hujjat qoralamalari (e'lon qilish faqat superadmin).",
        "permissions": {
            "dashboard": ["view"],
            "products": ["view", "create", "edit"],
            "categories": ["view", "create", "edit"],
            "content": ["view", "create", "edit", "delete"],
            "legal": ["view", "create", "edit"],
            "faq": ["view", "create", "edit", "publish", "delete"],
        },
    },
]


def ensure_default_roles() -> None:
    for entry in DEFAULT_ROLES:
        role, created = Role.objects.get_or_create(
            code=entry["code"],
            defaults={
                "name": entry["name"],
                "description": entry["description"],
                "is_system": True,
                "permissions": entry["permissions"],
            },
        )
        # Mavjud tizim rollariga yangi qo'shilgan modullar (masalan: faq) yetishmasa to'ldiramiz
        if not created and role.is_system and role.code != "superadmin":
            perms = dict(role.permissions or {})
            updated = False
            for mod_key, mod_actions in entry["permissions"].items():
                if mod_key not in perms:
                    perms[mod_key] = mod_actions
                    updated = True
            if updated:
                role.permissions = perms
                role.save(update_fields=["permissions"])


def get_or_create_staff_profile(user) -> StaffProfile:
    profile, _ = StaffProfile.objects.get_or_create(user=user)
    if user.is_superuser and profile.role_id is None:
        ensure_default_roles()
        super_role = Role.objects.filter(code="superadmin").first()
        if super_role:
            profile.role = super_role
            profile.save(update_fields=["role"])
    return profile


def user_has_perm(user, module: str, action: str = "view") -> bool:
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    if not user.is_staff:
        return False
    profile = StaffProfile.objects.select_related("role").filter(user=user).first()
    if not profile or not profile.role:
        return False
    return profile.role.has_perm(module, action)


def log_audit(
    request=None,
    *,
    actor=None,
    action: str,
    object_type: str = "",
    object_id="",
    object_repr: str = "",
    changes: dict | None = None,
    ip: str | None = None,
    user_agent: str = "",
) -> AuditLog:
    if actor is None and request is not None and getattr(request, "user", None) and request.user.is_authenticated:
        actor = request.user
    if ip is None and request is not None:
        ip = get_client_ip(request)
    if not user_agent and request is not None:
        user_agent = (request.META.get("HTTP_USER_AGENT", "") or "")[:300]
    return AuditLog.objects.create(
        actor=actor,
        actor_phone=getattr(actor, "phone", "") if actor else "",
        action=action,
        object_type=object_type,
        object_id=str(object_id) if object_id not in (None, "") else "",
        object_repr=(object_repr or "")[:255],
        changes=changes or {},
        ip=ip,
        user_agent=user_agent,
    )


def is_login_rate_limited(phone: str, ip: str | None, kind: str = "password") -> bool:
    max_attempts = getattr(settings, "ADMIN_LOGIN_MAX_ATTEMPTS", 5)
    window_minutes = getattr(settings, "ADMIN_LOGIN_WINDOW_MINUTES", 15)
    cutoff = timezone.now() - timedelta(minutes=window_minutes)
    q = Q(created_at__gte=cutoff, succeeded=False, kind=kind)
    cond = Q(phone=phone) if phone else Q()
    if ip:
        cond = cond | Q(ip=ip) if phone else Q(ip=ip)
    return LoginAttempt.objects.filter(q & cond).count() >= max_attempts


def record_login_attempt(phone: str, ip: str | None, succeeded: bool, kind: str = "password") -> LoginAttempt:
    return LoginAttempt.objects.create(phone=phone or "", ip=ip, succeeded=succeeded, kind=kind)


def clear_failed_login_attempts(phone: str, ip: str | None, kind: str = "password") -> None:
    cutoff = timezone.now() - timedelta(minutes=getattr(settings, "ADMIN_LOGIN_WINDOW_MINUTES", 15))
    cond = Q(phone=phone) if phone else Q()
    if ip:
        cond = cond | Q(ip=ip) if phone else Q(ip=ip)
    LoginAttempt.objects.filter(created_at__gte=cutoff, succeeded=False, kind=kind).filter(cond).delete()

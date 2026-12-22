from django.conf import settings
from django.contrib.auth import logout
from django.http import HttpResponseForbidden
from .utils import get_client_ip, is_ip_allowed, strip_port

SITE_URLCONF_MAP = {
    "public": "config.urls_public",
    "admin": "config.urls_admin",
    "partner": "config.urls_partner",
}


def resolve_site_role(host: str) -> str:
    hostname = strip_port(host)
    admin_hosts = {strip_port(h) for h in getattr(settings, "ADMIN_HOSTS", ())}
    partner_hosts = {strip_port(h) for h in getattr(settings, "PARTNER_HOSTS", ())}

    if hostname in admin_hosts:
        return "admin"
    if hostname in partner_hosts:
        return "partner"
    return "public"


class DomainRoutingMiddleware:
    """Domen bo'yicha 3 ta alohida URLConf va sayt rolini tanlaydi:
    - keshbekmarket.uz -> public
    - adm.keshbekmarket.uz -> admin
    - partner.keshbekmarket.uz -> partner
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        role = resolve_site_role(request.get_host())
        request.site_role = role
        request.urlconf = SITE_URLCONF_MAP[role]
        return self.get_response(request)


class SiteIsolationMiddleware:
    """Domenlar o'rtasida sessiya va huquqlarni qat'iy ajratadi:
    - adm. domenida IP allowlist tekshiriladi va faqat xodim sessiyasiga ruxsat beriladi.
    - public/partner domenlarida xodim sessiyasi va xodim huquqlari bloklanadi.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        role = getattr(request, "site_role", "public")

        if role == "admin":
            allowed_ips = getattr(settings, "ADMIN_ALLOWED_IPS", [])
            client_ip = get_client_ip(request)
            if not is_ip_allowed(client_ip, allowed_ips):
                return HttpResponseForbidden("Bu IP manzildan admin panelga kirish taqiqlangan.")

            if request.user.is_authenticated:
                sess_role = request.session.get("_site_role")
                is_staff = request.user.is_staff or request.user.is_superuser
                if not is_staff or sess_role != "admin":
                    logout(request)
        else:
            if request.user.is_authenticated:
                sess_role = request.session.get("_site_role")
                is_staff = request.user.is_staff or request.user.is_superuser
                if is_staff or (sess_role is not None and sess_role != role):
                    logout(request)

        return self.get_response(request)

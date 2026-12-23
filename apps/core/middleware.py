import re
from django.conf import settings
from django.contrib.auth import logout
from django.http import HttpResponseForbidden
from django.utils import translation
from django.utils.cache import patch_vary_headers
from .utils import get_client_ip, is_ip_allowed, strip_port

_LANG_PREFIX_RE = re.compile(r"^/(uz|ru|en)(?:/|$)")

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


class SiteLocaleMiddleware:
    """3 tilli (uz/ru/en) interfeysni boshqaradi.
    Tartib: URL prefiksi -> django_language cookie -> standart LANGUAGE_CODE ('uz').
    Brauzer Accept-Language sarlavhasi birinchi tashrifda 'uz' ni bosib ketmasligi uchun
    faqat aniq tanlangan til yoki URL prefiksi ustun olinadi.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.supported = {code for code, _ in getattr(settings, "LANGUAGES", [("uz", "O'zbekcha")])}

    def _resolve_language(self, request) -> str:
        match = _LANG_PREFIX_RE.match(request.path_info or "")
        if match and match.group(1) in self.supported:
            return match.group(1)

        cookie_name = getattr(settings, "LANGUAGE_COOKIE_NAME", "django_language")
        cookie_lang = request.COOKIES.get(cookie_name)
        if cookie_lang and cookie_lang in self.supported and translation.check_for_language(cookie_lang):
            return cookie_lang

        return getattr(settings, "LANGUAGE_CODE", "uz")

    def __call__(self, request):
        lang = self._resolve_language(request)
        translation.activate(lang)
        request.LANGUAGE_CODE = translation.get_language()
        response = self.get_response(request)
        patch_vary_headers(response, ("Cookie",))
        if "Content-Language" not in response:
            response["Content-Language"] = lang
        return response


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
                return HttpResponseForbidden(
                    translation.gettext("Bu IP manzildan admin panelga kirish taqiqlangan.")
                )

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


class SiteLocaleMiddleware:
    """3 tilli (uz/ru/en) interfeysni boshqaradi.
    Tartib: URL prefiksi -> django_language cookie -> standart LANGUAGE_CODE ('uz').
    Brauzer Accept-Language sarlavhasi birinchi tashrifda 'uz' ni bosib ketmasligi uchun
    faqat aniq tanlangan til yoki URL prefiksi ustun olinadi.
    """

    def __init__(self, get_response):
        self.get_response = get_response
        self.supported = {code for code, _ in getattr(settings, "LANGUAGES", [("uz", "O'zbekcha")])}

    def _resolve_language(self, request) -> str:
        match = _LANG_PREFIX_RE.match(request.path_info or "")
        if match and match.group(1) in self.supported:
            return match.group(1)

        cookie_name = getattr(settings, "LANGUAGE_COOKIE_NAME", "django_language")
        cookie_lang = request.COOKIES.get(cookie_name)
        if cookie_lang and cookie_lang in self.supported and translation.check_for_language(cookie_lang):
            return cookie_lang

        return getattr(settings, "LANGUAGE_CODE", "uz")

    def __call__(self, request):
        lang = self._resolve_language(request)
        translation.activate(lang)
        request.LANGUAGE_CODE = translation.get_language()
        response = self.get_response(request)
        patch_vary_headers(response, ("Cookie",))
        if "Content-Language" not in response:
            response["Content-Language"] = lang
        return response

import re
from .models import SiteSettings

_LANG_PREFIX_RE = re.compile(r"^/(?:uz|ru|en)(?=/|$)")


def site_settings_context(request):
    """Barcha shablonlarda `site_settings` va til almashtirish URL ini taqdim etadi."""
    try:
        obj = SiteSettings.get_solo()
    except Exception:
        obj = None

    # /ru/faq kabi prefiksli sahifadan til almashtirilganda /faq/ ga yo'naltiriladi
    full_path = request.get_full_path()
    if _LANG_PREFIX_RE.match(request.path_info or ""):
        stripped = _LANG_PREFIX_RE.sub("", request.path_info, count=1) or "/"
        if not stripped.endswith("/"):
            stripped += "/"
        query = request.META.get("QUERY_STRING", "")
        next_url = f"{stripped}?{query}" if query else stripped
    else:
        next_url = full_path

    return {
        "site_settings": obj,
        "i18n_next_url": next_url,
    }

from .models import SiteSettings


def site_settings_context(request):
    """Barcha shablonlarda `site_settings` obyektini taqdim etadi."""
    try:
        obj = SiteSettings.get_solo()
    except Exception:
        obj = None
    return {"site_settings": obj}

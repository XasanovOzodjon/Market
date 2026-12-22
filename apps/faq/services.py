import re

from django.conf import settings
from django.db import DatabaseError

VARIABLE_RE = re.compile(r"{{\s*([a-zA-Z0-9_]+)\s*}}")

VARIABLE_DEFAULTS = {
    "return_days": "",
    "cashback_percent": lambda: getattr(settings, "DEFAULT_CASHBACK_PERCENT", "10"),
    "cashback_hold_days": lambda: getattr(settings, "CASHBACK_HOLD_DAYS", ""),
    "cashback_expire_months": lambda: int(getattr(settings, "CASHBACK_EXPIRE_DAYS", 180)) // 30,
    "partner_percent": lambda: getattr(settings, "DEFAULT_PARTNER_PERCENT", "7"),
    "support_telegram": "",
    "support_phone": "",
    "support_hours": "",
    "company_name": "",
    "site_name": lambda: getattr(settings, "SITE_NAME", "KeshbekMarket"),
}

SITE_SETTING_ATTRIBUTES = {
    "return_days": "faq_return_days",
    "cashback_percent": "faq_cashback_percent",
    "cashback_hold_days": "faq_cashback_hold_days",
    "cashback_expire_months": "faq_cashback_expire_months",
    "partner_percent": "faq_partner_percent",
    "support_telegram": "support_telegram",
    "support_phone": "support_phone",
    "support_hours": "support_hours",
    "company_name": "company_name",
    "site_name": "site_name",
}


def get_faq_variables() -> dict[str, str]:
    """Return the FAQ whitelist, preferring the singleton site settings when available."""
    values = {
        name: str(value() if callable(value) else value)
        for name, value in VARIABLE_DEFAULTS.items()
    }
    try:
        from apps.core.models import SiteSettings

        cfg = SiteSettings.objects.filter(pk=1).first()
    except (DatabaseError, ImportError, RuntimeError):
        cfg = None
    if cfg:
        for variable, attribute in SITE_SETTING_ATTRIBUTES.items():
            value = getattr(cfg, attribute, None)
            if value not in (None, ""):
                values[variable] = str(value)
    return values


def render_faq_variables(text: str, values: dict[str, str] | None = None) -> tuple[str, set[str]]:
    """Replace known placeholders and blank unknown ones, returning their names for warnings."""
    values = values if values is not None else get_faq_variables()
    unknown: set[str] = set()

    def replace(match):
        key = match.group(1)
        if key not in VARIABLE_DEFAULTS:
            unknown.add(key)
            return ""
        return str(values.get(key, ""))

    return VARIABLE_RE.sub(replace, text), unknown

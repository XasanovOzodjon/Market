import re

from django.conf import settings
from django.db import DatabaseError
from django.db.models import Case, IntegerField, Q, Value, When
from django.utils.html import escape
from django.utils.safestring import mark_safe

VARIABLE_RE = re.compile(r"{{\s*([a-zA-Z0-9_]+)\s*}}")
BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
CODE_RE = re.compile(r"`([^`]+)`")

# Faqat ruxsat etilgan (whitelist) FAQ o'zgaruvchilari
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
    """FAQ o'zgaruvchilarini qaytaradi; avval SiteSettings dan oladi."""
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
    """Ruxsat etilgan o'zgaruvchilarni almashtiradi, noma'lumlarini ogohlantirish uchun yig'adi."""
    values = values if values is not None else get_faq_variables()
    unknown: set[str] = set()

    def replace(match):
        key = match.group(1)
        if key not in VARIABLE_DEFAULTS:
            unknown.add(key)
            return ""
        return str(values.get(key, ""))

    return VARIABLE_RE.sub(replace, text), unknown


def _format_inline_safe(escaped_text: str) -> str:
    """Escape qilingan matnda faqat xavfsiz **qalin** va `kod` formatlarini qo'llaydi."""
    text = CODE_RE.sub(
        r'<code class="px-1.5 py-0.5 rounded bg-slate-100 text-violet-700 text-[0.9em] font-mono">\1</code>',
        escaped_text,
    )
    text = BOLD_RE.sub(r'<strong class="font-semibold text-slate-900">\1</strong>', text)
    return text


def render_faq_answer(text: str, values: dict[str, str] | None = None) -> tuple[str, set[str]]:
    """XSS ga qarshi himoyalangan holda o'zgaruvchilar va oddiy formatlashni HTML ga o'giradi."""
    substituted, unknown = render_faq_variables(text or "", values)
    lines = substituted.replace("\r\n", "\n").split("\n")

    html_parts: list[str] = []
    list_buffer: list[str] = []
    para_buffer: list[str] = []

    def flush_list():
        if list_buffer:
            items_html = "".join(f"<li>{item}</li>" for item in list_buffer)
            html_parts.append(f'<ul class="list-disc pl-5 space-y-1 text-slate-700">{items_html}</ul>')
            list_buffer.clear()

    def flush_para():
        if para_buffer:
            joined = "<br />".join(para_buffer)
            html_parts.append(f'<p class="leading-relaxed text-slate-700">{joined}</p>')
            para_buffer.clear()

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            flush_list()
            flush_para()
            continue
        if stripped.startswith(("- ", "• ")):
            flush_para()
            list_buffer.append(_format_inline_safe(escape(stripped[2:].strip())))
        else:
            flush_list()
            para_buffer.append(_format_inline_safe(escape(stripped)))

    flush_list()
    flush_para()

    return mark_safe("\n".join(html_parts)), unknown


def search_faq_items(queryset, query: str):
    """Ko'p so'zli qidiruv: savol sarlavhasiga mos kelganlarni yuqoriga chiqaradi."""
    cleaned = (query or "").strip()
    if not cleaned:
        return queryset

    tokens = [t for t in cleaned.split() if len(t) >= 2] or [cleaned]
    for token in tokens:
        queryset = queryset.filter(
            Q(question_uz__icontains=token)
            | Q(answer_uz__icontains=token)
            | Q(question_ru__icontains=token)
            | Q(answer_ru__icontains=token)
            | Q(question_en__icontains=token)
            | Q(answer_en__icontains=token)
            | Q(category__title_uz__icontains=token)
            | Q(category__title_ru__icontains=token)
            | Q(category__title_en__icontains=token)
            | Q(slug__icontains=token)
        )

    # Sarlavha mosligi va qadalgan savollar birinchi chiqadi
    return queryset.annotate(
        title_match=Case(
            When(question_uz__icontains=cleaned, then=Value(0)),
            When(question_ru__icontains=cleaned, then=Value(0)),
            When(question_en__icontains=cleaned, then=Value(0)),
            default=Value(1),
            output_field=IntegerField(),
        )
    ).order_by("title_match", "-is_pinned", "order", "question_uz")


def log_faq_search(query: str, results_count: int) -> None:
    """Qidiruv tarixini saqlaydi (analitika va javobsiz savollarni topish uchun)."""
    from .models import FaqSearchLog

    cleaned = (query or "").strip()[:200]
    if len(cleaned) < 2:
        return
    FaqSearchLog.objects.create(query=cleaned.lower(), results_count=max(0, int(results_count)))


def public_faq_queryset(audience_mode: str = "customer"):
    """Mijozlar saytida faqat e'lon qilingan va faqat mijozlarga oid savollar ko'rinadi."""
    from .models import Audience, FaqItem

    qs = FaqItem.objects.filter(
        status=FaqItem.Status.PUBLISHED,
        category__is_active=True,
    ).select_related("category")

    if audience_mode == "partner":
        return qs.filter(audience__in=[Audience.PARTNER, Audience.BOTH])
    # Public mijozlar saytida hamkorlik/partnyorlik savollari ko'rinmaydi
    return qs.filter(audience=Audience.CUSTOMER).exclude(category__slug="partnyorlik-dasturi")

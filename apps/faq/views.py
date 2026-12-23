from django.db import IntegrityError, transaction
from django.db.models import F
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import translation
from django.views.decorators.http import require_POST

from .models import Audience, FaqCategory, FaqFeedback, FaqItem
from .services import (
    get_faq_variables,
    log_faq_search,
    public_faq_queryset,
    render_faq_answer,
    search_faq_items,
)


def _audience_mode(request) -> str:
    return "partner" if getattr(request, "site_role", "public") == "partner" else "customer"


def _active_lang(explicit: str | None = None) -> str:
    """Faol tilni qaytaradi (URL prefiksi berilgan bo'lsa o'shani, aks holda sayt tili)."""
    if explicit in ("uz", "ru", "en"):
        return explicit
    current = (translation.get_language() or "uz").split("-")[0]
    return current if current in ("uz", "ru", "en") else "uz"


def _localized_category_title(cat: FaqCategory, lang: str) -> str:
    if lang == "ru" and cat.title_ru:
        return cat.title_ru
    if lang == "en" and cat.title_en:
        return cat.title_en
    return cat.title_uz


def _decorate_item(item: FaqItem, values: dict[str, str], lang: str | None = None):
    """Savolga tayyor (XSS dan tozalangan) HTML javob va til maydonlarini biriktiradi."""
    lang = _active_lang(lang)
    if lang == "ru" and item.question_ru:
        raw_q = item.question_ru
    elif lang == "en" and item.question_en:
        raw_q = item.question_en
    else:
        raw_q = item.question_uz

    if lang == "ru" and item.answer_ru:
        raw_a = item.answer_ru
    elif lang == "en" and item.answer_en:
        raw_a = item.answer_en
    else:
        raw_a = item.answer_uz

    rendered_html, _ = render_faq_answer(raw_a, values)
    item.display_question = raw_q
    item.display_category_title = _localized_category_title(item.category, lang)
    item.rendered_answer = rendered_html
    return item


def _ensure_session_key(request) -> str:
    if not request.session.session_key:
        request.session.save()
    return request.session.session_key


def _voted_item_ids(request) -> dict[int, bool]:
    """Joriy foydalanuvchi sessiyasi bo'yicha ovoz berilgan savollar xaritasi."""
    if not request.session.session_key:
        return {}
    return dict(
        FaqFeedback.objects.filter(session_key=request.session.session_key).values_list(
            "item_id", "is_helpful"
        )
    )


def faq_home(request, language: str | None = None):
    """Asosiy Yordam markazi sahifasi — faqat real bazadagi e'lon qilingan savollar."""
    if language is not None and language not in ("uz", "ru", "en"):
        raise Http404
    active_lang = _active_lang(language)
    if language is not None:
        translation.activate(active_lang)
        request.LANGUAGE_CODE = active_lang

    audience = _audience_mode(request)
    base_qs = public_faq_queryset(audience)
    query = request.GET.get("q", "").strip()
    values = get_faq_variables()
    voted_map = _voted_item_ids(request)

    # Kategoriyalar va ularning e'lon qilingan savollari
    cat_qs = FaqCategory.objects.filter(is_active=True)
    if audience == "partner":
        cat_qs = cat_qs.filter(audience__in=[Audience.PARTNER, Audience.BOTH])
    else:
        cat_qs = cat_qs.filter(audience=Audience.CUSTOMER).exclude(slug="partnyorlik-dasturi")

    categories_data = []
    for cat in cat_qs.order_by("order", "title_uz"):
        items = list(base_qs.filter(category=cat).order_by("-is_pinned", "order", "question_uz"))
        if not items:
            continue
        for item in items:
            _decorate_item(item, values, lang=active_lang)
            item.user_vote = voted_map.get(item.pk)
        categories_data.append(
            {
                "category": cat,
                "title": _localized_category_title(cat, active_lang),
                "items": items,
            }
        )

    pinned_items = [
        _decorate_item(i, values, lang=active_lang)
        for i in base_qs.filter(is_pinned=True).order_by("order", "-view_count")[:6]
    ]
    for item in pinned_items:
        item.user_vote = voted_map.get(item.pk)

    search_results = None
    if query:
        matched = list(search_faq_items(base_qs, query)[:30])
        log_faq_search(query, len(matched))
        for item in matched:
            _decorate_item(item, values, lang=active_lang)
            item.user_vote = voted_map.get(item.pk)
        search_results = matched

    return render(
        request,
        "faq/home.html",
        {
            "language": active_lang,
            "query": query,
            "categories_data": categories_data,
            "pinned_items": pinned_items,
            "search_results": search_results,
            "faq_vars": values,
            "total_published": base_qs.count(),
        },
    )


def faq_search(request):
    """HTMX jonli qidiruv endpointi."""
    audience = _audience_mode(request)
    query = request.GET.get("q", "").strip()
    lang = _active_lang(request.GET.get("lang"))
    values = get_faq_variables()
    voted_map = _voted_item_ids(request)

    results = []
    if query:
        matched = list(search_faq_items(public_faq_queryset(audience), query)[:20])
        log_faq_search(query, len(matched))
        for item in matched:
            _decorate_item(item, values, lang=lang)
            item.user_vote = voted_map.get(item.pk)
        results = matched

    return render(
        request,
        "faq/_search_results.html",
        {"query": query, "results": results, "language": lang},
    )


def faq_category(request, category_slug: str):
    """Bitta bo'limdagi barcha e'lon qilingan savollar."""
    audience = _audience_mode(request)
    active_lang = _active_lang()
    category = get_object_or_404(FaqCategory, slug=category_slug, is_active=True)
    if audience == "customer" and (category.audience == Audience.PARTNER or category.slug == "partnyorlik-dasturi"):
        raise Http404

    values = get_faq_variables()
    voted_map = _voted_item_ids(request)
    items = list(public_faq_queryset(audience).filter(category=category).order_by("-is_pinned", "order", "question_uz"))
    for item in items:
        _decorate_item(item, values, lang=active_lang)
        item.user_vote = voted_map.get(item.pk)

    all_categories = list(FaqCategory.objects.filter(is_active=True).order_by("order", "title_uz"))
    if audience == "partner":
        all_categories = [c for c in all_categories if c.audience in (Audience.PARTNER, Audience.BOTH)]
    else:
        all_categories = [
            c for c in all_categories if c.audience == Audience.CUSTOMER and c.slug != "partnyorlik-dasturi"
        ]
    for c in all_categories:
        c.display_title = _localized_category_title(c, active_lang)
    category.display_title = _localized_category_title(category, active_lang)

    return render(
        request,
        "faq/category.html",
        {
            "language": active_lang,
            "category": category,
            "items": items,
            "all_categories": all_categories,
            "faq_vars": values,
        },
    )


def faq_detail(request, category_slug: str, item_slug: str):
    """Bitta savol sahifasi: ko'rishlar sonini oshiradi, bog'liq savollar va SEO schema."""
    audience = _audience_mode(request)
    active_lang = _active_lang()
    item = get_object_or_404(
        public_faq_queryset(audience),
        category__slug=category_slug,
        slug=item_slug,
    )

    # Bir sessiyada bitta savolni ketma-ket refresh qilganda view_count ni sun'iy oshirmaymiz
    viewed = request.session.get("faq_viewed_ids", [])
    if item.pk not in viewed:
        FaqItem.objects.filter(pk=item.pk).update(view_count=F("view_count") + 1)
        item.view_count += 1
        request.session["faq_viewed_ids"] = (viewed + [item.pk])[-50:]

    values = get_faq_variables()
    _decorate_item(item, values, lang=active_lang)
    voted_map = _voted_item_ids(request)
    item.user_vote = voted_map.get(item.pk)

    related_qs = item.related.filter(status=FaqItem.Status.PUBLISHED, category__is_active=True)
    if audience == "customer":
        related_qs = related_qs.filter(audience=Audience.CUSTOMER).exclude(category__slug="partnyorlik-dasturi")
    related_items = list(related_qs.select_related("category")[:5])
    if not related_items:
        related_items = list(
            public_faq_queryset(audience).filter(category=item.category).exclude(pk=item.pk)[:4]
        )
    for rel in related_items:
        _decorate_item(rel, values, lang=active_lang)

    return render(
        request,
        "faq/detail.html",
        {
            "language": active_lang,
            "item": item,
            "related_items": related_items,
            "faq_vars": values,
        },
    )


@require_POST
def faq_feedback(request, item_id: int):
    """Foydalilik ovozini qabul qiladi (Ha/Yo'q + ixtiyoriy izoh)."""
    item = get_object_or_404(FaqItem, pk=item_id, status=FaqItem.Status.PUBLISHED)
    is_helpful = request.POST.get("is_helpful") in ("1", "true", "yes")
    comment = (request.POST.get("comment", "") or "").strip()[:500]
    session_key = _ensure_session_key(request)

    with transaction.atomic():
        existing = FaqFeedback.objects.filter(item=item, session_key=session_key).first()
        if existing:
            # Agar avval ovoz bergan bo'lsa, izohini yangilab qo'yamiz (dublikat ovoz yo'q)
            if comment and not existing.comment:
                existing.comment = comment
                existing.save(update_fields=["comment"])
            already_voted = True
        else:
            try:
                FaqFeedback.objects.create(
                    item=item,
                    is_helpful=is_helpful,
                    comment=comment,
                    user=request.user if request.user.is_authenticated else None,
                    session_key=session_key,
                )
            except IntegrityError:
                already_voted = True
            else:
                if is_helpful:
                    FaqItem.objects.filter(pk=item.pk).update(helpful_yes=F("helpful_yes") + 1)
                    item.helpful_yes += 1
                else:
                    FaqItem.objects.filter(pk=item.pk).update(helpful_no=F("helpful_no") + 1)
                    item.helpful_no += 1
                already_voted = False

    if request.headers.get("HX-Request"):
        return render(
            request,
            "faq/_feedback_widget.html",
            {
                "item": item,
                "user_vote": existing.is_helpful if existing else is_helpful,
                "just_voted": not already_voted,
                "already_voted": already_voted,
                "comment_saved": bool(comment),
            },
        )
    if request.headers.get("Accept", "").startswith("application/json"):
        return JsonResponse({"ok": True, "already_voted": already_voted})
    return redirect("faq:detail", category_slug=item.category.slug, item_slug=item.slug)

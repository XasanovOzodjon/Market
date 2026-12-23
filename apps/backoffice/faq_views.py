import csv
import difflib
from io import StringIO

from django.contrib import messages
from django.core.management import call_command
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.faq.models import Audience, FaqCategory, FaqFeedback, FaqItem, FaqItemRevision, FaqSearchLog
from apps.faq.services import VARIABLE_DEFAULTS, get_faq_variables, render_faq_answer
from .decorators import staff_required
from .services import log_audit, user_has_perm


def _unique_item_slug(category, raw_slug: str, fallback_title: str, exclude_pk=None) -> str:
    base = slugify(raw_slug or fallback_title) or "savol"
    candidate = base[:50]
    counter = 2
    qs = FaqItem.objects.filter(category=category)
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=candidate).exists():
        suffix = f"-{counter}"
        candidate = f"{base[: 50 - len(suffix)]}{suffix}"
        counter += 1
    return candidate


def _unique_category_slug(raw_slug: str, fallback_title: str, exclude_pk=None) -> str:
    base = slugify(raw_slug or fallback_title) or "bolim"
    candidate = base[:50]
    counter = 2
    qs = FaqCategory.objects.all()
    if exclude_pk:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=candidate).exists():
        suffix = f"-{counter}"
        candidate = f"{base[: 50 - len(suffix)]}{suffix}"
        counter += 1
    return candidate


@staff_required("faq", "view")
def faq_dashboard(request):
    """FAQ boshqaruv markazi: KPI, eng ko'p ko'rilganlar, muammoli javoblar, javobsiz qidiruvlar."""
    total_items = FaqItem.objects.count()
    published_count = FaqItem.objects.filter(status=FaqItem.Status.PUBLISHED).count()
    draft_count = FaqItem.objects.filter(status=FaqItem.Status.DRAFT).count()
    archived_count = FaqItem.objects.filter(status=FaqItem.Status.ARCHIVED).count()
    categories_count = FaqCategory.objects.count()

    agg = FaqItem.objects.aggregate(
        views=Sum("view_count"),
        yes=Sum("helpful_yes"),
        no=Sum("helpful_no"),
    )
    total_views = agg["views"] or 0
    total_yes = agg["yes"] or 0
    total_no = agg["no"] or 0
    total_votes = total_yes + total_no
    helpful_pct = round((total_yes / total_votes) * 100, 1) if total_votes else 0

    top_viewed = FaqItem.objects.select_related("category").order_by("-view_count", "-updated_at")[:6]
    needs_attention = (
        FaqItem.objects.select_related("category")
        .filter(helpful_no__gt=0)
        .order_by("-helpful_no", "helpful_yes")[:6]
    )
    # Javobsiz qidiruvlar — kontent menejerga qaysi savollarni qo'shish kerakligini ko'rsatadi
    zero_searches = (
        FaqSearchLog.objects.filter(results_count=0)
        .values("query")
        .annotate(cnt=Count("id"))
        .order_by("-cnt")[:8]
    )
    recent_negative = (
        FaqFeedback.objects.select_related("item", "item__category")
        .filter(is_helpful=False)
        .exclude(comment="")
        .order_by("-created_at")[:6]
    )

    return render(
        request,
        "backoffice/faq/dashboard.html",
        {
            "total_items": total_items,
            "published_count": published_count,
            "draft_count": draft_count,
            "archived_count": archived_count,
            "categories_count": categories_count,
            "total_views": total_views,
            "total_yes": total_yes,
            "total_no": total_no,
            "helpful_pct": helpful_pct,
            "top_viewed": top_viewed,
            "needs_attention": needs_attention,
            "zero_searches": zero_searches,
            "recent_negative": recent_negative,
            "can_create": user_has_perm(request.user, "faq", "create"),
            "can_edit": user_has_perm(request.user, "faq", "edit"),
        },
    )


@staff_required("faq", "view")
def faq_item_list(request):
    """Barcha savol-javoblar ro'yxati: qidiruv, filtr, saralash, ommaviy amallar."""
    if request.method == "POST":
        if not user_has_perm(request.user, "faq", "edit"):
            return render(request, "backoffice/403.html", {"module": "faq", "action": "edit"}, status=403)
        action = request.POST.get("bulk_action", "")
        ids = [int(i) for i in request.POST.getlist("selected_ids") if str(i).isdigit()]
        if ids and action:
            qs = FaqItem.objects.filter(pk__in=ids)
            if action == "publish":
                if not user_has_perm(request.user, "faq", "publish"):
                    messages.error(request, _("E'lon qilish uchun ruxsatingiz yo'q."))
                else:
                    count = 0
                    for item in qs:
                        item.status = FaqItem.Status.PUBLISHED
                        item.updated_by = request.user
                        item._change_note = "Ommaviy e'lon qilish"
                        item.save()
                        count += 1
                    log_audit(request, action="faq_bulk_publish", object_type="faq_item", changes={"ids": ids, "count": count})
                    messages.success(request, _("%(count)s ta savol e'lon qilindi.") % {"count": count})
            elif action == "draft":
                count = 0
                for item in qs:
                    item.status = FaqItem.Status.DRAFT
                    item.updated_by = request.user
                    item._change_note = "Qoralamaga qaytarildi"
                    item.save()
                    count += 1
                log_audit(request, action="faq_bulk_draft", object_type="faq_item", changes={"ids": ids, "count": count})
                messages.info(request, _("%(count)s ta savol qoralamaga qaytarildi.") % {"count": count})
            elif action == "archive":
                count = 0
                for item in qs:
                    item.status = FaqItem.Status.ARCHIVED
                    item.updated_by = request.user
                    item._change_note = "Arxivlandi"
                    item.save()
                    count += 1
                log_audit(request, action="faq_bulk_archive", object_type="faq_item", changes={"ids": ids, "count": count})
                messages.warning(request, _("%(count)s ta savol arxivlandi.") % {"count": count})
            elif action == "pin":
                count = qs.update(is_pinned=True)
                log_audit(request, action="faq_bulk_pin", object_type="faq_item", changes={"ids": ids})
                messages.success(request, _("%(count)s ta savol yuqoriga qadaldi.") % {"count": count})
            elif action == "unpin":
                count = qs.update(is_pinned=False)
                log_audit(request, action="faq_bulk_unpin", object_type="faq_item", changes={"ids": ids})
                messages.info(request, _("%(count)s ta savol qadashdan olindi.") % {"count": count})
        return redirect(request.get_full_path())

    qs = FaqItem.objects.select_related("category").annotate(rev_count=Count("revisions"))
    q = request.GET.get("q", "").strip()
    cat_id = request.GET.get("category", "").strip()
    status = request.GET.get("status", "").strip()
    audience = request.GET.get("audience", "").strip()
    pinned = request.GET.get("pinned", "").strip()
    sort = request.GET.get("sort", "order").strip()

    if q:
        qs = qs.filter(
            Q(question_uz__icontains=q)
            | Q(answer_uz__icontains=q)
            | Q(question_ru__icontains=q)
            | Q(slug__icontains=q)
        )
    if cat_id.isdigit():
        qs = qs.filter(category_id=int(cat_id))
    if status in (FaqItem.Status.DRAFT, FaqItem.Status.PUBLISHED, FaqItem.Status.ARCHIVED):
        qs = qs.filter(status=status)
    if audience in (Audience.CUSTOMER, Audience.PARTNER, Audience.BOTH):
        qs = qs.filter(audience=audience)
    if pinned == "1":
        qs = qs.filter(is_pinned=True)

    sort_map = {
        "order": ("category__order", "order", "question_uz"),
        "views": ("-view_count", "-updated_at"),
        "updated": ("-updated_at",),
        "dislikes": ("-helpful_no", "helpful_yes"),
    }
    qs = qs.order_by(*sort_map.get(sort, sort_map["order"]))

    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "backoffice/faq/item_list.html",
        {
            "page_obj": page_obj,
            "categories": FaqCategory.objects.order_by("order", "title_uz"),
            "statuses": FaqItem.Status.choices,
            "audiences": Audience.choices,
            "q": q,
            "selected_category": cat_id,
            "selected_status": status,
            "selected_audience": audience,
            "selected_pinned": pinned,
            "selected_sort": sort,
            "can_create": user_has_perm(request.user, "faq", "create"),
            "can_edit": user_has_perm(request.user, "faq", "edit"),
            "can_publish": user_has_perm(request.user, "faq", "publish"),
            "can_delete": user_has_perm(request.user, "faq", "delete"),
        },
    )


@staff_required("faq", "view")
def faq_item_edit(request, item_id=None):
    """Savol yaratish yoki tahrirlash (jonli ko'rish, o'zgaruvchilar va versiya izohi bilan)."""
    is_new = item_id is None
    item = None if is_new else get_object_or_404(FaqItem.objects.select_related("category"), pk=item_id)
    required_action = "create" if is_new else "edit"
    if not user_has_perm(request.user, "faq", required_action):
        return render(request, "backoffice/403.html", {"module": "faq", "action": required_action}, status=403)

    can_publish = user_has_perm(request.user, "faq", "publish")
    faq_vars = get_faq_variables()
    prefill_question = request.GET.get("q", "").strip()

    if request.method == "POST":
        cat_id = request.POST.get("category")
        category = get_object_or_404(FaqCategory, pk=cat_id)
        question_uz = request.POST.get("question_uz", "").strip()
        question_ru = request.POST.get("question_ru", "").strip()
        question_en = request.POST.get("question_en", "").strip()
        answer_uz = request.POST.get("answer_uz", "").strip()
        answer_ru = request.POST.get("answer_ru", "").strip()
        answer_en = request.POST.get("answer_en", "").strip()
        raw_slug = request.POST.get("slug", "").strip()
        audience = request.POST.get("audience", Audience.CUSTOMER)
        order_raw = request.POST.get("order", "0").strip()
        status = request.POST.get("status", FaqItem.Status.DRAFT)
        is_pinned = request.POST.get("is_pinned") in ("1", "on", "true")
        change_note = request.POST.get("change_note", "").strip()[:300]

        if not question_uz or not answer_uz:
            messages.error(request, _("O'zbekcha savol va javob matni kiritilishi shart."))
        else:
            if status == FaqItem.Status.PUBLISHED and not can_publish:
                messages.warning(request, _("E'lon qilish huquqingiz yo'q — qoralama sifatida saqlandi."))
                status = FaqItem.Status.DRAFT

            old_snapshot = None
            if item is None:
                item = FaqItem()
            else:
                old_snapshot = {
                    "question_uz": item.question_uz,
                    "status": item.status,
                    "audience": item.audience,
                    "is_pinned": item.is_pinned,
                }

            item.category = category
            item.slug = _unique_item_slug(category, raw_slug, question_uz, exclude_pk=item.pk)
            item.question_uz = question_uz
            item.question_ru = question_ru
            item.question_en = question_en
            item.answer_uz = answer_uz
            item.answer_ru = answer_ru
            item.answer_en = answer_en
            item.audience = audience if audience in Audience.values else Audience.CUSTOMER
            item.order = int(order_raw) if order_raw.isdigit() else 0
            item.status = status if status in FaqItem.Status.values else FaqItem.Status.DRAFT
            item.is_pinned = is_pinned
            item.updated_by = request.user
            item._change_note = change_note or ("Yangi savol yaratildi" if is_new else "Savol tahrirlandi")
            item._changed_by = request.user
            item.save()

            related_ids = [int(i) for i in request.POST.getlist("related") if str(i).isdigit() and int(i) != item.pk]
            item.related.set(FaqItem.objects.filter(pk__in=related_ids))

            _html_uz, unknown_uz = render_faq_answer(item.answer_uz, faq_vars)
            _html_ru, unknown_ru = render_faq_answer(item.answer_ru, faq_vars)
            _html_en, unknown_en = render_faq_answer(item.answer_en, faq_vars)
            unknown_all = sorted(unknown_uz | unknown_ru | unknown_en)

            log_audit(
                request,
                action="faq_item_create" if is_new else "faq_item_update",
                object_type="faq_item",
                object_id=item.pk,
                object_repr=item.question_uz[:120],
                changes={"old": old_snapshot, "status": item.status, "note": change_note},
            )
            messages.success(request, _("Savol-javob muvaffaqiyatli saqlandi."))
            if unknown_all:
                messages.warning(
                    request,
                    _("Diqqat: noma'lum o'zgaruvchilar topildi (bo'sh chiqariladi): %(vars)s")
                    % {"vars": ", ".join(unknown_all)},
                )
            return redirect("backoffice:faq_item_edit", item_id=item.pk)

    other_items = FaqItem.objects.select_related("category").exclude(pk=item.pk if item else None).order_by("category__order", "question_uz")
    selected_related = set(item.related.values_list("id", flat=True)) if item else set()
    preview_html, unknown_vars = render_faq_answer(item.answer_uz if item else "", faq_vars)
    var_list = [{"name": k, "value": faq_vars.get(k, "")} for k in VARIABLE_DEFAULTS.keys()]

    return render(
        request,
        "backoffice/faq/item_form.html",
        {
            "item": item,
            "is_new": is_new,
            "prefill_question": prefill_question,
            "categories": FaqCategory.objects.order_by("order", "title_uz"),
            "statuses": FaqItem.Status.choices,
            "audiences": Audience.choices,
            "other_items": other_items,
            "selected_related": selected_related,
            "can_publish": can_publish,
            "can_delete": user_has_perm(request.user, "faq", "delete"),
            "preview_html": preview_html,
            "unknown_vars": sorted(unknown_vars),
            "var_list": var_list,
        },
    )


@staff_required("faq", "view")
def faq_preview(request):
    """HTMX jonli javob ko'rinishi va noma'lum {{o'zgaruvchilar}} tekshiruvi."""
    text = request.POST.get("answer_uz", "") or request.GET.get("answer_uz", "")
    rendered_html, unknown = render_faq_answer(text, get_faq_variables())
    return render(
        request,
        "backoffice/faq/_preview.html",
        {"preview_html": rendered_html, "unknown_vars": sorted(unknown)},
    )


@staff_required("faq", "view")
def faq_item_revisions(request, item_id: int):
    """Versiyalar tarixi, diff va 1 klikda oldingi holatga qaytarish."""
    item = get_object_or_404(FaqItem.objects.select_related("category"), pk=item_id)
    revisions = list(item.revisions.select_related("changed_by").order_by("-number"))

    if request.method == "POST" and request.POST.get("restore_revision_id"):
        if not user_has_perm(request.user, "faq", "edit"):
            return render(request, "backoffice/403.html", {"module": "faq", "action": "edit"}, status=403)
        rev = get_object_or_404(FaqItemRevision, pk=request.POST.get("restore_revision_id"), item=item)
        snap = rev.snapshot or {}
        item.question_uz = snap.get("question_uz", item.question_uz)
        item.question_ru = snap.get("question_ru", "")
        item.question_en = snap.get("question_en", "")
        item.answer_uz = snap.get("answer_uz", item.answer_uz)
        item.answer_ru = snap.get("answer_ru", "")
        item.answer_en = snap.get("answer_en", "")
        item.audience = snap.get("audience", item.audience)
        item.order = snap.get("order", item.order)
        item.is_pinned = snap.get("is_pinned", item.is_pinned)
        if user_has_perm(request.user, "faq", "publish") or snap.get("status") != FaqItem.Status.PUBLISHED:
            item.status = snap.get("status", item.status)
        item.updated_by = request.user
        item._change_note = f"v{rev.number} versiyasidan tiklandi"
        item._changed_by = request.user
        item.save()
        log_audit(
            request,
            action="faq_item_restore",
            object_type="faq_item",
            object_id=item.pk,
            object_repr=item.question_uz[:120],
            changes={"restored_from": rev.number},
        )
        messages.success(request, _("Savol v%(num)s versiyasidan muvaffaqiyatli tiklandi.") % {"num": rev.number})
        return redirect("backoffice:faq_item_revisions", item_id=item.pk)

    selected_diff = ""
    diff_rev = None
    compare_id = request.GET.get("diff")
    if compare_id and compare_id.isdigit():
        diff_rev = next((r for r in revisions if r.pk == int(compare_id)), None)
        if diff_rev:
            old_text = (diff_rev.snapshot or {}).get("answer_uz", "")
            selected_diff = "\n".join(
                difflib.unified_diff(
                    old_text.splitlines(),
                    item.answer_uz.splitlines(),
                    fromfile=f"v{diff_rev.number}",
                    tofile="joriy",
                    lineterm="",
                )
            )

    return render(
        request,
        "backoffice/faq/revisions.html",
        {
            "item": item,
            "revisions": revisions,
            "diff_rev": diff_rev,
            "selected_diff": selected_diff,
            "can_edit": user_has_perm(request.user, "faq", "edit"),
        },
    )


@require_POST
@staff_required("faq", "delete")
def faq_item_delete(request, item_id: int):
    item = get_object_or_404(FaqItem, pk=item_id)
    repr_text = item.question_uz[:120]
    item.delete()
    log_audit(request, action="faq_item_delete", object_type="faq_item", object_id=item_id, object_repr=repr_text)
    messages.success(request, _("Savol o'chirildi."))
    return redirect("backoffice:faq_item_list")


@staff_required("faq", "view")
def faq_category_list(request):
    """FAQ bo'limlarini ko'rish, yaratish va tahrirlash."""
    if request.method == "POST":
        cat_id = request.POST.get("category_id", "").strip()
        is_new = not cat_id.isdigit()
        needed = "create" if is_new else "edit"
        if not user_has_perm(request.user, "faq", needed):
            return render(request, "backoffice/403.html", {"module": "faq", "action": needed}, status=403)

        title_uz = request.POST.get("title_uz", "").strip()
        title_ru = request.POST.get("title_ru", "").strip()
        title_en = request.POST.get("title_en", "").strip()
        raw_slug = request.POST.get("slug", "").strip()
        audience = request.POST.get("audience", Audience.CUSTOMER)
        order_raw = request.POST.get("order", "0").strip()
        is_active = request.POST.get("is_active") in ("1", "on", "true")

        if not title_uz:
            messages.error(request, _("Bo'lim nomi kiritilishi shart."))
        else:
            cat = FaqCategory() if is_new else get_object_or_404(FaqCategory, pk=int(cat_id))
            cat.title_uz = title_uz
            cat.title_ru = title_ru
            cat.title_en = title_en
            cat.slug = _unique_category_slug(raw_slug, title_uz, exclude_pk=cat.pk)
            cat.audience = audience if audience in Audience.values else Audience.CUSTOMER
            cat.order = int(order_raw) if order_raw.isdigit() else 0
            cat.is_active = is_active
            cat.save()
            log_audit(
                request,
                action="faq_category_create" if is_new else "faq_category_update",
                object_type="faq_category",
                object_id=cat.pk,
                object_repr=cat.title_uz,
            )
            messages.success(request, _("Bo'lim saqlandi."))
        return redirect("backoffice:faq_categories")

    categories = FaqCategory.objects.annotate(
        item_count=Count("items"),
        published_count=Count("items", filter=Q(items__status=FaqItem.Status.PUBLISHED)),
    ).order_by("order", "title_uz")

    edit_cat = None
    edit_id = request.GET.get("edit", "")
    if edit_id.isdigit():
        edit_cat = FaqCategory.objects.filter(pk=int(edit_id)).first()

    return render(
        request,
        "backoffice/faq/categories.html",
        {
            "categories": categories,
            "edit_cat": edit_cat,
            "audiences": Audience.choices,
            "can_create": user_has_perm(request.user, "faq", "create"),
            "can_edit": user_has_perm(request.user, "faq", "edit"),
            "can_delete": user_has_perm(request.user, "faq", "delete"),
        },
    )


@require_POST
@staff_required("faq", "delete")
def faq_category_delete(request, category_id: int):
    cat = get_object_or_404(FaqCategory, pk=category_id)
    if cat.items.exists():
        messages.error(
            request,
            _("«%(name)s» bo'limida savollar bor — avval ularni boshqa bo'limga ko'chiring yoki o'chiring.")
            % {"name": cat.title_uz},
        )
    else:
        name = cat.title_uz
        cat.delete()
        log_audit(request, action="faq_category_delete", object_type="faq_category", object_id=category_id, object_repr=name)
        messages.success(request, _("«%(name)s» bo'limi o'chirildi.") % {"name": name})
    return redirect("backoffice:faq_categories")


@staff_required("faq", "view")
def faq_feedback_list(request):
    """Mijozlar fikr-mulohazalari va qidiruv statistikasi."""
    tab = request.GET.get("tab", "feedback")
    helpful_filter = request.GET.get("helpful", "")

    feedback_qs = FaqFeedback.objects.select_related("item", "item__category", "user").order_by("-created_at")
    if helpful_filter == "1":
        feedback_qs = feedback_qs.filter(is_helpful=True)
    elif helpful_filter == "0":
        feedback_qs = feedback_qs.filter(is_helpful=False)

    zero_queries = (
        FaqSearchLog.objects.filter(results_count=0)
        .values("query")
        .annotate(cnt=Count("id"))
        .order_by("-cnt")[:30]
    )
    top_queries = (
        FaqSearchLog.objects.values("query")
        .annotate(cnt=Count("id"), avg_hits=Sum("results_count"))
        .order_by("-cnt")[:30]
    )

    return render(
        request,
        "backoffice/faq/feedback.html",
        {
            "tab": tab,
            "helpful_filter": helpful_filter,
            "feedback_list": feedback_qs[:100],
            "zero_queries": zero_queries,
            "top_queries": top_queries,
        },
    )


@staff_required("faq", "view")
def faq_export_csv(request):
    """FAQ savollarini Excel-mos UTF-8 BOM CSV formatida eksport qilish."""
    buf = StringIO()
    buf.write("\ufeff")
    writer = csv.writer(buf)
    writer.writerow([
        "ID", "Bo'lim", "Slug", "Savol (UZ)", "Javob (UZ)", "Savol (RU)", "Javob (RU)", "Savol (EN)", "Javob (EN)",
        "Auditoriya", "Holat", "Qadalgan", "Ko'rishlar", "Foydali (Ha)", "Foydali (Yo'q)", "Yangilangan",
    ])
    for item in FaqItem.objects.select_related("category").order_by("category__order", "order"):
        writer.writerow([
            item.pk,
            item.category.title_uz,
            item.slug,
            item.question_uz,
            item.answer_uz,
            item.question_ru,
            item.answer_ru,
            item.question_en,
            item.answer_en,
            item.get_audience_display(),
            item.get_status_display(),
            "Ha" if item.is_pinned else "Yo'q",
            item.view_count,
            item.helpful_yes,
            item.helpful_no,
            item.updated_at.strftime("%Y-%m-%d %H:%M"),
        ])

    response = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="keshbekmarket_faq.csv"'
    log_audit(request, action="faq_export_csv", object_type="faq_item")
    return response


@require_POST
@staff_required("faq", "create")
def faq_run_seed(request):
    """Idempotent seed_faq buyrug'ini ishga tushirish (mavjud yozuvlarga tegmaydi)."""
    out = StringIO()
    call_command("seed_faq", stdout=out)
    log_audit(request, action="faq_run_seed", object_type="faq_item")
    messages.success(request, out.getvalue().strip() or _("FAQ boshlang'ich savollari yuklandi."))
    return redirect("backoffice:faq_dashboard")

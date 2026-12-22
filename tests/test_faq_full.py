import pytest
from django.core.management import call_command

from apps.accounts.models import User
from apps.backoffice.models import AuditLog, Role, StaffProfile
from apps.backoffice.services import ensure_default_roles
from apps.backoffice.totp import generate_totp_secret
from apps.core.models import SiteSettings
from apps.faq.models import Audience, FaqCategory, FaqFeedback, FaqItem, FaqSearchLog
from apps.faq.services import render_faq_answer

PUBLIC_HOST = "keshbekmarket.local"
ADMIN_HOST = "adm.keshbekmarket.local"


def _login_admin(client, user):
    client.force_login(user, backend="apps.accounts.backends.StaffAuthBackend")
    sess = client.session
    sess["_site_role"] = "admin"
    sess["admin_2fa_verified"] = True
    sess.save()


@pytest.fixture
def faq_data(db):
    ensure_default_roles()
    cat_cb = FaqCategory.objects.create(slug="keshbek", title_uz="Keshbek", audience=Audience.CUSTOMER, order=1)
    cat_partner = FaqCategory.objects.create(
        slug="partnyorlik-dasturi", title_uz="Partnyorlik dasturi", audience=Audience.BOTH, order=2
    )
    pub_item = FaqItem.objects.create(
        category=cat_cb,
        slug="keshbek-qancha-vaqtda-tushadi",
        question_uz="Keshbek qancha vaqtda tushadi?",
        answer_uz="**10%** bonus {{support_telegram}} <script>alert(1)</script>\n- Tez\n- Ishonchli",
        audience=Audience.CUSTOMER,
        status=FaqItem.Status.PUBLISHED,
        is_pinned=True,
    )
    draft_item = FaqItem.objects.create(
        category=cat_cb,
        slug="maxfiy-qoralama",
        question_uz="Qoralama savol?",
        answer_uz="Bu ko'rinmasligi kerak.",
        audience=Audience.CUSTOMER,
        status=FaqItem.Status.DRAFT,
    )
    partner_item = FaqItem.objects.create(
        category=cat_partner,
        slug="partnyor-foizi",
        question_uz="Partnyor foizi qancha?",
        answer_uz="7 foiz.",
        audience=Audience.PARTNER,
        status=FaqItem.Status.PUBLISHED,
    )

    cfg = SiteSettings.get_solo()
    cfg.support_telegram = "@keshbek_help"
    cfg.support_phone = "+998901234567"
    cfg.save()

    superadmin = User.objects.create_superuser(phone="+998901110001", password="StrongPassword123!")
    StaffProfile.objects.update_or_create(
        user=superadmin,
        defaults={"role": Role.objects.get(code="superadmin"), "totp_secret": generate_totp_secret(), "totp_enabled": True},
    )
    operator = User.objects.create_user(phone="+998901110002", password="OpPassword123!", is_staff=True)
    StaffProfile.objects.create(
        user=operator,
        role=Role.objects.get(code="operator"),
        totp_secret=generate_totp_secret(),
        totp_enabled=True,
    )
    return {
        "cat_cb": cat_cb,
        "cat_partner": cat_partner,
        "pub_item": pub_item,
        "draft_item": draft_item,
        "partner_item": partner_item,
        "superadmin": superadmin,
        "operator": operator,
    }


def test_render_faq_answer_escapes_xss_and_formats_safely():
    html, unknown = render_faq_answer(
        "**Muhim** `kod` <script>bad()</script> {{unknown_x}}\n- Bir\n- Ikki",
        {"site_name": "KeshbekMarket"},
    )
    out = str(html)
    assert "<script>" not in out
    assert "&lt;script&gt;" in out
    assert "<strong" in out and "Muhim" in out
    assert "<code" in out and "kod" in out
    assert "<ul" in out and "<li>Bir</li>" in out
    assert unknown == {"unknown_x"}


def test_public_faq_filters_draft_and_partner_items(client, faq_data):
    resp = client.get("/faq/", HTTP_HOST=PUBLIC_HOST)
    body = resp.content.decode("utf-8")
    assert resp.status_code == 200
    assert "Keshbek qancha vaqtda tushadi?" in body
    assert "@keshbek_help" in body
    assert "<script>alert(1)</script>" not in body
    assert "Qoralama savol?" not in body
    assert "Partnyor foizi qancha?" not in body
    assert "partnyorlik" not in body.lower()

    # Partner kategoriyasi mijozlar saytida 404
    assert client.get("/faq/c/partnyorlik-dasturi/", HTTP_HOST=PUBLIC_HOST).status_code == 404


def test_public_faq_search_logs_zero_results(client, faq_data):
    hit = client.get("/faq/search/?q=keshbek+tushadi", HTTP_HOST=PUBLIC_HOST, HTTP_HX_REQUEST="true")
    assert hit.status_code == 200
    assert "Keshbek qancha vaqtda tushadi?" in hit.content.decode("utf-8")

    miss = client.get("/faq/search/?q=topilmaydigan_soz", HTTP_HOST=PUBLIC_HOST, HTTP_HX_REQUEST="true")
    assert "Mos savol topilmadi" in miss.content.decode("utf-8")
    assert FaqSearchLog.objects.filter(query="topilmaydigan_soz", results_count=0).exists()


def test_public_faq_detail_view_count_and_feedback_dedup(client, faq_data):
    item = faq_data["pub_item"]
    url = f"/faq/q/{item.category.slug}/{item.slug}/"

    r1 = client.get(url, HTTP_HOST=PUBLIC_HOST)
    assert r1.status_code == 200
    assert "application/ld+json" in r1.content.decode("utf-8")
    item.refresh_from_db()
    assert item.view_count == 1

    # Bir sessiyada qayta ochish view_count ni oshirmaydi
    client.get(url, HTTP_HOST=PUBLIC_HOST)
    item.refresh_from_db()
    assert item.view_count == 1

    # Salbiy ovoz + izoh
    fb_url = f"/faq/q/{item.pk}/feedback/"
    fb_r1 = client.post(fb_url, {"is_helpful": "0"}, HTTP_HOST=PUBLIC_HOST, HTTP_HX_REQUEST="true")
    assert fb_r1.status_code == 200
    fb_r2 = client.post(
        fb_url,
        {"is_helpful": "0", "comment": "Muddat aniq yozilsin"},
        HTTP_HOST=PUBLIC_HOST,
        HTTP_HX_REQUEST="true",
    )
    assert fb_r2.status_code == 200
    # Dublikat ovoz qo'shilmaydi, lekin izoh saqlanadi
    item.refresh_from_db()
    assert item.helpful_no == 1
    assert FaqFeedback.objects.filter(item=item, comment="Muddat aniq yozilsin").exists()

    # Mijozlar sahifasi footerida FAQ havolasi bor
    home = client.get("/", HTTP_HOST=PUBLIC_HOST)
    assert "/faq/" in home.content.decode("utf-8")


def test_backoffice_faq_dashboard_crud_revisions_restore_and_export(client, faq_data):
    # Javobsiz qidiruv yozuvi yaratamiz
    FaqSearchLog.objects.create(query="yetkazish muddati", results_count=0)

    _login_admin(client, faq_data["superadmin"])

    # Dashboard KPI va javobsiz qidiruv ko'rinadi
    dash = client.get("/faq/", HTTP_HOST=ADMIN_HOST)
    assert dash.status_code == 200
    assert "yetkazish muddati" in dash.content.decode("utf-8")

    # Yangi savol yaratish
    create_resp = client.post(
        "/faq/items/new/",
        {
            "category": faq_data["cat_cb"].pk,
            "question_uz": "Yangi test savol?",
            "answer_uz": "Birinchi javob matni.",
            "audience": Audience.CUSTOMER,
            "status": FaqItem.Status.PUBLISHED,
            "order": "5",
            "change_note": "Ilk versiya",
        },
        HTTP_HOST=ADMIN_HOST,
    )
    assert create_resp.status_code == 302
    new_item = FaqItem.objects.get(question_uz="Yangi test savol?")
    assert new_item.revisions.count() == 1

    # Tahrirlash -> v2 yaratiladi
    client.post(
        f"/faq/items/{new_item.pk}/edit/",
        {
            "category": faq_data["cat_cb"].pk,
            "question_uz": "Yangi test savol?",
            "answer_uz": "Yangilangan javob matni.",
            "audience": Audience.CUSTOMER,
            "status": FaqItem.Status.PUBLISHED,
            "order": "5",
            "change_note": "Yangilandi",
        },
        HTTP_HOST=ADMIN_HOST,
    )
    assert new_item.revisions.count() == 2

    # Diff sahifasi va v1 ga tiklash
    v1 = new_item.revisions.order_by("number").first()
    diff_page = client.get(f"/faq/items/{new_item.pk}/revisions/?diff={v1.pk}", HTTP_HOST=ADMIN_HOST)
    assert diff_page.status_code == 200
    assert "-Birinchi javob matni." in diff_page.content.decode("utf-8")

    client.post(
        f"/faq/items/{new_item.pk}/revisions/",
        {"restore_revision_id": v1.pk},
        HTTP_HOST=ADMIN_HOST,
    )
    new_item.refresh_from_db()
    assert new_item.answer_uz == "Birinchi javob matni."
    assert new_item.revisions.count() == 3
    assert AuditLog.objects.filter(action="faq_item_restore").exists()

    # Live preview noma'lum o'zgaruvchini ogohlantiradi
    prev = client.post("/faq/preview/", {"answer_uz": "Salom {{not_valid}}"}, HTTP_HOST=ADMIN_HOST)
    assert "not_valid" in prev.content.decode("utf-8")

    # Bo'lim ichida savol bo'lsa o'chirib bo'lmaydi
    client.post(f"/faq/categories/{faq_data['cat_cb'].pk}/delete/", HTTP_HOST=ADMIN_HOST)
    assert FaqCategory.objects.filter(pk=faq_data["cat_cb"].pk).exists()

    # CSV eksport UTF-8 BOM bilan
    exp = client.get("/faq/export/", HTTP_HOST=ADMIN_HOST)
    assert exp.status_code == 200
    assert "text/csv" in exp["Content-Type"]
    assert exp.content.startswith(b"\xef\xbb\xbf")


def test_backoffice_faq_rbac_and_bulk_actions(client, faq_data):
    # Operator faqat ko'ra oladi, yarata olmaydi
    _login_admin(client, faq_data["operator"])
    assert client.get("/faq/", HTTP_HOST=ADMIN_HOST).status_code == 200
    assert client.get("/faq/items/new/", HTTP_HOST=ADMIN_HOST).status_code == 403

    # Superadmin bulk e'lon qilish
    _login_admin(client, faq_data["superadmin"])
    draft = faq_data["draft_item"]
    client.post(
        "/faq/items/",
        {"bulk_action": "publish", "selected_ids": [str(draft.pk)]},
        HTTP_HOST=ADMIN_HOST,
    )
    draft.refresh_from_db()
    assert draft.status == FaqItem.Status.PUBLISHED

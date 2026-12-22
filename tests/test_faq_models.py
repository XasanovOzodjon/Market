import pytest
from django.core.management import call_command

from apps.faq.models import FaqCategory, FaqItem

pytestmark = pytest.mark.django_db


def test_faq_item_save_creates_revision_snapshots():
    category = FaqCategory.objects.create(slug="yetkazish", title_uz="Yetkazib berish")
    item = FaqItem.objects.create(
        category=category,
        slug="qancha-vaqt",
        question_uz="Qancha vaqt oladi?",
        answer_uz="{{return_days}} kun.",
    )
    item.answer_uz = "Odatda 3 kun."
    item._change_note = "Matn yangilandi"
    item.save()

    revisions = list(item.revisions.order_by("number"))
    assert [revision.number for revision in revisions] == [1, 2]
    assert revisions[0].snapshot["answer_uz"] == "{{return_days}} kun."
    assert revisions[1].snapshot["answer_uz"] == "Odatda 3 kun."
    assert revisions[1].change_note == "Matn yangilandi"


def test_seed_faq_is_draft_and_does_not_overwrite_existing_data():
    call_command("seed_faq", verbosity=0)
    item = FaqItem.objects.get(slug="royxatdan-otish-uchun-nima-kerak")
    item.question_uz = "Admin tahrirlagan savol"
    item.save()

    call_command("seed_faq", verbosity=0)

    assert FaqCategory.objects.count() == 12
    assert FaqItem.objects.count() == 51
    assert FaqItem.objects.filter(status=FaqItem.Status.DRAFT).count() == 51
    item.refresh_from_db()
    assert item.question_uz == "Admin tahrirlagan savol"


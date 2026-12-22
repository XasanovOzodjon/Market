import pytest
from django.test import Client

from apps.faq.models import Audience, FaqCategory, FaqItem

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("path", ["/faq/", "/uz/faq", "/ru/faq", "/en/faq"])
def test_faq_routes_serve_real_db_content_not_demo(path):
    category = FaqCategory.objects.create(slug="buyurtma", title_uz="Buyurtma berish", title_ru="Оформление заказа")
    FaqItem.objects.create(
        category=category,
        slug="test-real-savol",
        question_uz="Real bazadagi savol?",
        question_ru="Реальный вопрос из базы?",
        answer_uz="Real javob.",
        answer_ru="Реальный ответ.",
        audience=Audience.CUSTOMER,
        status=FaqItem.Status.PUBLISHED,
    )

    response = Client(HTTP_HOST="keshbekmarket.local").get(path)
    assert response.status_code == 200
    body = response.content.decode("utf-8")
    if path.startswith("/ru/"):
        assert "Реальный вопрос из базы?" in body
    else:
        assert "Real bazadagi savol?" in body
    # Eski demo shablon kontenti yo'q
    assert "data-faq-item" not in body

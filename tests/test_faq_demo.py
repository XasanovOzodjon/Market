import pytest
from django.test import Client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/uz/faq", "Yordam markazi"),
        ("/ru/faq", "Центр помощи"),
        ("/en/faq", "Help center"),
    ],
)
def test_demo_faq_is_available_in_three_languages(path, expected):
    response = Client(HTTP_HOST="keshbekmarket.local").get(path)

    assert response.status_code == 200
    assert expected.encode() in response.content
    assert b"data-faq-item" in response.content


def test_demo_faq_has_category_and_question_anchors():
    response = Client(HTTP_HOST="keshbekmarket.local").get("/uz/faq")

    assert b'href="#buyurtmalar"' in response.content
    assert b'id="buyurtma-berish"' in response.content

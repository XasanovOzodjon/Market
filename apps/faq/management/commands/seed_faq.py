import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.faq.models import FaqCategory, FaqItem


class Command(BaseCommand):
    help = "Boshlang'ich FAQ savollarini qoralama sifatida yuklaydi; mavjud yozuvlarni o'zgartirmaydi."

    def handle(self, *args, **options):
        data_path = Path(__file__).resolve().parents[2] / "data" / "faq_seed.json"
        categories = json.loads(data_path.read_text(encoding="utf-8"))
        created_categories = created_items = skipped_items = 0

        with transaction.atomic():
            for category_data in categories:
                category, category_created = FaqCategory.objects.get_or_create(
                    slug=category_data["slug"],
                    defaults={
                        "title_uz": category_data["title_uz"],
                        "audience": category_data["audience"],
                        "order": len(FaqCategory.objects.all()),
                        "is_active": True,
                    },
                )
                created_categories += int(category_created)
                for order, item_data in enumerate(category_data["items"]):
                    _, item_created = FaqItem.objects.get_or_create(
                        category=category,
                        slug=item_data["slug"],
                        defaults={
                            "question_uz": item_data["question_uz"],
                            "answer_uz": item_data["answer_uz"],
                            "audience": item_data["audience"],
                            "status": FaqItem.Status.DRAFT,
                            "order": order,
                        },
                    )
                    created_items += int(item_created)
                    skipped_items += int(not item_created)

        self.stdout.write(
            self.style.SUCCESS(
                f"FAQ seed yakunlandi: {created_categories} bo'lim, "
                f"{created_items} savol yaratildi; {skipped_items} mavjud savol o'zgartirilmadi."
            )
        )

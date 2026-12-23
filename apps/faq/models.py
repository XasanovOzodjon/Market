from django.conf import settings
from django.db import models, transaction
from django.utils.translation import gettext_lazy as _


class Audience(models.TextChoices):
    CUSTOMER = "customer", _("Mijoz")
    PARTNER = "partner", _("Partnyor")
    BOTH = "both", _("Ikkalasi")


class FaqCategory(models.Model):
    slug = models.SlugField(unique=True)
    title_uz = models.CharField(max_length=150)
    title_ru = models.CharField(max_length=150, blank=True)
    title_en = models.CharField(max_length=150, blank=True)
    audience = models.CharField(max_length=10, choices=Audience.choices, default=Audience.CUSTOMER)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "title_uz"]
        verbose_name = _("FAQ bo'limi")
        verbose_name_plural = _("FAQ bo'limlari")

    def __str__(self):
        return self.title_uz


class FaqItem(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", _("Qoralama")
        PUBLISHED = "published", _("E'lon qilingan")
        ARCHIVED = "archived", _("Arxiv")

    category = models.ForeignKey(FaqCategory, on_delete=models.PROTECT, related_name="items")
    slug = models.SlugField()
    question_uz = models.CharField(max_length=300)
    question_ru = models.CharField(max_length=300, blank=True)
    question_en = models.CharField(max_length=300, blank=True)
    answer_uz = models.TextField()
    answer_ru = models.TextField(blank=True)
    answer_en = models.TextField(blank=True)
    audience = models.CharField(max_length=10, choices=Audience.choices, default=Audience.CUSTOMER)
    order = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    related = models.ManyToManyField("self", blank=True, symmetrical=False)
    is_pinned = models.BooleanField(default=False)
    view_count = models.PositiveIntegerField(default=0)
    helpful_yes = models.PositiveIntegerField(default=0)
    helpful_no = models.PositiveIntegerField(default=0)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order", "question_uz"]
        constraints = [models.UniqueConstraint(fields=["category", "slug"], name="faq_item_category_slug_uniq")]
        verbose_name = _("Savol-javob")
        verbose_name_plural = _("Savol-javoblar")

    def __str__(self):
        return self.question_uz

    def save(self, *args, **kwargs):
        creating = self._state.adding
        if self.status == self.Status.PUBLISHED and self.published_at is None:
            from django.utils import timezone

            self.published_at = timezone.now()
        with transaction.atomic():
            super().save(*args, **kwargs)
            snapshot = {
                "category_id": self.category_id,
                "slug": self.slug,
                "question_uz": self.question_uz,
                "question_ru": self.question_ru,
                "question_en": self.question_en,
                "answer_uz": self.answer_uz,
                "answer_ru": self.answer_ru,
                "answer_en": self.answer_en,
                "audience": self.audience,
                "order": self.order,
                "status": self.status,
                "is_pinned": self.is_pinned,
            }
            previous = self.revisions.order_by("-number").first()
            self.revisions.create(
                number=(previous.number + 1 if previous else 1),
                snapshot=snapshot,
                change_note=getattr(self, "_change_note", ""),
                changed_by=getattr(self, "_changed_by", None) or self.updated_by,
            )


class FaqItemRevision(models.Model):
    item = models.ForeignKey(FaqItem, on_delete=models.CASCADE, related_name="revisions")
    number = models.PositiveIntegerField()
    snapshot = models.JSONField()
    change_note = models.CharField(max_length=300, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["item", "number"], name="faq_revision_item_number_uniq")]


class FaqFeedback(models.Model):
    item = models.ForeignKey(FaqItem, on_delete=models.CASCADE, related_name="feedback")
    is_helpful = models.BooleanField()
    comment = models.CharField(max_length=500, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    session_key = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["item", "session_key"],
                condition=~models.Q(session_key=""),
                name="faq_feedback_item_session_uniq",
            )
        ]


class FaqSearchLog(models.Model):
    query = models.CharField(max_length=200)
    results_count = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

import re
import secrets
from datetime import timedelta
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


def gen_code():
    return secrets.token_urlsafe(6)[:8].upper()


def normalize_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 9:
        digits = "998" + digits
    if digits and not digits.startswith("+"):
        return "+" + digits
    return phone.strip()


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, phone, username, password, **extra_fields):
        if not phone:
            raise ValueError(_("Telefon raqam kiritilishi shart"))
        phone = normalize_phone(phone)
        if not username:
            username = f"u_{re.sub(r'\D', '', phone)}"
        user = self.model(phone=phone, username=username, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, phone, username=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(phone, username, password, **extra_fields)

    def create_superuser(self, phone, username=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser is_staff=True bo'lishi shart.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser is_superuser=True bo'lishi shart.")
        return self._create_user(phone, username, password, **extra_fields)


class User(AbstractUser):
    GENDER_MALE = "male"
    GENDER_FEMALE = "female"
    GENDER_CHOICES = [
        (GENDER_MALE, _("Erkak")),
        (GENDER_FEMALE, _("Ayol")),
    ]

    phone = models.CharField(_("Telefon"), max_length=20, unique=True)
    avatar = models.ImageField(
        _("Profil rasmi"), upload_to="avatars/", null=True, blank=True
    )
    passport_series = models.CharField(
        _("Pasport seriyasi"), max_length=20, blank=True
    )
    birth_date = models.DateField(
        _("Tug'ilgan kun"), null=True, blank=True
    )
    address = models.CharField(_("Manzil"), max_length=255, blank=True)
    work_address = models.CharField(_("Ish manzili"), max_length=255, blank=True)
    gender = models.CharField(
        _("Jins"), max_length=10, choices=GENDER_CHOICES, blank=True
    )
    region = models.ForeignKey(
        "shops.Region",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        verbose_name=_("Viloyat"),
    )
    referral_code = models.CharField(
        _("Taklif kodi"), max_length=12, unique=True, default=gen_code
    )
    referred_by = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="invited_users",
        verbose_name=_("Kim taklif qilgan"),
    )
    partner = models.ForeignKey(
        "partners.Partner",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="customers",
        verbose_name=_("Partnyor"),
    )
    terms_accepted_at = models.DateTimeField(
        _("Shartlar qabul qilingan vaqt"), null=True, blank=True
    )
    terms_accepted_ip = models.GenericIPAddressField(
        _("Shartlar qabul qilingan IP"), null=True, blank=True
    )
    terms_user_agent = models.CharField(
        _("Qurilma / Brauzer"), max_length=300, blank=True
    )

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        verbose_name = _("Foydalanuvchi")
        verbose_name_plural = _("Foydalanuvchilar")

    def save(self, *args, **kwargs):
        if self.phone:
            self.phone = normalize_phone(self.phone)
        if not self.username:
            self.username = f"u_{re.sub(r'\D', '', self.phone)}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_full_name() or self.phone} ({self.phone})"


class PhoneOTP(models.Model):
    phone = models.CharField(max_length=20, db_index=True)
    code = models.CharField(max_length=6)
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]
        verbose_name = _("SMS kod")
        verbose_name_plural = _("SMS kodlar")

    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    @classmethod
    def default_expiry(cls, seconds: int = 300):
        return timezone.now() + timedelta(seconds=seconds)


class OTPBlockedIP(models.Model):
    """OTP urinishlari tugagandan keyin vaqtincha bloklangan IP manzillar."""

    ip = models.GenericIPAddressField(_("IP manzil"), db_index=True)
    blocked_until = models.DateTimeField(_("Blok tugash vaqti"), db_index=True)
    reason = models.CharField(
        _("Sabab"),
        max_length=120,
        default="SMS kod urinishlari limiti tugadi",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-blocked_until"]
        verbose_name = _("Bloklangan IP (OTP)")
        verbose_name_plural = _("Bloklangan IPlar (OTP)")

    def is_active(self) -> bool:
        return self.blocked_until > timezone.now()

    def __str__(self):
        return f"{self.ip} (gacha: {self.blocked_until:%d.%m.%Y %H:%M})"

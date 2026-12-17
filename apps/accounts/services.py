import logging
import secrets
from datetime import timedelta
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .models import PhoneOTP, normalize_phone

logger = logging.getLogger(__name__)
User = get_user_model()


def generate_otp_code() -> str:
    return f"{secrets.randbelow(900000) + 100000}"


def send_otp(phone: str) -> PhoneOTP:
    phone = normalize_phone(phone)
    rate_limit = getattr(settings, "SMS_RATE_LIMIT_SECONDS", 60)
    cutoff = timezone.now() - timedelta(seconds=rate_limit)
    recent = PhoneOTP.objects.filter(phone=phone, created_at__gte=cutoff, is_used=False).first()
    if recent:
        raise ValidationError(
            f"Kod allaqachon yuborilgan. {rate_limit} soniyadan keyin qayta urinib ko'ring."
        )

    code = generate_otp_code()
    ttl = getattr(settings, "SMS_OTP_TTL_SECONDS", 300)
    otp = PhoneOTP.objects.create(
        phone=phone,
        code=code,
        expires_at=PhoneOTP.default_expiry(ttl),
    )
    # MVP: SMS provider (Eskiz.uz / Playmobile) ulanguncha konsolga chiqaramiz
    logger.info("SMS OTP for %s: %s", phone, code)
    if settings.DEBUG:
        print(f"[SMS OTP] {phone} -> {code}")
    return otp


def resolve_attribution_from_session(session):
    """Sessiyadagi referal va partnyor kodlaridan obyektlarni topadi."""
    referred_by = None
    partner = None

    ref_code = session.get("referral_code")
    if ref_code:
        referred_by = User.objects.filter(referral_code__iexact=ref_code).first()

    partner_code = session.get("partner_code")
    if partner_code:
        from apps.partners.models import Partner

        partner = Partner.objects.filter(
            code__iexact=partner_code, status=Partner.Status.APPROVED
        ).first()

    return referred_by, partner


@transaction.atomic
def register_or_get_user(phone: str, full_name: str = "", region=None, session=None, password: str = None):
    """Telefon bo'yicha foydalanuvchi yaratadi yoki topadi.
    referred_by va partner FAQAT yangi ro'yxatdan o'tishda yoziladi."""
    phone = normalize_phone(phone)
    user = User.objects.filter(phone=phone).first()
    created = False
    if user is None:
        created = True
        referred_by, partner = (None, None)
        if session is not None:
            referred_by, partner = resolve_attribution_from_session(session)

        parts = (full_name or "").strip().split(" ", 1)
        first_name = parts[0] if parts and parts[0] else ""
        last_name = parts[1] if len(parts) > 1 else ""

        user = User.objects.create_user(
            phone=phone,
            password=password,
            first_name=first_name,
            last_name=last_name,
            region=region,
            referred_by=referred_by,
            partner=partner,
        )
    return user, created


@transaction.atomic
def verify_otp_and_login(request, phone: str, code: str, full_name: str = "", region=None):
    phone = normalize_phone(phone)
    otp = PhoneOTP.objects.filter(phone=phone, is_used=False).order_by("-created_at").first()
    if otp is None:
        raise ValidationError("Tasdiqlash kodi topilmadi. Avval kod so'rang.")
    if otp.is_expired():
        raise ValidationError("Kod muddati tugagan. Yangi kod so'rang.")

    max_attempts = getattr(settings, "SMS_OTP_MAX_ATTEMPTS", 5)
    if otp.attempts >= max_attempts:
        raise ValidationError("Urinishlar soni tugadi. Yangi kod so'rang.")

    if otp.code != (code or "").strip():
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        remaining = max_attempts - otp.attempts
        raise ValidationError(f"Kod noto'g'ri. Qolgan urinishlar: {remaining}")

    otp.is_used = True
    otp.save(update_fields=["is_used"])

    user, created = register_or_get_user(
        phone=phone,
        full_name=full_name,
        region=region,
        session=request.session,
    )
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return user, created

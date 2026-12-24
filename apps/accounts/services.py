import logging
import secrets
from datetime import date, timedelta
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext as _
from apps.core.utils import get_client_ip
from .models import OTPBlockedIP, PhoneOTP, normalize_phone

logger = logging.getLogger(__name__)
User = get_user_model()
# Ro'yxatdan o'tish uchun minimal yosh chegarasi (14+)
MIN_REGISTRATION_AGE = 14


def calculate_age(birth_date: date, today: date | None = None) -> int:
    """Tug'ilgan sanaga ko'ra to'liq yoshni (kabisa yillarini hisobga olib) qaytaradi."""
    ref = today or timezone.localdate()
    return ref.year - birth_date.year - ((ref.month, ref.day) < (birth_date.month, birth_date.day))


def get_min_registration_age() -> int:
    """Ro'yxatdan o'tish uchun minimal yosh chegarasini qaytaradi (standart: 14)."""
    return int(getattr(settings, "MIN_REGISTRATION_AGE", MIN_REGISTRATION_AGE))


def validate_registration_birth_date(raw_value: str | date | None) -> date:
    """Tug'ilgan sanani tekshiradi; minimal yoshdan (14+) kichik bo'lsa ValidationError ko'taradi."""
    min_age = get_min_registration_age()
    if isinstance(raw_value, date):
        birth_date = raw_value
    else:
        text = (raw_value or "").strip()
        if not text:
            raise ValidationError(_("Iltimos, tug'ilgan sanangizni kiriting."))
        try:
            birth_date = date.fromisoformat(text)
        except ValueError as exc:
            raise ValidationError(_("Tug'ilgan sana formati noto'g'ri.")) from exc

    today = timezone.localdate()
    if birth_date > today:
        raise ValidationError(_("Tug'ilgan sana kelajakda bo'lishi mumkin emas."))
    if birth_date.year < today.year - 120:
        raise ValidationError(_("Iltimos, haqiqiy tug'ilgan sanangizni kiriting."))

    if calculate_age(birth_date, today=today) < min_age:
        raise ValidationError(
            _(
                "O'zbekiston qonunchiligiga ko'ra, ro'yxatdan o'tish uchun kamida %(age)s yoshda "
                "bo'lishingiz kerak."
            )
            % {"age": min_age}
        )
    return birth_date


def generate_otp_code() -> str:
    """DEBUG rejimida barcha SMS kodlar settings.DEBUG_OTP_CODE (123466) bo'ladi."""
    if getattr(settings, "DEBUG", False):
        return str(getattr(settings, "DEBUG_OTP_CODE", "123466"))
    return f"{secrets.randbelow(900000) + 100000}"


def get_active_ip_block(ip: str | None) -> OTPBlockedIP | None:
    """IP manzil hozirda OTP bo'yicha bloklanganligini tekshiradi."""
    if not ip:
        return None
    return (
        OTPBlockedIP.objects.filter(ip=ip, blocked_until__gt=timezone.now())
        .order_by("-blocked_until")
        .first()
    )


def _format_block_error(block: OTPBlockedIP) -> str:
    remaining_seconds = max(1, int((block.blocked_until - timezone.now()).total_seconds()))
    remaining_minutes = max(1, -(-remaining_seconds // 60))
    return _(
        "Ko'p noto'g'ri urinish sababli IP manzilingiz vaqtincha bloklangan. "
        "%(minutes)s daqiqadan keyin qayta urinib ko'ring."
    ) % {"minutes": remaining_minutes}


def block_ip_for_otp(
    ip: str | None,
    minutes: int | None = None,
    reason: str = "SMS kod urinishlari limiti tugadi",
) -> OTPBlockedIP | None:
    """Urinishlar tugaganda IP manzilni belgilangan daqiqaga (standart: 30) bloklaydi."""
    if not ip:
        return None
    block_minutes = minutes if minutes is not None else getattr(settings, "SMS_OTP_BLOCK_MINUTES", 30)
    until = timezone.now() + timedelta(minutes=block_minutes)
    return OTPBlockedIP.objects.create(ip=ip, blocked_until=until, reason=reason)


def get_resend_wait_seconds(phone: str) -> int:
    """Qayta SMS yuborishgacha qolgan soniyani qaytaradi (0 bo'lsa hozir yuborish mumkin)."""
    phone = normalize_phone(phone)
    rate_limit = getattr(settings, "SMS_RATE_LIMIT_SECONDS", 120)
    last_otp = PhoneOTP.objects.filter(phone=phone).order_by("-created_at").first()
    if not last_otp:
        return 0
    elapsed = (timezone.now() - last_otp.created_at).total_seconds()
    return max(0, int(rate_limit - elapsed + 0.999))


def send_otp(phone: str, ip: str | None = None) -> PhoneOTP:
    active_block = get_active_ip_block(ip)
    if active_block:
        raise ValidationError(_format_block_error(active_block))

    phone = normalize_phone(phone)
    now = timezone.now()

    # 1. Shu raqamga 30 daqiqa ichida ko'pi bilan 3 ta SMS limiti (is_used dan qat'i nazar)
    limit_count = getattr(settings, "SMS_PHONE_LIMIT_COUNT", 3)
    limit_minutes = getattr(settings, "SMS_PHONE_LIMIT_MINUTES", 30)
    window_start = now - timedelta(minutes=limit_minutes)
    recent_otps = list(
        PhoneOTP.objects.filter(phone=phone, created_at__gte=window_start)
        .order_by("created_at")
    )
    if len(recent_otps) >= limit_count:
        oldest_expires_at = recent_otps[0].created_at + timedelta(minutes=limit_minutes)
        wait_seconds = max(1, int((oldest_expires_at - now).total_seconds()))
        wait_minutes = max(1, -(-wait_seconds // 60))
        raise ValidationError(
            _(
                "Bu raqamga %(limit_minutes)s daqiqa ichida ko'pi bilan %(limit_count)s ta SMS yuborish mumkin. "
                "%(wait_minutes)s daqiqadan keyin qayta urinib ko'ring."
            )
            % {
                "limit_minutes": limit_minutes,
                "limit_count": limit_count,
                "wait_minutes": wait_minutes,
            }
        )

    # 2. Har SMS dan keyin 2 daqiqa (120 soniya) kutish limiti
    rate_limit = getattr(settings, "SMS_RATE_LIMIT_SECONDS", 120)
    wait_sec = get_resend_wait_seconds(phone)
    if wait_sec > 0:
        mins, secs = divmod(wait_sec, 60)
        wait_label = f"{mins}:{secs:02d}" if mins else _("%(secs)s soniya") % {"secs": secs}
        raise ValidationError(
            _("Kod allaqachon yuborilgan. %(wait_label)sdan keyin qayta urinib ko'ring.")
            % {"wait_label": wait_label}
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
def register_or_get_user(
    phone: str,
    full_name: str = "",
    first_name: str = "",
    last_name: str = "",
    birth_date: date | None = None,
    region=None,
    session=None,
    password: str = None,
    terms_accepted_at=None,
    terms_accepted_ip: str | None = None,
    terms_user_agent: str = "",
):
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

        if not first_name and not last_name and full_name:
            parts = (full_name or "").strip().split(" ", 1)
            first_name = parts[0] if parts and parts[0] else ""
            last_name = parts[1] if len(parts) > 1 else ""

        user = User.objects.create_user(
            phone=phone,
            password=password,
            first_name=(first_name or "").strip(),
            last_name=(last_name or "").strip(),
            birth_date=birth_date,
            region=region,
            referred_by=referred_by,
            partner=partner,
            terms_accepted_at=terms_accepted_at,
            terms_accepted_ip=terms_accepted_ip,
            terms_user_agent=(terms_user_agent or "")[:300],
        )
    return user, created


def verify_otp_code(phone: str, code: str, ip: str | None = None) -> PhoneOTP:
    """SMS kodini tekshiradi.
    Muhim: bu funksiya @transaction.atomic bilan o'ralmaydi — aks holda
    ValidationError chiqqanda attempts+=1 va OTPBlockedIP rollback bo'lib ketadi."""
    active_block = get_active_ip_block(ip)
    if active_block:
        raise ValidationError(_format_block_error(active_block))

    phone = normalize_phone(phone)
    otp = PhoneOTP.objects.filter(phone=phone, is_used=False).order_by("-created_at").first()
    if otp is None:
        raise ValidationError(_("Tasdiqlash kodi topilmadi. Avval kod so'rang."))
    if otp.is_expired():
        raise ValidationError(_("Kod muddati tugagan. Yangi kod so'rang."))

    max_attempts = getattr(settings, "SMS_OTP_MAX_ATTEMPTS", 5)
    block_minutes = getattr(settings, "SMS_OTP_BLOCK_MINUTES", 30)

    if otp.attempts >= max_attempts:
        otp.is_used = True
        otp.save(update_fields=["is_used"])
        block_ip_for_otp(ip, minutes=block_minutes)
        raise ValidationError(
            _("Urinishlar soni tugadi. IP manzilingiz %(minutes)s daqiqaga bloklandi.")
            % {"minutes": block_minutes}
        )

    if otp.code != (code or "").strip():
        otp.attempts += 1
        remaining = max_attempts - otp.attempts
        if remaining <= 0:
            # Urinishlar tugadi: OTP yopiladi va IP 30 daqiqaga bloklanadi
            otp.is_used = True
            otp.save(update_fields=["attempts", "is_used"])
            block_ip_for_otp(ip, minutes=block_minutes)
            raise ValidationError(
                _("Urinishlar soni tugadi. IP manzilingiz %(minutes)s daqiqaga bloklandi.")
                % {"minutes": block_minutes}
            )
        otp.save(update_fields=["attempts"])
        raise ValidationError(
            _("Kod noto'g'ri. Qolgan urinishlar: %(remaining)s") % {"remaining": remaining}
        )

    otp.is_used = True
    otp.save(update_fields=["is_used"])
    return otp


@transaction.atomic
def complete_registration(
    request,
    phone: str,
    first_name: str,
    last_name: str,
    birth_date: date | str | None = None,
    region=None,
    accept_terms: bool = False,
):
    """OTP va yosh chegarasi tasdiqlangandan keyin ism, familiya, tug'ilgan sana va rozilik bilan akkaunt yaratadi."""
    phone = normalize_phone(phone)
    first_name = (first_name or "").strip()
    last_name = (last_name or "").strip()

    # Yosh chegarasi server tomonida qayta tekshiriladi (bosqichni chetlab o'tishning oldini olish uchun)
    validated_birth_date = validate_registration_birth_date(birth_date)

    if not first_name or not last_name:
        raise ValidationError(_("Iltimos, ism va familiyangizni to'liq kiriting."))
    if not accept_terms:
        raise ValidationError(
            _("Ro'yxatdan o'tish uchun Maxfiylik siyosati va Foydalanish shartlariga rozilik bildiring.")
        )

    existing = User.objects.filter(phone=phone).first()
    if existing and (existing.is_staff or existing.is_superuser):
        raise ValidationError(_("Bu telefon raqam bilan ushbu saytga kirish mumkin emas."))

    user, created = register_or_get_user(
        phone=phone,
        first_name=first_name,
        last_name=last_name,
        birth_date=validated_birth_date,
        region=region,
        session=request.session,
        terms_accepted_at=timezone.now(),
        terms_accepted_ip=get_client_ip(request),
        terms_user_agent=(request.META.get("HTTP_USER_AGENT", "") or "")[:300],
    )
    login(request, user, backend="apps.accounts.backends.CustomerAuthBackend")
    request.session["_site_role"] = getattr(request, "site_role", "public")
    return user, created


def verify_otp_and_login(request, phone: str, code: str, full_name: str = "", region=None):
    phone = normalize_phone(phone)
    ip = get_client_ip(request)
    verify_otp_code(phone, code, ip=ip)

    user, created = register_or_get_user(
        phone=phone,
        full_name=full_name,
        region=region,
        session=request.session,
    )
    if user.is_staff or user.is_superuser:
        raise ValidationError(_("Bu telefon raqam bilan ushbu saytga kirish mumkin emas."))
    login(request, user, backend="apps.accounts.backends.CustomerAuthBackend")
    request.session["_site_role"] = getattr(request, "site_role", "public")
    return user, created

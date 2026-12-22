"""Admin/xodim uchun terminal orqali 2FA (TOTP) ulash buyrug'i.

Foydalanish:
    python manage.py setup_admin_2fa +998901234567
"""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import normalize_phone
from apps.backoffice.services import ensure_default_roles, get_or_create_staff_profile, log_audit
from apps.backoffice.totp import build_otpauth_uri, generate_totp_secret, verify_totp_code

User = get_user_model()


def interactive_bind_2fa(user, stdout, style, input_fn=input, max_attempts: int = 5) -> bool:
    """Berilgan xodimga bitta doimiy TOTP maxfiy kalitini terminalda tasdiqlab ulaydi."""
    ensure_default_roles()
    profile = get_or_create_staff_profile(user)
    secret = generate_totp_secret()
    uri = build_otpauth_uri(secret, user.phone, issuer="KeshbekMarket Admin")

    stdout.write("")
    stdout.write(style.WARNING("=== Admin 2FA (ikkiboshqichli himoya) sozlash ==="))
    stdout.write(f"Telefon raqam : {user.phone}")
    stdout.write(f"Maxfiy kalit  : {style.SUCCESS(secret)}")
    stdout.write(f"otpauth URI   : {uri}")
    stdout.write("Ushbu kalitni Google Authenticator yoki Authy ilovasiga kiriting.")
    stdout.write("(Bu kalit saytda ko'rsatilmaydi — faqat shu terminalda bir marta chiqadi.)")
    stdout.write("")

    for attempt in range(1, max_attempts + 1):
        code = (input_fn(f"Ilovadagi 6 raqamli kodni kiriting ({attempt}/{max_attempts}): ") or "").strip()
        if verify_totp_code(secret, code):
            profile.totp_secret = secret
            profile.totp_enabled = True
            profile.save(update_fields=["totp_secret", "totp_enabled"])
            log_audit(
                actor=user,
                action="2fa_enabled_cli",
                object_type="staff_profile",
                object_id=profile.pk,
                object_repr=user.phone,
            )
            stdout.write(style.SUCCESS(f"2FA muvaffaqiyatli ulandi: {user.phone}"))
            return True
        stdout.write(style.ERROR("Kod noto'g'ri, qaytadan urinib ko'ring."))

    stdout.write(style.ERROR("2FA ulanmadi (urinishlar tugadi). Keyinroq: manage.py setup_admin_2fa <telefon>"))
    return False


class Command(BaseCommand):
    help = "Mavjud admin/xodim akkauntiga terminal orqali doimiy 2FA (TOTP) ulaydi."

    def add_arguments(self, parser):
        parser.add_argument("phone", type=str, help="Admin telefon raqami (masalan: +998901234567)")
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Agar 2FA allaqachon ulangan bo'lsa, yangi kalit bilan almashtirish.",
        )

    def handle(self, *args, **options):
        phone = normalize_phone(options["phone"])
        user = User.objects.filter(phone=phone).first()
        if user is None:
            raise CommandError(f"Foydalanuvchi topilmadi: {phone}")
        if not (user.is_staff or user.is_superuser):
            raise CommandError("2FA faqat admin/xodim akkauntlari uchun mo'ljallangan.")

        profile = get_or_create_staff_profile(user)
        if profile.totp_enabled and not options["reset"]:
            raise CommandError(
                f"{phone} uchun 2FA allaqachon ulangan. Yangilash uchun --reset bayrog'idan foydalaning."
            )

        interactive_bind_2fa(user, self.stdout, self.style)

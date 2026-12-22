"""Standart createsuperuser buyrug'ini kengaytiradi:
superadmin yaratilgandan so'ng darhol terminalda 2FA (TOTP) maxfiy kalitini chiqarib,
6 raqamli kod bilan tasdiqlab shu paytning o'zida ulab qo'yadi.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.management.commands.createsuperuser import Command as BaseCreateSuperuserCommand

from apps.accounts.models import normalize_phone
from apps.backoffice.services import ensure_default_roles, get_or_create_staff_profile, log_audit
from apps.backoffice.totp import build_otpauth_uri, generate_totp_secret, verify_totp_code

User = get_user_model()


def interactive_bind_2fa(user, stdout, style, input_fn=input, max_attempts: int = 5) -> bool:
    """Superuser yaratilganda bitta doimiy TOTP maxfiy kalitini terminalda tasdiqlab ulaydi."""
    ensure_default_roles()
    profile = get_or_create_staff_profile(user)
    secret = generate_totp_secret()
    uri = build_otpauth_uri(secret, user.phone, issuer="KeshbekMarket Admin")

    stdout.write("")
    stdout.write(style.WARNING("=== Admin 2FA (ikki bosqichli himoya) sozlash ==="))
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

    stdout.write(style.ERROR("2FA ulanmadi (urinishlar tugadi)."))
    return False


class Command(BaseCreateSuperuserCommand):
    help = "Superuser yaratadi va darhol terminal orqali 2FA (TOTP) ulaydi."

    def handle(self, *args, **options):
        before_ids = set(User.objects.filter(is_superuser=True).values_list("pk", flat=True))
        super().handle(*args, **options)

        # --noinput (avtomatik skriptlar/CI) rejimida interaktiv 2FA so'ralmaydi
        if not options.get("interactive", True):
            return

        new_user = None
        phone_opt = options.get("phone")
        if phone_opt:
            new_user = User.objects.filter(phone=normalize_phone(phone_opt), is_superuser=True).first()
        if new_user is None:
            new_user = (
                User.objects.filter(is_superuser=True)
                .exclude(pk__in=before_ids)
                .order_by("-pk")
                .first()
            )
        if new_user is not None:
            try:
                bound = interactive_bind_2fa(new_user, self.stdout, self.style)
            except (KeyboardInterrupt, EOFError):
                bound = False
                self.stdout.write("")
            if not bound:
                # Yarim yaratilgan (2FA ulanmagan) superadmin bazada qolib ketmasin
                phone_label = new_user.phone
                new_user.delete()
                self.stdout.write(
                    self.style.WARNING(
                        f"Bekor qilindi — {phone_label} saqlanmadi. Qaytadan `createsuperuser` bajarishingiz mumkin."
                    )
                )

"""Standart createsuperuser buyrug'ini kengaytiradi:
superadmin yaratilgandan so'ng darhol terminalda 2FA (TOTP) kalitini chiqarib,
6 raqamli kod bilan tasdiqlab ulab qo'yadi (saytda 2FA setup sahifasi bo'lmaydi).
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.management.commands.createsuperuser import Command as BaseCreateSuperuserCommand

from apps.accounts.models import normalize_phone
from .setup_admin_2fa import interactive_bind_2fa

User = get_user_model()


class Command(BaseCreateSuperuserCommand):
    help = "Superuser yaratadi va darhol terminal orqali 2FA (TOTP) ulashni taklif qiladi."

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
            interactive_bind_2fa(new_user, self.stdout, self.style)

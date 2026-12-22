from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from apps.accounts.models import normalize_phone

User = get_user_model()


class CustomerAuthBackend(ModelBackend):
    """Mijozlar va partnyorlar sayti uchun backend.
    Xodim/admin akkauntlariga bu backend orqali kirishga ruxsat berilmaydi."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        site_role = getattr(request, "site_role", "public") if request else "public"
        if site_role == "admin":
            return None
        phone = normalize_phone(username or kwargs.get("phone") or "")
        if not phone:
            return None
        user = User.objects.filter(phone=phone).first()
        if user is None:
            return None
        if user.is_staff or user.is_superuser:
            return None
        if password is not None and not user.check_password(password):
            return None
        return user if self.user_can_authenticate(user) else None

    def get_user(self, user_id):
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
        if not self.user_can_authenticate(user):
            return None
        if user.is_staff or user.is_superuser:
            return None
        return user


class StaffAuthBackend(ModelBackend):
    """adm.keshbekmarket.uz uchun backend.
    Faqat faol xodim/superadmin akkauntlariga ruxsat beradi."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        site_role = getattr(request, "site_role", None) if request else None
        if site_role is not None and site_role != "admin":
            return None
        phone = normalize_phone(username or kwargs.get("phone") or "")
        if not phone or not password:
            return None
        user = User.objects.filter(phone=phone).first()
        if user is None:
            User().set_password(password)  # timing attack himoyasi
            return None
        if not (user.is_staff or user.is_superuser):
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

    def get_user(self, user_id):
        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
        if not self.user_can_authenticate(user):
            return None
        if not (user.is_staff or user.is_superuser):
            return None
        return user

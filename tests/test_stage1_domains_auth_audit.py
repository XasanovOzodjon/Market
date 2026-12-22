import pytest
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.test import override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.accounts.services import send_otp
from apps.backoffice.models import AuditLog, Role, StaffProfile
from apps.backoffice.services import ensure_default_roles, log_audit, user_has_perm
from apps.backoffice.totp import generate_totp_secret, get_totp_code

PUBLIC_HOST = "keshbekmarket.local"
ADMIN_HOST = "adm.keshbekmarket.local"
PARTNER_HOST = "partner.keshbekmarket.local"


@pytest.fixture
def stage1_users(db):
    ensure_default_roles()
    superadmin = User.objects.create_superuser(phone="+998901000001", password="StrongPassword123!")
    operator = User.objects.create_user(
        phone="+998901000002", password="OperatorPassword123!", is_staff=True
    )
    StaffProfile.objects.create(user=operator, role=Role.objects.get(code="operator"))
    customer = User.objects.create_user(phone="+998901000003", password="CustomerPassword123!")
    return {"superadmin": superadmin, "operator": operator, "customer": customer}


def test_host_only_cookies_and_argon2_hasher(stage1_users):
    assert settings.SESSION_COOKIE_DOMAIN is None
    assert settings.CSRF_COOKIE_DOMAIN is None
    assert stage1_users["superadmin"].password.startswith("argon2$")


def test_username_regex_fix(db):
    u = User.objects.create_user(phone="+998905556677")
    assert u.username == "u_998905556677"


def test_domain_urlconf_separation(client, stage1_users):
    # Public: catalog OK, admin/dashboard/audit 404
    assert client.get("/", HTTP_HOST=PUBLIC_HOST).status_code == 200
    assert client.get("/admin/", HTTP_HOST=PUBLIC_HOST).status_code == 404
    assert client.get("/dashboard/", HTTP_HOST=PUBLIC_HOST).status_code == 404
    assert client.get("/audit/", HTTP_HOST=PUBLIC_HOST).status_code == 404

    # Admin: /login/ OK, public /cart/ 404
    assert client.get("/login/", HTTP_HOST=ADMIN_HOST).status_code == 200
    assert client.get("/cart/", HTTP_HOST=ADMIN_HOST).status_code == 404

    # Partner: /login/ OK, admin /audit/ and public /cart/ 404
    assert client.get("/login/", HTTP_HOST=PARTNER_HOST).status_code == 200
    assert client.get("/audit/", HTTP_HOST=PARTNER_HOST).status_code == 404
    assert client.get("/cart/", HTTP_HOST=PARTNER_HOST).status_code == 404


def test_public_login_and_base_have_no_admin_hints(client, stage1_users):
    resp = client.get("/accounts/login/", HTTP_HOST=PUBLIC_HOST)
    body = resp.content.decode("utf-8").lower()
    assert resp.status_code == 200
    assert "password_login" not in body
    assert "admin sifatida" not in body
    assert "xodimlar uchun" not in body
    assert "/admin/" not in body


def test_customer_cannot_login_to_admin(client, stage1_users):
    resp = client.post(
        "/login/",
        {"phone": stage1_users["customer"].phone, "password": "CustomerPassword123!"},
        HTTP_HOST=ADMIN_HOST,
    )
    assert resp.status_code == 401
    assert AuditLog.objects.filter(action="login_failed", object_repr=stage1_users["customer"].phone).exists()


def test_staff_cannot_login_to_public_via_otp(client, stage1_users):
    otp = send_otp(stage1_users["superadmin"].phone)
    resp = client.post(
        "/accounts/login/",
        {
            "action": "verify_otp",
            "phone": stage1_users["superadmin"].phone,
            "code": otp.code,
        },
        HTTP_HOST=PUBLIC_HOST,
    )
    # Not redirected to cabinet; remains anonymous
    assert resp.status_code == 200
    assert "_auth_user_id" not in client.session


def test_admin_2fa_setup_is_cli_only_and_verify_flow_with_8h_session(client, stage1_users):
    from io import StringIO
    from django.core.management.base import OutputWrapper
    from django.core.management.color import no_style
    from apps.backoffice.management.commands.createsuperuser import interactive_bind_2fa
    from apps.backoffice.totp import get_totp_code

    staff = stage1_users["superadmin"]

    # 1. Saytda /2fa/setup/ umuman yo'q (404)
    assert client.get("/2fa/setup/", HTTP_HOST=ADMIN_HOST).status_code == 404

    # 2. 2FA terminal orqali ulanmagan admin /login/ da bloklanadi (403)
    blocked = client.post(
        "/login/",
        {"phone": staff.phone, "password": "StrongPassword123!"},
        HTTP_HOST=ADMIN_HOST,
    )
    assert blocked.status_code == 403
    assert "createsuperuser" in blocked.content.decode("utf-8")
    assert client.get("/", HTTP_HOST=ADMIN_HOST).status_code == 302

    # 3. Terminal (createsuperuser / setup_admin_2fa) orqali doimiy bitta kalit ulash
    buf = StringIO()
    out = OutputWrapper(buf)
    captured_secret = {}

    def fake_input(_prompt):
        # Chiqishdan maxfiy kalitni olamiz va to'g'ri 6 raqamli kodni qaytaramiz
        for line in buf.getvalue().splitlines():
            if line.startswith("Maxfiy kalit"):
                captured_secret["val"] = line.split(":", 1)[1].strip()
        return get_totp_code(captured_secret["val"])

    assert interactive_bind_2fa(staff, out, no_style(), input_fn=fake_input) is True
    secret = captured_secret["val"]
    assert AuditLog.objects.filter(action="2fa_enabled_cli", object_repr=staff.phone).exists()

    # 4. Endi har safar adm. ga kirishda: telefon + parol -> /2fa/ (6 raqamli kod)
    r1 = client.post(
        "/login/",
        {"phone": staff.phone, "password": "StrongPassword123!"},
        HTTP_HOST=ADMIN_HOST,
    )
    assert r1.status_code == 302
    assert r1.url == reverse("backoffice:2fa_verify", urlconf="config.urls_admin")

    # Noto'g'ri kod rad etiladi
    assert client.post("/2fa/", {"code": "000000"}, HTTP_HOST=ADMIN_HOST).status_code == 401

    # To'g'ri kod -> 8 soatlik sessiya bilan kiradi
    ok = client.post("/2fa/", {"code": get_totp_code(secret)}, HTTP_HOST=ADMIN_HOST)
    assert ok.status_code == 302
    assert ok.url == "/"
    assert client.session["_site_role"] == "admin"
    assert client.session["admin_2fa_verified"] is True
    assert client.session.get_expiry_age() <= settings.ADMIN_SESSION_MAX_AGE
    assert client.get("/", HTTP_HOST=ADMIN_HOST).status_code == 200

    # Admin sessiyasini public domenda qayta ishlatib bo'lmaydi
    client.get("/", HTTP_HOST=PUBLIC_HOST)
    assert "_auth_user_id" not in client.session

    # Qayta login -> yana 2FA so'raydi
    r2 = client.post(
        "/login/",
        {"phone": staff.phone, "password": "StrongPassword123!"},
        HTTP_HOST=ADMIN_HOST,
    )
    assert r2.status_code == 302
    assert r2.url == reverse("backoffice:2fa_verify", urlconf="config.urls_admin")
    assert client.post("/2fa/", {"code": get_totp_code(secret)}, HTTP_HOST=ADMIN_HOST).status_code == 302


def test_createsuperuser_rolls_back_if_2fa_cancelled(monkeypatch, db):
    from io import StringIO
    from apps.backoffice.management.commands import createsuperuser as cmd_mod

    def fake_parent_handle(self, *args, **options):
        User.objects.create_superuser(phone="+998907778800", username="temp_admin", password="StrongPassword123!")

    def fake_interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(cmd_mod.BaseCreateSuperuserCommand, "handle", fake_parent_handle)
    monkeypatch.setattr(cmd_mod, "interactive_bind_2fa", fake_interrupt)

    cmd = cmd_mod.Command(stdout=StringIO())
    cmd.handle(interactive=True)
    assert not User.objects.filter(phone="+998907778800").exists()


def test_admin_login_rate_limit(client, stage1_users):
    for _ in range(settings.ADMIN_LOGIN_MAX_ATTEMPTS):
        resp = client.post(
            "/login/",
            {"phone": stage1_users["superadmin"].phone, "password": "wrong"},
            HTTP_HOST=ADMIN_HOST,
        )
        assert resp.status_code == 401

    locked = client.post(
        "/login/",
        {"phone": stage1_users["superadmin"].phone, "password": "StrongPassword123!"},
        HTTP_HOST=ADMIN_HOST,
    )
    assert locked.status_code == 429


@override_settings(ADMIN_ALLOWED_IPS=["10.0.0.1"])
def test_admin_ip_allowlist(client, stage1_users):
    blocked = client.get("/login/", HTTP_HOST=ADMIN_HOST, REMOTE_ADDR="192.168.1.50")
    assert blocked.status_code == 403
    allowed = client.get("/login/", HTTP_HOST=ADMIN_HOST, REMOTE_ADDR="10.0.0.1")
    assert allowed.status_code == 200


def test_rbac_permissions_and_backoffice_enforcement(client, stage1_users):
    op = stage1_users["operator"]
    sa = stage1_users["superadmin"]

    assert user_has_perm(sa, "audit", "view") is True
    assert user_has_perm(op, "orders", "edit") is True
    assert user_has_perm(op, "audit", "view") is False
    assert user_has_perm(op, "legal", "publish") is False

    # Operator with verified 2FA gets 403 on /audit/ and /roles/
    secret = generate_totp_secret()
    StaffProfile.objects.filter(user=op).update(totp_secret=secret, totp_enabled=True)
    client.force_login(op, backend="apps.accounts.backends.StaffAuthBackend")
    session = client.session
    session["_site_role"] = "admin"
    session["admin_2fa_verified"] = True
    session.save()

    assert client.get("/", HTTP_HOST=ADMIN_HOST).status_code == 200
    assert client.get("/audit/", HTTP_HOST=ADMIN_HOST).status_code == 403
    assert client.get("/roles/", HTTP_HOST=ADMIN_HOST).status_code == 403


def test_audit_log_is_immutable(stage1_users):
    entry = log_audit(
        actor=stage1_users["superadmin"],
        action="test_event",
        object_type="order",
        object_id=42,
        object_repr="Order #42",
        changes={"status": {"old": "new", "new": "paid"}},
        ip="127.0.0.1",
    )

    entry.action = "tampered"
    with pytest.raises(PermissionDenied):
        entry.save()

    with pytest.raises(PermissionDenied):
        entry.delete()

    with pytest.raises(PermissionDenied):
        AuditLog.objects.filter(pk=entry.pk).update(action="tampered")

    with pytest.raises(PermissionDenied):
        AuditLog.objects.filter(pk=entry.pk).delete()

    assert AuditLog.objects.filter(pk=entry.pk, action="test_event").exists()

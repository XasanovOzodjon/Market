from django.urls import path
from . import views

app_name = "backoffice"

urlpatterns = [
    path("", views.backoffice_home, name="home"),
    path("login/", views.admin_login, name="login"),
    path("logout/", views.admin_logout, name="logout"),
    path("2fa/", views.admin_2fa_verify, name="2fa_verify"),
    path("2fa/setup/", views.admin_2fa_setup, name="2fa_setup"),
    path("audit/", views.audit_log_list, name="audit_list"),
    path("roles/", views.role_list, name="roles"),
    path("settings/", views.site_settings_edit, name="settings"),
]

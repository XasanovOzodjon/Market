from django.urls import path
from . import faq_views, views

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
    # FAQ boshqaruv paneli
    path("faq/", faq_views.faq_dashboard, name="faq_dashboard"),
    path("faq/items/", faq_views.faq_item_list, name="faq_item_list"),
    path("faq/items/new/", faq_views.faq_item_edit, name="faq_item_create"),
    path("faq/items/<int:item_id>/edit/", faq_views.faq_item_edit, name="faq_item_edit"),
    path("faq/items/<int:item_id>/revisions/", faq_views.faq_item_revisions, name="faq_item_revisions"),
    path("faq/items/<int:item_id>/delete/", faq_views.faq_item_delete, name="faq_item_delete"),
    path("faq/preview/", faq_views.faq_preview, name="faq_preview"),
    path("faq/categories/", faq_views.faq_category_list, name="faq_categories"),
    path("faq/categories/<int:category_id>/delete/", faq_views.faq_category_delete, name="faq_category_delete"),
    path("faq/feedback/", faq_views.faq_feedback_list, name="faq_feedback"),
    path("faq/export/", faq_views.faq_export_csv, name="faq_export"),
    path("faq/seed/", faq_views.faq_run_seed, name="faq_seed"),
]

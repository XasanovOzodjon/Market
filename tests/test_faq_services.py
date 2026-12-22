from apps.faq.services import get_faq_variables, render_faq_variables


def test_render_faq_variables_replaces_only_whitelisted_values():
    rendered, unknown = render_faq_variables(
        "{{cashback_percent}}% · {{support_phone}} · {{not_allowed}}",
        {"cashback_percent": "12", "support_phone": "+998 90 000 00 00"},
    )

    assert rendered == "12% · +998 90 000 00 00 · "
    assert unknown == {"not_allowed"}


def test_render_faq_variables_keeps_unconfigured_whitelisted_variables_blank():
    rendered, unknown = render_faq_variables("Muddat: {{return_days}} kun")

    assert rendered == "Muddat:  kun"
    assert unknown == set()


def test_faq_variable_defaults_follow_project_settings():
    values = get_faq_variables()

    assert values["cashback_percent"] == "10"
    assert values["cashback_hold_days"] == "7"
    assert values["cashback_expire_months"] == "6"
    assert values["partner_percent"] == "7"

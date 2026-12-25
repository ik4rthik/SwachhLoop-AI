"""The landing page leads every visitor to the right sign-in."""

import pytest
from streamlit.testing.v1 import AppTest


def _landing_script() -> None:
    from frontend.pages import landing

    landing.render()


@pytest.mark.parametrize(
    ("button", "hint"),
    [
        ("landing_top_login_btn", None),
        ("landing_report_btn", "citizen"),
        ("role_cta_citizen", "citizen"),
        ("role_cta_cleaner", "cleaner"),
        ("role_cta_municipal_staff", "municipal_staff"),
        ("role_cta_admin", "admin"),
    ],
)
def test_landing_buttons_open_sign_in(button: str, hint: str | None) -> None:
    app = AppTest.from_function(_landing_script).run()
    assert not app.exception

    app.button(key=button).click().run()

    assert app.session_state["current_page_root"] == "login"
    assert ("login_hint_role" in app.session_state) == (hint is not None)
    if hint:
        assert app.session_state["login_hint_role"] == hint


def test_landing_markup_is_never_shown_as_code() -> None:
    """Markdown turns indented or blank-line-separated HTML into visible code."""
    app = AppTest.from_function(_landing_script).run()
    assert app.markdown
    for block in app.markdown:
        assert block.value.startswith("<")
        assert "\n" not in block.value


def test_contact_details_appear_only_when_configured(monkeypatch) -> None:
    def footer() -> str:
        app = AppTest.from_function(_landing_script).run()
        return next(m.value for m in app.markdown if 'id="contact"' in m.value)

    monkeypatch.delenv("CONTACT_EMAIL", raising=False)
    monkeypatch.delenv("CONTACT_PHONE", raising=False)
    assert "Contact us" not in footer()
    assert "8078066060" in footer()
    monkeypatch.setenv("CONTACT_EMAIL", "hello@example.com")
    assert 'href="mailto:hello@example.com"' in footer()


def test_landing_page_says_what_si_means() -> None:
    app = AppTest.from_function(_landing_script).run()
    assert any("SwachhLoop SI (Super Intelligence)" in m.value for m in app.markdown)


def test_landing_deadlines_match_the_real_ones() -> None:
    from backend.core.config import Settings
    from frontend.pages.landing import TIMES

    fields = Settings.model_fields
    assert [t for t, _ in TIMES] == [
        f"{fields['cleanup_deadline_hours'].default} hours",
        f"{fields['dead_animal_deadline_hours'].default} hours",
        f"{fields['recheck_window_days'].default} days",
    ]


def test_terms_open_from_the_landing_page() -> None:
    app = AppTest.from_function(_landing_script).run()
    app.button(key="landing_terms_btn").click().run()
    assert not app.exception
    assert any("not a government website" in m.value for m in app.markdown if "Report honestly" in m.value)

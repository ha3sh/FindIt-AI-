from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py"


class _Response:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def _fake_get(url, **kwargs):
    return _Response([])


def _fake_post(url, **kwargs):
    return _Response([])


def test_navbar_and_hero_buttons_change_page():
    with patch("requests.get", side_effect=_fake_get), patch(
        "requests.post", side_effect=_fake_post
    ):
        at = AppTest.from_file(str(APP_PATH)).run()
        assert not at.exception
        assert at.session_state.page == "search"

        for key, expected in [
            ("nav_report", "report"),
            ("nav_about", "about"),
            ("nav_admin", "admin"),
            ("nav_signin", "signin"),
        ]:
            at.button(key=key).click().run()
            assert not at.exception
            assert at.session_state.page == expected

        at.session_state.page = "search"
        at.run()
        at.button(key="hero_report").click().run()
        assert not at.exception
        assert at.session_state.page == "report"

        at.session_state.page = "search"
        at.run()
        at.button(key="hero_about").click().run()
        assert not at.exception
        assert at.session_state.page == "about"

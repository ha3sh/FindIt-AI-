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


def _markdown_text(at):
    return "\n".join(str(m.value) for m in at.markdown)


def _open_page(page):
    with patch("requests.get", side_effect=_fake_get), patch(
        "requests.post", side_effect=_fake_post
    ):
        at = AppTest.from_file(str(APP_PATH)).run()
        at.session_state.page = page
        at.run()
        assert not at.exception
        return at


def test_about_page_shows_steps_coming_soon_and_faq():
    at = _open_page("about")
    text = _markdown_text(at)
    for step in ("Describe it", "AI compares photos", "Confirm and collect"):
        assert step in text
    assert "Coming soon" in text
    assert "Questions," in text
    assert "answered." in text


def test_contact_page_shows_three_button_labels():
    at = _open_page("contact")
    text = _markdown_text(at)
    for label in ("Send an email", "View the code", "Connect"):
        assert label in text

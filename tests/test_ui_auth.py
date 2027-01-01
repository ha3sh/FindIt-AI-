from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py"


class _Response:
    def __init__(self, payload=None, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            response = requests.Response()
            response.status_code = self.status_code
            response._content = b'{"detail": "Request failed."}'
            raise requests.HTTPError("failed", response=response)
        return None

    def json(self):
        return self._payload


def _fake_get(url, **kwargs):
    return _Response([])


def _fake_post(url, **kwargs):
    return _Response({}, status_code=204)


def _fake_patch(url, **kwargs):
    return _Response({})


def _markdown_text(at):
    return "\n".join(str(m.value) for m in at.markdown)


def test_signed_out_report_shows_signin_prompt():
    with patch("requests.get", side_effect=_fake_get), patch(
        "requests.post", side_effect=_fake_post
    ):
        at = AppTest.from_file(str(APP_PATH))
        at.session_state.page = "report"
        at.run()
        assert not at.exception
        assert "Sign in to post a found item" in _markdown_text(at)
        assert at.button(key="gate_signin")


def test_signed_in_report_shows_form():
    with patch("requests.get", side_effect=_fake_get), patch(
        "requests.post", side_effect=_fake_post
    ):
        at = AppTest.from_file(str(APP_PATH))
        at.session_state.token = "tok"
        at.session_state.username = "alice"
        at.session_state.role = "user"
        at.session_state.page = "report"
        at.run()
        assert not at.exception
        labels = [field.label for field in at.text_input]
        assert "Where did you find it?" in labels


def test_non_admin_sees_admins_only():
    with patch("requests.get", side_effect=_fake_get), patch(
        "requests.post", side_effect=_fake_post
    ):
        at = AppTest.from_file(str(APP_PATH))
        at.session_state.token = "tok"
        at.session_state.username = "alice"
        at.session_state.role = "user"
        at.session_state.page = "admin"
        at.run()
        assert not at.exception
        assert "Admins only." in _markdown_text(at)


def test_sign_out_clears_token():
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["headers"] = kwargs.get("headers")
        return _Response({}, status_code=204)

    with patch("requests.get", side_effect=_fake_get), patch(
        "requests.post", side_effect=fake_post
    ):
        at = AppTest.from_file(str(APP_PATH))
        at.session_state.token = "secret-token"
        at.session_state.username = "alice"
        at.session_state.role = "user"
        at.run()
        assert not at.exception
        at.button(key="nav_signout").click().run()
        assert not at.exception
        assert "token" not in at.session_state
        assert "username" not in at.session_state
        assert "role" not in at.session_state
        assert at.session_state.page == "search"
        assert captured["url"].endswith("/auth/logout")
        assert captured["headers"]["Authorization"] == "Bearer secret-token"

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "ui" / "streamlit_app.py"


class _Response:
    def __init__(self, payload=None, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def _items_response(items):
    def fake_get(url, **kwargs):
        return _Response(items)

    return fake_get


def _fake_post(url, **kwargs):
    return _Response({}, status_code=204)


def _fake_patch(url, **kwargs):
    return _Response({})


def _markdown_text(at):
    return "\n".join(str(m.value) for m in at.markdown)


def _make_item(item_id, status, place, note):
    return {
        "item_id": item_id,
        "image_url": f"/images/{item_id}.jpg",
        "place": place,
        "note": note,
        "status": status,
        "found_on": "2026-01-01T10:00:00",
    }


def test_report_form_shows_labels_for_signed_in_user():
    with patch("requests.get", side_effect=_items_response([])), patch(
        "requests.post", side_effect=_fake_post
    ):
        at = AppTest.from_file(str(APP_PATH))
        at.session_state.token = "tok"
        at.session_state.username = "alice"
        at.session_state.role = "user"
        at.session_state.page = "report"
        at.run()
        assert not at.exception
        text = _markdown_text(at)
        assert "REPORT A FIND" in text
        assert "Post a found item" in text
        input_labels = [field.label for field in at.text_input]
        area_labels = [field.label for field in at.text_area]
        assert "Where did you find it?" in input_labels
        assert "Details" in area_labels


def test_admin_page_shows_stat_cards():
    items = [
        _make_item(1, "unclaimed", "Library", "black bag"),
        _make_item(2, "unclaimed", "Cafeteria", "green bottle"),
        _make_item(3, "claimed", "Gym", "white charger"),
    ]
    with patch("requests.get", side_effect=_items_response(items)), patch(
        "requests.post", side_effect=_fake_post
    ), patch("requests.patch", side_effect=_fake_patch):
        at = AppTest.from_file(str(APP_PATH))
        at.session_state.token = "admin-tok"
        at.session_state.username = "admin"
        at.session_state.role = "admin"
        at.session_state.page = "admin"
        at.run()
        assert not at.exception
        text = _markdown_text(at)
        assert 'number-value">2</div><div class="number-label">Unclaimed items' in text
        assert 'number-value">1</div><div class="number-label">Claimed items' in text
        assert 'number-value">3</div><div class="number-label">All items' in text
        assert 'number-value">3</div><div class="number-label">Distinct places' in text


def test_admin_status_filter_shows_only_claimed():
    items = [
        _make_item(1, "unclaimed", "Library", "black bag"),
        _make_item(2, "claimed", "Gym", "white charger"),
    ]
    with patch("requests.get", side_effect=_items_response(items)), patch(
        "requests.post", side_effect=_fake_post
    ), patch("requests.patch", side_effect=_fake_patch):
        at = AppTest.from_file(str(APP_PATH))
        at.session_state.token = "admin-tok"
        at.session_state.username = "admin"
        at.session_state.role = "admin"
        at.session_state.page = "admin"
        at.run()
        assert not at.exception
        at.segmented_control(key="admin_status_filter").set_value("Claimed").run()
        assert not at.exception
        text = _markdown_text(at)
        assert "Gym" in text
        assert "Library" not in text

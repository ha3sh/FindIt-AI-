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


def _items_response(items):
    def fake_get(url, **kwargs):
        return _Response(items)

    return fake_get


def _fake_post(url, **kwargs):
    return _Response([])


def _markdown_text(at):
    return "\n".join(str(m.value) for m in at.markdown)


def _make_item(item_id, status, place):
    return {
        "item_id": item_id,
        "image_url": f"/images/{item_id}.jpg",
        "place": place,
        "note": f"note {item_id}",
        "status": status,
        "found_on": "2026-01-01T10:00:00",
    }


def test_live_numbers_show_counts():
    items = [
        _make_item(1, "unclaimed", "Library"),
        _make_item(2, "unclaimed", "Library"),
        _make_item(3, "unclaimed", "Cafeteria"),
        _make_item(4, "claimed", "Gym"),
    ]
    with patch("requests.get", side_effect=_items_response(items)), patch(
        "requests.post", side_effect=_fake_post
    ):
        at = AppTest.from_file(str(APP_PATH)).run()
        assert not at.exception
        text = _markdown_text(at)
        assert "LIVE NUMBERS" in text
        assert "The board, " in text
        assert "right now." in text
        assert 'number-value">3</div><div class="number-label">Unclaimed items' in text
        assert 'number-value">1</div><div class="number-label">Claimed items' in text
        assert 'number-value">4</div><div class="number-label">All items' in text
        assert 'number-value">3</div><div class="number-label">Distinct places' in text
        assert "In our 30-photo test, the right item was in the top 3 every time." in text


def test_empty_board_shows_empty_state():
    with patch("requests.get", side_effect=_items_response([])), patch(
        "requests.post", side_effect=_fake_post
    ):
        at = AppTest.from_file(str(APP_PATH)).run()
        assert not at.exception
        text = _markdown_text(at)
        assert "Nothing here yet. Be the first to post a found item." in text
        assert at.button(key="empty_report")
        at.button(key="empty_report").click().run()
        assert not at.exception
        assert at.session_state.page == "report"


def test_chip_click_fills_search_text_area():
    with patch("requests.get", side_effect=_items_response([])), patch(
        "requests.post", side_effect=_fake_post
    ):
        at = AppTest.from_file(str(APP_PATH)).run()
        assert not at.exception
        at.button(key="chip_0").click().run()
        assert not at.exception
        assert at.text_area(key="search_description").value == "a black backpack"

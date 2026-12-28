import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import db
from app.embedding import embed_text
from app.main import app
from app.preprocess import clean, expand


def _png_bytes(color=(30, 120, 200)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (224, 224), color=color).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FINDIT_DB", str(tmp_path / "findit.db"))
    monkeypatch.setenv("FINDIT_IMAGES", str(tmp_path / "images"))
    monkeypatch.setenv("FINDIT_ADMIN_USER", "testadmin")
    monkeypatch.setenv("FINDIT_ADMIN_PASSWORD", "adminpass123")
    db.init_db()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def user_headers(client):
    resp = client.post(
        "/auth/signup",
        json={
            "email": "user@example.com",
            "username": "testuser",
            "password": "password123",
            "confirm_password": "password123",
        },
    )
    assert resp.status_code == 201
    login = client.post(
        "/auth/login", json={"login": "testuser", "password": "password123"}
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['token']}"}


@pytest.fixture()
def admin_headers(client):
    login = client.post(
        "/auth/login", json={"login": "testadmin", "password": "adminpass123"}
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['token']}"}


def _post_found(client, headers, **overrides):
    payload = {
        "files": {"image": ("found.png", _png_bytes(), "image/png")},
        "data": {"place": "Library", "note": "black bag"},
    }
    payload.update(overrides)
    return client.post("/found", headers=headers, **payload)


def test_found_then_search_returns_item(client, user_headers):
    """TC-03"""
    found = _post_found(client, user_headers)
    assert found.status_code == 200
    item_id = found.json()["item_id"]

    response = client.post("/search", json={"description": "a black bag", "k": 5})

    assert response.status_code == 200
    results = response.json()
    assert [result["item_id"] for result in results] == [item_id]


def test_search_empty_db_returns_empty_list(client):
    """TC-05"""
    response = client.post("/search", json={"description": "a black bag", "k": 5})

    assert response.status_code == 200
    assert response.json() == []


def test_txt_upload_returns_400(client, user_headers):
    """TC-06"""
    response = client.post(
        "/found",
        files={"image": ("notes.txt", b"not an image", "text/plain")},
        data={"place": "Cafe", "note": "text file"},
        headers=user_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"]


def test_text_bytes_as_png_returns_400_without_saved_file(client, user_headers, tmp_path):
    response = client.post(
        "/found",
        files={"image": ("fake.png", b"this is not really a png", "image/png")},
        data={"place": "Cafe", "note": "fake png"},
        headers=user_headers,
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "File is not a valid image."
    images_dir = tmp_path / "images"
    assert list(images_dir.iterdir()) == []


def test_items_response_has_image_url_and_no_image_path(client, user_headers):
    _post_found(client, user_headers)

    response = client.get("/items")

    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    assert items[0]["image_url"].startswith("/images/")
    assert "image_path" not in items[0]


def test_search_place_filters_before_ranking(client, user_headers):
    library_id = _post_found(
        client, user_headers, data={"place": "Library", "note": "black bag"}
    ).json()["item_id"]
    cafe_id = _post_found(
        client, user_headers, data={"place": "Cafe", "note": "black bag"}
    ).json()["item_id"]

    filtered = client.post(
        "/search", json={"description": "a black bag", "k": 5, "place": " library "}
    )
    assert filtered.status_code == 200
    results = filtered.json()
    assert [result["item_id"] for result in results] == [library_id]
    assert results[0]["place"] == "Library"
    assert cafe_id not in [result["item_id"] for result in results]

    unfiltered = client.post("/search", json={"description": "a black bag", "k": 5})
    assert unfiltered.status_code == 200
    assert {result["item_id"] for result in unfiltered.json()} == {library_id, cafe_id}


def test_claimed_item_excluded_from_search(client, user_headers, admin_headers):
    item_id = _post_found(client, user_headers).json()["item_id"]

    patched = client.patch(
        f"/items/{item_id}/status",
        json={"status": "claimed"},
        headers=admin_headers,
    )
    assert patched.status_code == 200
    assert patched.json()["status"] == "claimed"

    response = client.post("/search", json={"description": "a black bag", "k": 5})
    assert response.status_code == 200
    assert response.json() == []


def test_invalid_alpha_returns_400(client):
    for alpha in (-0.1, 1.1):
        response = client.post(
            "/search", json={"description": "a black bag", "alpha": alpha}
        )
        assert response.status_code == 400
        assert response.json()["detail"]


def _post_coloured(client, headers, colour, place="Library", note="item"):
    return client.post(
        "/found",
        files={"image": ("found.png", _png_bytes(colour), "image/png")},
        data={"place": place, "note": note},
        headers=headers,
    ).json()["item_id"]


def test_alpha_one_ranking_equals_pure_clip(client, user_headers):
    for colour in ((10, 10, 10), (200, 50, 50), (50, 200, 50)):
        _post_coloured(client, user_headers, colour)

    description = "a black bag"
    response = client.post(
        "/search", json={"description": description, "alpha": 1.0}
    )
    assert response.status_code == 200

    rows = db.list_items(status="unclaimed", include_embedding=True)
    gallery = np.stack([row["embedding"] for row in rows])
    query = embed_text(expand(clean(description))).detach().cpu().numpy().reshape(-1)
    expected = [
        rows[index]["item_id"] for index in np.argsort(-(gallery @ query))
    ]

    assert [result["item_id"] for result in response.json()] == expected


def test_no_attribute_query_ranking_same_for_alpha_07_and_1(client, user_headers):
    for colour in ((10, 10, 10), (200, 50, 50), (50, 200, 50)):
        _post_coloured(client, user_headers, colour)

    payload = {"description": "sturdy object", "alpha": 0.7}
    default_response = client.post("/search", json=payload)
    clip_response = client.post("/search", json={**payload, "alpha": 1.0})

    assert default_response.status_code == 200
    assert clip_response.status_code == 200
    default_results = default_response.json()
    clip_results = clip_response.json()

    assert [r["item_id"] for r in default_results] == [r["item_id"] for r in clip_results]
    assert [r["score"] for r in default_results] == pytest.approx(
        [r["score"] for r in clip_results]
    )

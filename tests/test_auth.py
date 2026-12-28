import io
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import db
from app.main import app


def _png_bytes(color=(30, 120, 200)) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (224, 224), color=color).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FINDIT_DB", str(tmp_path / "findit.db"))
    monkeypatch.setenv("FINDIT_IMAGES", str(tmp_path / "images"))
    monkeypatch.delenv("FINDIT_ADMIN_USER", raising=False)
    monkeypatch.delenv("FINDIT_ADMIN_PASSWORD", raising=False)
    db.init_db()
    with TestClient(app) as test_client:
        yield test_client


def _signup(client, **overrides):
    payload = {
        "email": "alice@example.com",
        "username": "alice",
        "password": "password123",
        "confirm_password": "password123",
    }
    payload.update(overrides)
    return client.post("/auth/signup", json=payload)


def _login(client, login="alice", password="password123"):
    return client.post("/auth/login", json={"login": login, "password": password})


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_signup_ok(client):
    resp = _signup(client)
    assert resp.status_code == 201
    body = resp.json()
    assert body["username"] == "alice"
    assert body["role"] == "user"
    assert isinstance(body["user_id"], int)


def test_signup_duplicate_409(client):
    assert _signup(client).status_code == 201
    resp = _signup(client, email="other@example.com")
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Email or username already in use."

    resp = _signup(client, username="otheruser")
    assert resp.status_code == 409
    assert resp.json()["detail"] == "Email or username already in use."


def test_signup_short_password_400(client):
    resp = _signup(client, password="short", confirm_password="short")
    assert resp.status_code == 400
    assert resp.json()["detail"] == "Password must be at least 8 characters."


def test_login_ok(client):
    _signup(client)
    resp = _login(client)
    assert resp.status_code == 200
    body = resp.json()
    assert body["username"] == "alice"
    assert body["role"] == "user"
    assert isinstance(body["token"], str)
    assert body["token"]


def test_wrong_password_and_unknown_user_return_identical_401(client):
    _signup(client)
    wrong_pw = _login(client, login="alice", password="wrongpass123")
    unknown = _login(client, login="nobody", password="wrongpass123")
    assert wrong_pw.status_code == 401
    assert unknown.status_code == 401
    assert wrong_pw.json() == {"detail": "Invalid username or password."}
    assert unknown.json() == wrong_pw.json()


def test_five_failures_then_429(client):
    _signup(client)
    for _ in range(5):
        resp = _login(client, login="alice", password="wrongpass123")
        assert resp.status_code == 401

    locked = _login(client, login="alice", password="wrongpass123")
    assert locked.status_code == 429
    assert locked.json()["detail"] == "Too many attempts. Try again in a few minutes."

    # Even correct password is blocked while locked.
    locked_ok = _login(client, login="alice", password="password123")
    assert locked_ok.status_code == 429


def test_auth_me_with_and_without_token(client):
    no_token = client.get("/auth/me")
    assert no_token.status_code == 401

    _signup(client)
    token = _login(client).json()["token"]
    ok = client.get("/auth/me", headers=_auth_headers(token))
    assert ok.status_code == 200
    body = ok.json()
    assert body["username"] == "alice"
    assert body["role"] == "user"
    assert isinstance(body["user_id"], int)


def test_found_requires_auth_and_works_with_token(client):
    resp = client.post(
        "/found",
        files={"image": ("found.png", _png_bytes(), "image/png")},
        data={"place": "Library", "note": "black bag"},
    )
    assert resp.status_code == 401

    _signup(client)
    token = _login(client).json()["token"]
    ok = client.post(
        "/found",
        files={"image": ("found.png", _png_bytes(), "image/png")},
        data={"place": "Library", "note": "black bag"},
        headers=_auth_headers(token),
    )
    assert ok.status_code == 200
    assert isinstance(ok.json()["item_id"], int)


def test_patch_status_403_for_user_and_200_for_seeded_admin(tmp_path, monkeypatch):
    monkeypatch.setenv("FINDIT_DB", str(tmp_path / "findit.db"))
    monkeypatch.setenv("FINDIT_IMAGES", str(tmp_path / "images"))
    monkeypatch.setenv("FINDIT_ADMIN_USER", "adminuser")
    monkeypatch.setenv("FINDIT_ADMIN_PASSWORD", "adminpass123")
    db.init_db()
    with TestClient(app) as test_client:
        # create a normal user and report a found item
        signup = test_client.post(
            "/auth/signup",
            json={
                "email": "user@example.com",
                "username": "normaluser",
                "password": "password123",
                "confirm_password": "password123",
            },
        )
        assert signup.status_code == 201
        user_login = test_client.post(
            "/auth/login", json={"login": "normaluser", "password": "password123"}
        )
        user_token = user_login.json()["token"]

        found = test_client.post(
            "/found",
            files={"image": ("found.png", _png_bytes(), "image/png")},
            data={"place": "Library", "note": "bag"},
            headers=_auth_headers(user_token),
        )
        assert found.status_code == 200
        item_id = found.json()["item_id"]

        forbidden = test_client.patch(
            f"/items/{item_id}/status",
            json={"status": "claimed"},
            headers=_auth_headers(user_token),
        )
        assert forbidden.status_code == 403

        admin_login = test_client.post(
            "/auth/login", json={"login": "adminuser", "password": "adminpass123"}
        )
        assert admin_login.status_code == 200
        admin_token = admin_login.json()["token"]

        ok = test_client.patch(
            f"/items/{item_id}/status",
            json={"status": "claimed"},
            headers=_auth_headers(admin_token),
        )
        assert ok.status_code == 200
        assert ok.json()["status"] == "claimed"


def test_logout_invalidates_token(client):
    _signup(client)
    token = _login(client).json()["token"]
    assert client.get("/auth/me", headers=_auth_headers(token)).status_code == 200

    resp = client.post("/auth/logout", headers=_auth_headers(token))
    assert resp.status_code == 204

    after = client.get("/auth/me", headers=_auth_headers(token))
    assert after.status_code == 401


def test_expired_session_is_rejected(client):
    _signup(client)
    token = _login(client).json()["token"]
    # Force expiry in the DB
    token_hash = __import__("app.auth", fromlist=["hash_token"]).hash_token(token)
    with db.connect() as conn:
        conn.execute(
            "UPDATE sessions SET expires_at = ? WHERE token_hash = ?",
            (time.time() - 10, token_hash),
        )

    resp = client.get("/auth/me", headers=_auth_headers(token))
    assert resp.status_code == 401

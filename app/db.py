import json
import os
import sqlite3
import time
from contextlib import contextmanager

import numpy as np

from app import auth
from app.config import get_db_path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    image_path TEXT NOT NULL,
    embedding BLOB NOT NULL,
    attributes TEXT,
    place TEXT,
    note TEXT,
    found_on TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'unclaimed'
)
"""

_AUTH_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    expires_at REAL NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS login_attempts (
    identifier TEXT NOT NULL,
    attempted_at REAL NOT NULL
);
"""


@contextmanager
def connect():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with connect() as conn:
        conn.execute(_SCHEMA)
        conn.executescript(_AUTH_SCHEMA)
        _seed_admin(conn)


def _seed_admin(conn: sqlite3.Connection) -> None:
    username = os.environ.get("FINDIT_ADMIN_USER")
    password = os.environ.get("FINDIT_ADMIN_PASSWORD")
    if not username or not password:
        return
    existing = conn.execute(
        "SELECT user_id FROM users WHERE role = 'admin' LIMIT 1"
    ).fetchone()
    if existing:
        return
    conn.execute(
        "INSERT INTO users (email, username, password_hash, role) VALUES (?, ?, ?, 'admin')",
        ("admin@findit.local", username, auth.hash_password(password)),
    )


def embedding_to_blob(embedding) -> bytes:
    return np.asarray(embedding, dtype=np.float32).reshape(-1).tobytes()


def blob_to_embedding(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def _row_to_item(row: sqlite3.Row, include_embedding: bool = False) -> dict:
    item = dict(row)
    if include_embedding:
        item["embedding"] = blob_to_embedding(item["embedding"])
    else:
        item.pop("embedding", None)
    return item


def insert_item(image_path, embedding, place="", note="", attributes=None) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO items (image_path, embedding, attributes, place, note) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                str(image_path),
                embedding_to_blob(embedding),
                json.dumps(attributes or {}),
                place,
                note,
            ),
        )
        return cur.lastrowid


def get_item(item_id: int):
    with connect() as conn:
        row = conn.execute("SELECT * FROM items WHERE item_id = ?", (item_id,)).fetchone()
        return _row_to_item(row) if row else None


def list_items(status=None, include_embedding: bool = False) -> list[dict]:
    query = "SELECT * FROM items"
    params = ()
    if status is not None:
        query += " WHERE status = ?"
        params = (status,)
    query += " ORDER BY item_id"
    with connect() as conn:
        rows = conn.execute(query, params).fetchall()
        return [_row_to_item(row, include_embedding=include_embedding) for row in rows]


def set_status(item_id: int, status: str) -> bool:
    with connect() as conn:
        cur = conn.execute(
            "UPDATE items SET status = ? WHERE item_id = ?", (status, item_id)
        )
        return cur.rowcount > 0


def create_user(email: str, username: str, password_hash: str, role: str = "user") -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO users (email, username, password_hash, role) VALUES (?, ?, ?, ?)",
            (email, username, password_hash, role),
        )
        return cur.lastrowid


def get_user_by_login(login: str):
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ? OR username = ?",
            (login, login),
        ).fetchone()
        return dict(row) if row else None


def create_session(user_id: int, token_hash: str, expires_at: float) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
            (token_hash, user_id, expires_at),
        )


def get_session_user(token_hash: str):
    with connect() as conn:
        row = conn.execute(
            """
            SELECT users.*, sessions.expires_at
            FROM sessions
            JOIN users ON users.user_id = sessions.user_id
            WHERE sessions.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
        if not row:
            return None
        session = dict(row)
        if session["expires_at"] <= time.time():
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            return None
        session.pop("expires_at", None)
        return session


def delete_session(token_hash: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def record_failed_attempt(identifier: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO login_attempts (identifier, attempted_at) VALUES (?, ?)",
            (identifier.lower(), time.time()),
        )


def count_recent_failures(identifier: str, window_seconds: int = 600) -> int:
    cutoff = time.time() - window_seconds
    with connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS count FROM login_attempts WHERE identifier = ? AND attempted_at >= ?",
            (identifier.lower(), cutoff),
        ).fetchone()
        return int(row["count"])


def clear_failures(identifier: str) -> None:
    with connect() as conn:
        conn.execute(
            "DELETE FROM login_attempts WHERE identifier = ?",
            (identifier.lower(),),
        )

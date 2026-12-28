import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

from app import auth, db, matching
from app.config import MAX_UPLOAD_MB, get_image_dir
from app.embedding import embed_image

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
DEFAULT_SUFFIX = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
VALID_STATUSES = {"unclaimed", "claimed"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
MAX_LOGIN_FAILURES = 5
LOGIN_WINDOW_SECONDS = 10 * 60

bearer_scheme = HTTPBearer(auto_error=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(lifespan=lifespan)

_image_dir = get_image_dir()
app.mount("/images", StaticFiles(directory=_image_dir), name="images")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
):
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Not authenticated.")
    user = db.get_session_user(auth.hash_token(credentials.credentials))
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def require_admin(user: dict = Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")
    return user


class SearchRequest(BaseModel):
    description: str
    k: int = 5
    place: str | None = None
    alpha: float | None = None


class StatusRequest(BaseModel):
    status: str


class SignupRequest(BaseModel):
    email: str
    username: str
    password: str
    confirm_password: str


class LoginRequest(BaseModel):
    login: str
    password: str


def _serialize_item(item: dict) -> dict:
    result = dict(item)
    image_path = result.pop("image_path", "")
    result["image_url"] = f"/images/{Path(image_path).name}"
    return result


@app.post("/auth/signup", status_code=201)
def signup(request: SignupRequest):
    email = request.email.strip()
    username = request.username.strip()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Invalid email address.")
    if not USERNAME_RE.match(username):
        raise HTTPException(
            status_code=400,
            detail="Username must be 3-30 characters and contain only letters, digits, or underscores.",
        )
    if len(request.password) < 8:
        raise HTTPException(
            status_code=400, detail="Password must be at least 8 characters."
        )
    if request.password != request.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")

    existing = db.get_user_by_login(email)
    if existing and existing["email"].lower() == email.lower():
        raise HTTPException(status_code=409, detail="Email or username already in use.")
    existing = db.get_user_by_login(username)
    if existing and existing["username"].lower() == username.lower():
        raise HTTPException(status_code=409, detail="Email or username already in use.")

    try:
        user_id = db.create_user(email, username, auth.hash_password(request.password), role="user")
    except Exception:
        # Unique constraint race or duplicate
        raise HTTPException(status_code=409, detail="Email or username already in use.")

    return {"user_id": user_id, "username": username, "role": "user"}


@app.post("/auth/login")
def login(request: LoginRequest):
    identifier = request.login.strip()
    if not identifier:
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    if db.count_recent_failures(identifier, LOGIN_WINDOW_SECONDS) >= MAX_LOGIN_FAILURES:
        raise HTTPException(
            status_code=429, detail="Too many attempts. Try again in a few minutes."
        )

    user = db.get_user_by_login(identifier)
    if not user or not auth.verify_password(request.password, user["password_hash"]):
        db.record_failed_attempt(identifier)
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    db.clear_failures(identifier)
    token = auth.new_token()
    db.create_session(user["user_id"], auth.hash_token(token), auth.session_expiry())
    return {"token": token, "username": user["username"], "role": user["role"]}


@app.post("/auth/logout", status_code=204)
def logout(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)):
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    token_hash = auth.hash_token(credentials.credentials)
    user = db.get_session_user(token_hash)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    db.delete_session(token_hash)
    return None


@app.get("/auth/me")
def me(user: dict = Depends(get_current_user)):
    return {"user_id": user["user_id"], "username": user["username"], "role": user["role"]}


@app.post("/found")
async def create_found(
    image: UploadFile = File(...),
    place: str = Form(""),
    note: str = Form(""),
    user: dict = Depends(get_current_user),
):
    if image.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Invalid image type. Only JPEG, PNG and WEBP are allowed.",
        )

    data = await image.read()
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail=f"Image too large. Maximum size is {MAX_UPLOAD_MB} MB.",
        )
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")

    suffix = ""
    if image.filename:
        candidate = "." + image.filename.rsplit(".", 1)[-1].lower() if "." in image.filename else ""
        if candidate in ALLOWED_SUFFIXES:
            suffix = candidate
    if not suffix:
        suffix = DEFAULT_SUFFIX[image.content_type]

    image_dir = get_image_dir()
    image_path = image_dir / f"{uuid.uuid4().hex}{suffix}"
    image_path.write_bytes(data)

    try:
        with Image.open(image_path) as uploaded:
            uploaded.verify()
        vector = embed_image(image_path).detach().cpu().numpy().astype(np.float32).reshape(-1)
    except Exception:
        image_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="File is not a valid image.")

    item_id = db.insert_item(image_path, vector, place=place, note=note)
    return _serialize_item(db.get_item(item_id))


@app.post("/search")
def search_items(request: SearchRequest):
    if request.alpha is not None and not 0 <= request.alpha <= 1:
        raise HTTPException(
            status_code=400,
            detail="Invalid alpha. Must be between 0 and 1.",
        )
    return matching.search(
        request.description,
        k=max(1, request.k),
        place=request.place,
        alpha=request.alpha,
    )


@app.get("/items")
def get_items():
    return [_serialize_item(item) for item in db.list_items()]


@app.get("/items/{item_id}")
def get_item(item_id: int):
    item = db.get_item(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found.")
    return _serialize_item(item)


@app.patch("/items/{item_id}/status")
def update_status(item_id: int, request: StatusRequest, user: dict = Depends(require_admin)):
    if request.status not in VALID_STATUSES:
        raise HTTPException(
            status_code=400,
            detail="Invalid status. Allowed values are 'unclaimed' or 'claimed'.",
        )
    if not db.set_status(item_id, request.status):
        raise HTTPException(status_code=404, detail="Item not found.")
    return _serialize_item(db.get_item(item_id))

import html
import os

import requests
import streamlit as st

API_BASE = os.environ.get("FINDIT_API", "http://127.0.0.1:8000").rstrip("/")
# Keep in sync with app/config.py.
LOW_CONFIDENCE = float(os.environ.get("FINDIT_LOW_CONF", 0.28))
# Raw CLIP cosine scores are not probabilities; this maps them to a 0-100 display scale,
# to be calibrated on the test set (M5).
SCORE_FLOOR = float(os.environ.get("FINDIT_SCORE_FLOOR", 0.18))
SCORE_CEIL = float(os.environ.get("FINDIT_SCORE_CEIL", 0.38))
UNREACHABLE = "API not reachable. Start it with: uvicorn app.main:app"

GITHUB_URL = "https://github.com/ha3sh/FindIt-AI-"
LINKEDIN_URL = "https://www.linkedin.com/in/harsh-mishra-185b9227b"


def to_percent(score):
    return round(100 * min(1.0, max(0.0, (score - SCORE_FLOOR) / (SCORE_CEIL - SCORE_FLOOR))))


def friendly_error(exc):
    response = getattr(exc, "response", None)
    if response is not None:
        try:
            detail = response.json().get("detail")
        except Exception:
            detail = None
        return str(detail) if detail else f"Request failed ({response.status_code})."
    return UNREACHABLE


SESSION_KEYS = ("token", "username", "role")


def is_signed_in():
    return bool(st.session_state.get("token"))


def is_admin():
    return st.session_state.get("role") == "admin"


def clear_session():
    for key in SESSION_KEYS:
        st.session_state.pop(key, None)


def auth_headers():
    token = st.session_state.get("token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def expire_session():
    clear_session()
    st.session_state.auth_error = "Please sign in again."
    st.session_state.page = "signin"
    st.rerun()


def _headers(kwargs):
    headers = dict(kwargs.pop("headers", None) or {})
    headers.update(auth_headers())
    return headers


def api_get(path, allow_401=False):
    try:
        response = requests.get(f"{API_BASE}{path}", timeout=20, headers=auth_headers())
        if getattr(response, "status_code", None) == 401 and not allow_401:
            expire_session()
        response.raise_for_status()
        return response.json(), None
    except requests.RequestException as exc:
        return None, friendly_error(exc)


def api_post(path, allow_401=False, **kwargs):
    headers = _headers(kwargs)
    try:
        response = requests.post(
            f"{API_BASE}{path}", timeout=60, headers=headers, **kwargs
        )
        if getattr(response, "status_code", None) == 401 and not allow_401:
            expire_session()
        response.raise_for_status()
        if getattr(response, "status_code", None) == 204:
            return None, None
        try:
            return response.json(), None
        except ValueError:
            return None, None
    except requests.RequestException as exc:
        return None, friendly_error(exc)


def api_patch(path, **kwargs):
    headers = _headers(kwargs)
    try:
        response = requests.patch(
            f"{API_BASE}{path}", timeout=20, headers=headers, **kwargs
        )
        if getattr(response, "status_code", None) == 401:
            expire_session()
        response.raise_for_status()
        return response.json(), None
    except requests.RequestException as exc:
        return None, friendly_error(exc)


def image_src(item):
    url = item.get("image_url") or ""
    if url.startswith(("http://", "https://")):
        return url
    return f"{API_BASE}{url}"


def confidence_level(score):
    if score >= LOW_CONFIDENCE + 0.04:
        return "High", "high"
    if score >= LOW_CONFIDENCE:
        return "Medium", "medium"
    return "Low", "low"


def score_bits(score):
    label, level = confidence_level(score)
    percent = to_percent(score)
    title = html.escape(f"cosine {score:.3f}", quote=True)
    return (
        f'<div class="result-pills">'
        f'<span class="conf-pill conf-{level}">{label}</span>'
        f'<span class="pill" title="{title}">{percent}% match</span>'
        f"</div>"
        f'<div class="score-bar" aria-hidden="true"><div class="score-fill {level}" '
        f'style="width:{percent}%"></div></div>'
    )


def _alt_for(item, prefix):
    place = str(item.get("place") or "Unspecified spot").strip()
    note = str(item.get("note") or "").strip()
    text = f"{prefix}: {place}" + (f". {note}" if note else "")
    return html.escape(text, quote=True)


def render_card(item, score=None):
    bits = score_bits(score) if score is not None else ""
    place = html.escape(str(item.get("place") or "Unspecified spot"))
    note = html.escape(str(item.get("note") or "No details shared yet."))
    src = html.escape(image_src(item), quote=True)
    alt = _alt_for(item, "Found item")
    st.markdown(
        f'<div class="card"><img class="card-img" src="{src}" alt="{alt}">'
        f'{bits}<div class="card-place">{place}</div>'
        f'<div class="card-note">{note}</div></div>',
        unsafe_allow_html=True,
    )


def render_best_match(item, score):
    place = html.escape(str(item.get("place") or "Unspecified spot"))
    note = html.escape(str(item.get("note") or "No details shared yet."))
    src = html.escape(image_src(item), quote=True)
    alt = _alt_for(item, "Best match")
    st.markdown(
        f'<div class="best-card"><img class="best-img" src="{src}" alt="{alt}">'
        f'<div class="best-body"><div class="best-label">BEST MATCH</div>'
        f'{score_bits(score)}<div class="best-place">{place}</div>'
        f'<div class="best-note">{note}</div></div></div>',
        unsafe_allow_html=True,
    )


def render_empty(emoji, message):
    st.markdown(
        f'<div class="empty-card"><div class="empty-emoji" aria-hidden="true">{emoji}</div>'
        f'<p class="empty-text">{html.escape(message)}</p></div>',
        unsafe_allow_html=True,
    )


def render_api_error(error, retry_key):
    text = str(error)
    if UNREACHABLE in text or "not reachable" in text.lower():
        st.markdown(
            '<div class="empty-card api-error-card">'
            '<div class="empty-emoji" aria-hidden="true">🔌</div>'
            '<div class="card-place">API not reachable</div>'
            f'<p class="empty-text">{html.escape(text)}</p></div>',
            unsafe_allow_html=True,
        )
        if st.button("Retry", key=retry_key, type="primary"):
            st.rerun()
    else:
        st.error(text)


def stat_card(emoji, value, label, caption, subcaption):
    return (
        f'<div class="number-card"><div class="number-tile" aria-hidden="true">{emoji}</div>'
        f'<div class="number-value">{value}</div>'
        f'<div class="number-label">{html.escape(label)}</div>'
        f'<div class="number-caption">{html.escape(caption)}</div>'
        f'<div class="number-caption">{html.escape(subcaption)}</div></div>'
    )


def render_stat_cards(items, unclaimed, claimed, places):
    stats = [
        ("📦", len(unclaimed), "Unclaimed items", "Waiting for owners",
         "Found items still on the board"),
        ("✅", len(claimed), "Claimed items", "Returned to owners",
         "Items marked as claimed"),
        ("📝", len(items), "All items", "Items posted", "Every post helps someone"),
        ("📍", len(places), "Distinct places", "Places covered",
         "Spots where items were found"),
    ]
    columns = st.columns(4, gap="small")
    for column, stat in zip(columns, stats):
        with column:
            st.markdown(stat_card(*stat), unsafe_allow_html=True)


def render_live_numbers(items, unclaimed, claimed, places):
    st.markdown(
        '<div class="numbers-head">'
        '<div class="numbers-eyebrow">LIVE NUMBERS</div>'
        '<h2>The board, <span class="gradient-text">right now.</span></h2>'
        '<p>These numbers come straight from the board and change as items are posted.</p>'
        "</div>",
        unsafe_allow_html=True,
    )
    render_stat_cards(items, unclaimed, claimed, places)
    st.markdown(
        '<p class="numbers-footnote">In our 30-photo test, the right item was in the '
        "top 3 every time.</p>",
        unsafe_allow_html=True,
    )


def section_head(eyebrow, title, text, title_html=""):
    head = title_html or html.escape(title)
    st.markdown(
        f'<div class="section-head"><div class="numbers-eyebrow">{html.escape(eyebrow)}</div>'
        f"<h2>{head}</h2><p>{html.escape(text)}</p></div>",
        unsafe_allow_html=True,
    )


def tile_card(emoji, title, text, pill="", number=""):
    cls = "info-card dashed" if pill else "info-card"
    extra = f'<span class="soon-pill">{html.escape(pill)}</span>' if pill else ""
    lead = f'<div class="step-num">{html.escape(number)}</div>' if number else emoji
    return (
        f'<div class="{cls}"><div class="info-head"><div class="icon-tile">{lead}</div>{extra}</div>'
        f'<div class="info-title">{html.escape(title)}</div>'
        f'<div class="info-text">{html.escape(text)}</div></div>'
    )


def contact_card(emoji, title, label, url):
    return (
        f'<div class="info-card contact-card"><div class="icon-tile" aria-hidden="true">{emoji}</div>'
        f'<div class="info-title">{html.escape(title)}</div>'
        f'<a class="btn-link" href="{html.escape(url, quote=True)}" target="_blank" '
        f'rel="noopener noreferrer">{html.escape(label)}</a></div>'
    )

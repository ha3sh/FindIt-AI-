import html
import os
from pathlib import Path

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
STYLE = (Path(__file__).with_name("style.css")).read_text(encoding="utf-8")

st.set_page_config(
    page_title="FindIt AI", page_icon="📍", layout="wide", initial_sidebar_state="collapsed"
)
st.markdown(f"<style>{STYLE}</style>", unsafe_allow_html=True)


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
        f'<div class="score-bar"><div class="score-fill {level}" '
        f'style="width:{percent}%"></div></div>'
    )


def render_card(item, score=None):
    bits = score_bits(score) if score is not None else ""
    place = html.escape(str(item.get("place") or "Unspecified spot"))
    note = html.escape(str(item.get("note") or "No details shared yet."))
    src = html.escape(image_src(item), quote=True)
    st.markdown(
        f'<div class="card"><img class="card-img" src="{src}" alt="Found item">'
        f'{bits}<div class="card-place">{place}</div>'
        f'<div class="card-note">{note}</div></div>',
        unsafe_allow_html=True,
    )


def render_best_match(item, score):
    place = html.escape(str(item.get("place") or "Unspecified spot"))
    note = html.escape(str(item.get("note") or "No details shared yet."))
    src = html.escape(image_src(item), quote=True)
    st.markdown(
        f'<div class="best-card"><img class="best-img" src="{src}" alt="Best match">'
        f'<div class="best-body"><div class="best-label">BEST MATCH</div>'
        f'{score_bits(score)}<div class="best-place">{place}</div>'
        f'<div class="best-note">{note}</div></div></div>',
        unsafe_allow_html=True,
    )


def render_empty(emoji, message):
    st.markdown(
        f'<div class="empty-card"><div class="empty-emoji">{emoji}</div>'
        f'<p class="empty-text">{html.escape(message)}</p></div>',
        unsafe_allow_html=True,
    )


def stat_card(emoji, value, label, caption, subcaption):
    return (
        f'<div class="number-card"><div class="number-tile">{emoji}</div>'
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


EXAMPLES = (
    "a black backpack",
    "a green water bottle",
    "a white charger",
    "a brown wallet",
)


def set_example(text):
    st.session_state.search_description = text


def render_grid(items, with_scores=False):
    for start in range(0, len(items), 3):
        columns = st.columns(3)
        for column, item in zip(columns, items[start:start + 3]):
            with column:
                render_card(item, item.get("score") if with_scores else None)


def sidebar():
    st.sidebar.markdown(
        '<div class="brand"><span class="brand-pin">📍</span><div>'
        '<div class="brand-name">FindIt AI</div>'
        '<div class="brand-tag">LOST · FOUND · BACK</div></div></div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown('<div class="side-label">Your campus</div>', unsafe_allow_html=True)
    pages = [("search", "Explore board"), ("report", "Report found"), ("admin", "Admin view")]
    for key, label in pages:
        kind = "primary" if st.session_state.get("page") == key else "secondary"
        if st.sidebar.button(label, key=f"nav_{key}", type=kind, width="stretch"):
            if st.session_state.get("page") != key:
                st.session_state.page = key
                st.rerun()
    st.sidebar.markdown(
        '<div class="side-card">Photo-match hints: matches use CLIP '
        'text-to-image similarity.</div>',
        unsafe_allow_html=True,
    )


NAV_ITEMS = [
    ("search", "I lost something"),
    ("report", "I found something"),
    ("about", "About"),
    ("admin", "Admin"),
]

GITHUB_URL = "https://github.com/ha3sh/FindIt-AI-"
LINKEDIN_URL = "https://www.linkedin.com/in/harsh-mishra-185b9227b"
GITHUB_SVG = (
    '<svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor" '
    'aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 '
    '5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49'
    '-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 '
    '1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2'
    '-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 '
    '.67-.21 2.2.82a7.65 7.65 0 0 1 2-.27c.68 0 1.36.09 2 .27 1.53-1.04 '
    '2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 '
    '3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 '
    '2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>'
)
LINKEDIN_SVG = (
    '<svg viewBox="0 0 16 16" width="16" height="16" fill="currentColor" '
    'aria-hidden="true"><path d="M3.119 5.19H.56V15.44h2.559V5.19zM1.84.5A1.49 '
    '1.49 0 1 0 1.84 3.48 1.49 1.49 0 0 0 1.84.5zM15.44 9.89c0-2.78-1.486'
    '-4.077-3.467-4.077-1.598 0-2.316.88-2.715 1.498V5.19H6.7c.034.732 0 '
    '10.25 0 10.25h2.558V9.878c0-.292.021-.583.107-.79.234-.584.766-1.188 '
    '1.66-1.188 1.172 0 1.64.894 1.64 2.202v5.348h2.575V9.89z"/></svg>'
)


def navbar():
    with st.container(key="topnav"):
        brand_col, nav_col, signin_col = st.columns(
            [1.25, 2.6, 0.85], vertical_alignment="center"
        )
        with brand_col:
            st.markdown(
                '<div class="topnav-brand"><div class="logo-tile">📍</div>'
                '<div><div class="logo-name">FindIt AI</div>'
                '<div class="logo-tag">Lost. Described. Found.</div></div></div>',
                unsafe_allow_html=True,
            )
        with nav_col:
            cols = st.columns(4, gap="small")
            for col, (key, label) in zip(cols, NAV_ITEMS):
                with col:
                    if key == "admin" and not is_admin():
                        # Kept out of sight for non-admins while preserving the nav slot.
                        with st.container(key="nav_admin_hidden"):
                            if st.button("Admin", key="nav_admin", width="stretch"):
                                st.session_state.page = key
                                st.rerun()
                        continue
                    kind = "primary" if st.session_state.page == key else "secondary"
                    if st.button(label, key=f"nav_{key}", type=kind, width="stretch"):
                        st.session_state.page = key
                        st.rerun()
        with signin_col:
            if is_signed_in():
                user_col, out_col = st.columns(
                    [1.25, 0.9], vertical_alignment="center"
                )
                with user_col:
                    st.markdown(
                        f'<div class="nav-user">Hi, '
                        f'{html.escape(str(st.session_state.get("username") or ""))}</div>',
                        unsafe_allow_html=True,
                    )
                with out_col:
                    if st.button("Sign out", key="nav_signout", width="stretch"):
                        if st.session_state.get("token"):
                            api_post("/auth/logout", allow_401=True)
                        clear_session()
                        st.session_state.page = "search"
                        st.rerun()
            else:
                if st.button("Sign in", key="nav_signin", width="stretch"):
                    st.session_state.page = "signin"
                    st.rerun()


def footer():
    with st.container(key="site_footer"):
        info_col, contact_col, gh_col, li_col = st.columns(
            [2.4, 0.6, 0.25, 0.25], vertical_alignment="center"
        )
        with info_col:
            st.markdown(
                '<div class="foot-brand">FindIt AI · A student project by Harsh Mishra</div>'
                '<div class="foot-note">Matches are suggestions. A person confirms every handover.</div>',
                unsafe_allow_html=True,
            )
        with contact_col:
            if st.button("Contact", key="footer_contact"):
                st.session_state.page = "contact"
                st.rerun()
        with gh_col:
            st.markdown(
                f'<div class="foot-social"><a href="{html.escape(GITHUB_URL, quote=True)}" '
                f'target="_blank" rel="noopener noreferrer" aria-label="GitHub">{GITHUB_SVG}</a></div>',
                unsafe_allow_html=True,
            )
        with li_col:
            st.markdown(
                f'<div class="foot-social"><a href="{html.escape(LINKEDIN_URL, quote=True)}" '
                f'target="_blank" rel="noopener noreferrer" aria-label="LinkedIn">{LINKEDIN_SVG}</a></div>',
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


def about():
    st.markdown(
        '<div class="page-hero about-hero">'
        '<div class="hero-badge"><span class="hero-dot"></span>How it works</div>'
        '<h1>From lost to<br><span class="gradient-text">found in 3 steps.</span></h1>'
        '<p class="hero-sub">Say what you lost, check the matches, pick up your item.</p></div>',
        unsafe_allow_html=True,
    )
    section_head("WHY WE BUILT THIS", "About FindIt AI", "FindIt AI is a student project. Owners describe what they lost in plain words, and finders post a photo. The AI compares the two and shows the closest matches, and a person always makes the final call.")
    why = [("🔎", "Search in your words", "Describe your item the way you'd tell a friend."),
           ("🤝", "People stay in charge", "The AI suggests. An admin confirms every return."),
           ("🖼️", "Photos do the work", "Matches come from comparing photos, not guessing from titles.")]
    for col, args in zip(st.columns(3, gap="medium"), why):
        with col:
            st.markdown(tile_card(*args), unsafe_allow_html=True)
    steps = [("1", "Describe it", "Type what you lost in your own words."),
             ("2", "AI compares photos", "The closest matches show first."),
             ("3", "Confirm and collect", "An admin confirms and marks it claimed.")]
    for col, (num, title, text) in zip(st.columns(3, gap="medium"), steps):
        with col:
            st.markdown(tile_card("", title, text, number=num), unsafe_allow_html=True)
    section_head("HOW IT HELPS", "How FindIt AI helps", "Simple tools to get lost things back to their owners.")
    helps = [
        ("📸", "Post a found item", "Take a photo and say where you found it. It takes under a minute.", ""),
        ("🔎", "Search in your own words", 'Type what you lost, like "black bag with a logo". You can also narrow it by campus spot.', ""),
        ("🤖", "AI compares photos", "The AI checks every photo and shows the closest matches first.", ""),
        ("📍", "Location-based search", "Pick a spot on a campus map to search nearby. Coming in a future update.", "Coming soon"),
        ("✅", "See how sure it is", "Each result has a match score, so you know how close it is.", ""),
        ("🛡️", "A person decides", "The AI only suggests. An admin confirms and marks the item as claimed.", ""),
    ]
    for start in range(0, len(helps), 3):
        for col, args in zip(st.columns(3, gap="medium"), helps[start:start + 3]):
            with col:
                st.markdown(tile_card(*args), unsafe_allow_html=True)
    faq_col, faq_list = st.columns([1, 1.15], gap="large")
    with faq_col:
        section_head("FAQ", "Questions,", "Quick answers about searching, posting and collecting items.",
                     title_html='Questions,<br><span class="gradient-text">answered.</span>')
    faqs = [
        ("How do I search for something I lost?", "Go to Home and type what it looks like: colour, type, brand. You'll see the closest matches with a score. You don't need an account."),
        ("How do I post something I found?", 'Sign in, open "I found something", add a photo, say where you found it, and post.'),
        ("What if an item looks like mine?", "Note the place on the card and contact the person managing the board. They check it's yours, hand it over and mark it claimed."),
        ("Why can't I find my item?", "It may not be posted yet. Add more detail like colour or brand, clear the place filter, and check back later."),
        ("What do you keep about me?", "Only your username, email and a hashed password, plus the photos and notes you post. Passwords are never stored as plain text."),
    ]
    with faq_list:
        for question, answer in faqs:
            with st.expander(question):
                st.write(answer)


def contact_card(emoji, title, label, url):
    return (
        f'<div class="info-card contact-card"><div class="icon-tile">{emoji}</div>'
        f'<div class="info-title">{html.escape(title)}</div>'
        f'<a class="btn-link" href="{html.escape(url, quote=True)}" target="_blank" '
        f'rel="noopener noreferrer">{html.escape(label)}</a></div>'
    )


def contact():
    st.markdown(
        '<div class="page-hero about-hero">'
        '<div class="hero-badge"><span class="hero-dot"></span>Say hello</div>'
        '<h1>Get in<br><span class="gradient-text">touch.</span></h1>'
        '<p class="hero-sub">Questions, feedback or ideas? Say hello.</p></div>',
        unsafe_allow_html=True,
    )
    cards = [("✉️", "Email", "Send an email", "mailto:hmishra9824@gmail.com"),
             ("💻", "GitHub", "View the code", GITHUB_URL),
             ("💼", "LinkedIn", "Connect", LINKEDIN_URL)]
    for col, args in zip(st.columns(3, gap="medium"), cards):
        with col:
            st.markdown(contact_card(*args), unsafe_allow_html=True)


def explore():
    items, error = api_get("/items")
    items = items or []
    unclaimed = [item for item in items if item.get("status") != "claimed"]
    claimed = [item for item in items if item.get("status") == "claimed"]
    places = sorted({item.get("place") for item in items if item.get("place")})

    st.markdown(
        '<div class="hero-carousel">'
        '<div class="hero-slider"><div class="hero-track">'
        '<div class="hero-slide">'
        '<div class="hero-badge"><span class="hero-dot"></span>AI matching, powered by CLIP</div>'
        "<h1>Lost something?<br>"
        '<span class="gradient-text">Say what it looks like.</span></h1>'
        "<p class=\"hero-sub\">Type a few words about your item. We'll show the closest matches.</p>"
        "</div>"
        '<div class="hero-slide">'
        '<div class="hero-badge"><span class="hero-dot"></span>Found something?</div>'
        "<h1>Found something?<br>"
        '<span class="gradient-text">Help it get home.</span></h1>'
        '<p class="hero-sub">Add a photo and say where you found it. '
        "The owner's search does the rest.</p>"
        "</div>"
        '<div class="hero-slide">'
        '<div class="hero-badge"><span class="hero-dot"></span>How it works</div>'
        "<h1>Not sure where to start?<br>"
        '<span class="gradient-text">Three simple steps.</span></h1>'
        '<p class="hero-sub">Describe it, check the AI matches, then collect your item.</p>'
        "</div>"
        '<div class="hero-slide" aria-hidden="true">'
        '<div class="hero-badge"><span class="hero-dot"></span>AI matching, powered by CLIP</div>'
        "<h1>Lost something?<br>"
        '<span class="gradient-text">Say what it looks like.</span></h1>'
        "<p class=\"hero-sub\">Type a few words about your item. We'll show the closest matches.</p>"
        "</div>"
        "</div></div>"
        '<div class="hero-dots"><span class="hero-paginated-dot dot-1"></span>'
        '<span class="hero-paginated-dot dot-2"></span>'
        '<span class="hero-paginated-dot dot-3"></span></div>'
        "</div>",
        unsafe_allow_html=True,
    )
    hero_outer = st.columns([1, 1.2, 1])
    with hero_outer[1]:
        first, second = st.columns([1, 1], gap="small")
        with first:
            if st.button("I found something", type="primary", key="hero_report", width="stretch"):
                st.session_state.page = "report"
                st.rerun()
        with second:
            if st.button("How it works", key="hero_about", width="stretch"):
                st.session_state.page = "about"
                st.rerun()
    if error:
        st.error(error)

    with st.container(border=True):
        description = st.text_area(
            "What did you lose?",
            key="search_description",
            placeholder="e.g. a black tote bag with a silver clasp",
            height=90,
        )
        chip_cols = st.columns(len(EXAMPLES), gap="small")
        for index, (chip_col, example) in enumerate(zip(chip_cols, EXAMPLES)):
            with chip_col:
                st.button(
                    example,
                    key=f"chip_{index}",
                    on_click=set_example,
                    args=(example,),
                    width="stretch",
                )
        spot = st.selectbox("Campus spot", ["Everywhere"] + places)
        k = st.slider(
            "Number of results to show",
            1,
            10,
            5,
            help="Maximum number of top matches returned (1-10)",
        )
        if st.button("Search lost items", type="primary", width="stretch"):
            if not description.strip():
                st.warning("Add a short description before searching.")
            else:
                payload = {"description": description.strip(), "k": k}
                if spot != "Everywhere":
                    payload["place"] = spot
                with st.spinner("Scanning the found items…"):
                    results, search_error = api_post("/search", json=payload)
                if search_error:
                    st.error(search_error)
                else:
                    st.session_state.search_results = results or []
                    st.session_state.searched = True

    results = st.session_state.get("search_results") or []
    if st.session_state.get("searched"):
        if results and max(item["score"] for item in results) < LOW_CONFIDENCE:
            st.warning("No confident match. Try more detail or check back later.")
        st.markdown("### Search results")
        if not results:
            render_empty(
                "🔍",
                "No close matches yet. Try adding a colour or a brand.",
            )
        else:
            render_best_match(results[0], results[0]["score"])
            if len(results) > 1:
                render_grid(results[1:], with_scores=True)
    else:
        latest = sorted(unclaimed, key=lambda item: item.get("item_id", 0), reverse=True)
        st.markdown("### Around campus")
        st.markdown('<p class="muted">The latest unclaimed items logged by finders.</p>',
                    unsafe_allow_html=True)
        if not items:
            render_empty(
                "📭",
                "Nothing here yet. Be the first to post a found item.",
            )
            empty_cols = st.columns([1, 1, 1])
            with empty_cols[1]:
                if st.button(
                    "Report a found item",
                    key="empty_report",
                    type="primary",
                    width="stretch",
                ):
                    st.session_state.page = "report"
                    st.rerun()
        elif not latest:
            st.info("No unclaimed items on the board yet.")
        else:
            render_grid(latest[:6])
        render_live_numbers(items, unclaimed, claimed, places)


def signin():
    st.markdown(
        '<div class="auth-hero">'
        '<div class="hero-badge"><span class="hero-dot"></span>Welcome back</div>'
        "<h1>Sign in to<br>"
        '<span class="gradient-text">keep things moving.</span></h1>'
        '<p class="hero-sub">Pick up where you left off on the campus board.</p>'
        "</div>",
        unsafe_allow_html=True,
    )
    notice = st.session_state.pop("auth_notice", None)
    auth_error = st.session_state.pop("auth_error", None)
    with st.container(key="auth_card", border=True):
        if notice:
            st.success(notice)
        if auth_error:
            st.error(auth_error)
        identifier = st.text_input("Email or username", key="signin_identifier")
        password = st.text_input("Password", type="password", key="signin_password")
        if st.button("Sign in", key="signin_submit", type="primary", width="stretch"):
            if not identifier.strip() or not password:
                st.error("Enter your email or username and password.")
            else:
                data, error = api_post(
                    "/auth/login",
                    allow_401=True,
                    json={"login": identifier.strip(), "password": password},
                )
                if error:
                    st.error(error)
                else:
                    st.session_state.token = data.get("token")
                    st.session_state.username = data.get("username")
                    st.session_state.role = data.get("role")
                    st.session_state.page = "search"
                    st.rerun()
        if st.button("New here? Create an account", key="signin_to_signup", width="stretch"):
            st.session_state.page = "signup"
            st.rerun()


def signup():
    st.markdown(
        '<div class="auth-hero">'
        '<div class="hero-badge"><span class="hero-dot"></span>Join FindIt</div>'
        "<h1>Create your<br>"
        '<span class="gradient-text">campus account.</span></h1>'
        '<p class="hero-sub">Post found items in a few seconds.</p>'
        "</div>",
        unsafe_allow_html=True,
    )
    with st.container(key="auth_card", border=True):
        email = st.text_input("Email", key="signup_email")
        username = st.text_input("Username", key="signup_username")
        pass_col, confirm_col = st.columns(2, gap="small")
        with pass_col:
            password = st.text_input("Password", type="password", key="signup_password")
        with confirm_col:
            confirm = st.text_input(
                "Confirm password", type="password", key="signup_confirm"
            )
        st.caption("At least 8 characters.")
        if st.button(
            "Create account", key="signup_submit", type="primary", width="stretch"
        ):
            data, error = api_post(
                "/auth/signup",
                allow_401=True,
                json={
                    "email": email.strip(),
                    "username": username.strip(),
                    "password": password,
                    "confirm_password": confirm,
                },
            )
            if error:
                st.error(error)
            else:
                st.session_state.auth_notice = "Account created. Please sign in."
                st.session_state.page = "signin"
                st.rerun()
        if st.button(
            "Already have an account? Sign in", key="signup_to_signin", width="stretch"
        ):
            st.session_state.page = "signin"
            st.rerun()


def report():
    if not is_signed_in():
        with st.container(key="auth_gate", border=True):
            st.markdown(
                '<div class="auth-gate"><h2>Sign in to post a found item</h2>'
                '<p class="muted">Sign in so finders can log what they found.</p></div>',
                unsafe_allow_html=True,
            )
            if st.button("Sign in", key="gate_signin", type="primary", width="stretch"):
                st.session_state.page = "signin"
                st.rerun()
        return
    st.markdown(
        '<div class="page-hero">'
        '<div class="numbers-eyebrow">REPORT A FIND</div>'
        "<h1>Post a found item</h1>"
        '<p class="hero-sub">Add a photo and tell us where you found it. '
        "The owner's search does the rest.</p></div>",
        unsafe_allow_html=True,
    )
    with st.container(key="report_card", border=True):
        photo_col, form_col = st.columns([1, 1], gap="large")
        with photo_col:
            uploaded = st.file_uploader(
                "Photo of the item",
                type=["jpg", "jpeg", "png", "webp"],
                key="report_photo",
            )
            if uploaded is not None:
                st.image(uploaded, caption="Preview", width="stretch")
        with form_col:
            place = st.text_input(
                "Where did you find it?",
                key="report_place",
                placeholder="Library, 2nd floor",
            )
            note = st.text_area(
                "Details",
                key="report_details",
                placeholder="Colour, brand, anything special",
                height=110,
            )
            if st.button(
                "Post found item",
                key="report_submit",
                type="primary",
                width="stretch",
            ):
                if uploaded is None:
                    st.warning("Add a photo of the item before posting.")
                else:
                    files = {
                        "image": (
                            uploaded.name,
                            uploaded.getvalue(),
                            uploaded.type or "image/jpeg",
                        )
                    }
                    created, error = api_post(
                        "/found",
                        files=files,
                        data={"place": place.strip(), "note": note.strip()},
                    )
                    if error:
                        st.error(error)
                    else:
                        st.success("Posted. Your report is on the board.")


def admin():
    if not is_admin():
        with st.container(key="auth_gate", border=True):
            st.markdown(
                '<div class="auth-gate"><h2>Admins only.</h2>'
                '<p class="muted">This area is for the FindIt team.</p></div>',
                unsafe_allow_html=True,
            )
        return
    st.markdown(
        '<div class="page-hero">'
        "<h1>Keep the board <span class=\"gradient-text\">up to date.</span></h1>"
        '<p class="hero-sub">Check new items and mark them claimed once returned.</p>'
        "</div>",
        unsafe_allow_html=True,
    )
    items, error = api_get("/items")
    if error:
        st.error(error)
        return
    items = items or []
    unclaimed = [item for item in items if item.get("status") != "claimed"]
    claimed = [item for item in items if item.get("status") == "claimed"]
    places = sorted({item.get("place") for item in items if item.get("place")})
    render_stat_cards(items, unclaimed, claimed, places)

    filter_cols = st.columns([1.2, 2], gap="medium")
    with filter_cols[0]:
        status_filter = st.segmented_control(
            "Status",
            ["All", "Unclaimed", "Claimed"],
            default="All",
            key="admin_status_filter",
        ) or "All"
    with filter_cols[1]:
        query = st.text_input(
            "Search by place or note",
            key="admin_search",
            placeholder="Place or note…",
        )

    needle = query.strip().lower()
    filtered = []
    for item in sorted(items, key=lambda row: row.get("item_id", 0), reverse=True):
        status = item.get("status") or "unclaimed"
        if status_filter == "Claimed" and status != "claimed":
            continue
        if status_filter == "Unclaimed" and status == "claimed":
            continue
        if needle:
            haystack = (
                f"{item.get('place') or ''} {item.get('note') or ''}".lower()
            )
            if needle not in haystack:
                continue
        filtered.append(item)

    if not items:
        render_empty("📋", "No reports yet.")
        return
    if not filtered:
        render_empty("🔍", "No items match this filter.")
        return

    for item in filtered:
        status = item.get("status") or "unclaimed"
        status_class = "claimed" if status == "claimed" else "unclaimed"
        item_id = item.get("item_id")
        place = html.escape(str(item.get("place") or "No spot given"))
        note = html.escape(str(item.get("note") or "No note."))
        found_on = html.escape(str(item.get("found_on") or ""))
        src = html.escape(image_src(item), quote=True)
        with st.container(key=f"admin_item_{item_id}"):
            col_img, col_id, col_info, col_status, col_action = st.columns(
                [0.9, 0.7, 3, 1.5, 1.3], vertical_alignment="center"
            )
            with col_img:
                st.markdown(
                    f'<img class="admin-thumb" src="{src}" alt="Found item">',
                    unsafe_allow_html=True,
                )
            with col_id:
                st.markdown(
                    f'<div class="admin-id">#{html.escape(str(item_id))}</div>',
                    unsafe_allow_html=True,
                )
            with col_info:
                st.markdown(
                    f'<div class="admin-place">{place}</div>'
                    f'<div class="admin-note">{note}</div>',
                    unsafe_allow_html=True,
                )
            with col_status:
                st.markdown(
                    f'<span class="status-pill {status_class}">'
                    f'{html.escape(status.capitalize())}</span>'
                    f'<div class="admin-date">{found_on}</div>',
                    unsafe_allow_html=True,
                )
            with col_action:
                if status != "claimed" and st.button(
                    "Mark claimed",
                    key=f"claim_{item_id}",
                    width="stretch",
                ):
                    _, patch_error = api_patch(
                        f"/items/{item_id}/status", json={"status": "claimed"}
                    )
                    if patch_error:
                        st.error(patch_error)
                    else:
                        st.rerun()


if "page" not in st.session_state:
    st.session_state.page = "search"

navbar()
PAGES = {
    "search": explore,
    "report": report,
    "admin": admin,
    "about": about,
    "contact": contact,
    "signin": signin,
    "signup": signup,
}
PAGES[st.session_state.page]()
footer()

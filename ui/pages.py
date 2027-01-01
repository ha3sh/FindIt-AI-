import html

import streamlit as st

from components import (
    GITHUB_URL,
    LINKEDIN_URL,
    LOW_CONFIDENCE,
    api_get,
    api_patch,
    api_post,
    clear_session,
    contact_card,
    image_src,
    is_admin,
    is_signed_in,
    render_api_error,
    render_best_match,
    render_card,
    render_empty,
    render_live_numbers,
    render_stat_cards,
    section_head,
    tile_card,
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
    with st.spinner("Loading the board…"):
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
        '<div class="hero-dots" aria-hidden="true"><span class="hero-paginated-dot dot-1"></span>'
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
        render_api_error(error, "retry_board")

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
                    render_api_error(search_error, "retry_search")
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
                    with st.spinner("Posting your report…"):
                        created, error = api_post(
                            "/found",
                            files=files,
                            data={"place": place.strip(), "note": note.strip()},
                        )
                    if error:
                        render_api_error(error, "retry_report")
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
    with st.spinner("Loading items…"):
        items, error = api_get("/items")
    if error:
        render_api_error(error, "retry_admin")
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
        alt = html.escape(
            f"Found item #{item_id}: {item.get('place') or 'No spot given'}",
            quote=True,
        )
        with st.container(key=f"admin_item_{item_id}"):
            col_img, col_id, col_info, col_status, col_action = st.columns(
                [0.9, 0.7, 3, 1.5, 1.3], vertical_alignment="center"
            )
            with col_img:
                st.markdown(
                    f'<img class="admin-thumb" src="{src}" alt="{alt}">',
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
                    with st.spinner("Updating status…"):
                        _, patch_error = api_patch(
                            f"/items/{item_id}/status", json={"status": "claimed"}
                        )
                    if patch_error:
                        st.error(patch_error)
                    else:
                        st.rerun()

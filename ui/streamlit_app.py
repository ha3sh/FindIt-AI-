import html
import sys
from pathlib import Path

_UI_DIR = str(Path(__file__).resolve().parent)
if _UI_DIR not in sys.path:
    sys.path.insert(0, _UI_DIR)

import streamlit as st

from components import (
    GITHUB_URL,
    LINKEDIN_URL,
    api_post,
    clear_session,
    is_admin,
    is_signed_in,
)
from pages import about, admin, contact, explore, report, signin, signup

STYLE = (Path(__file__).with_name("style.css")).read_text(encoding="utf-8")

st.set_page_config(
    page_title="FindIt AI", page_icon="📍", layout="wide", initial_sidebar_state="collapsed"
)
st.markdown(f"<style>{STYLE}</style>", unsafe_allow_html=True)

NAV_ITEMS = [
    ("search", "I lost something"),
    ("report", "I found something"),
    ("about", "About"),
    ("admin", "Admin"),
]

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
                '<div class="topnav-brand"><div class="logo-tile" aria-hidden="true">📍</div>'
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

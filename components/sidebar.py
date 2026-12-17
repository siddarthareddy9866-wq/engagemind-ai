import streamlit as st

from backend import database as db
from backend.config import get_settings

LINKS = [
    ("views/guided_demo.py", "Guided demo", ":material/play_circle:"),
    ("views/dashboard.py", "Dashboard", ":material/dashboard:"),
    ("views/business_profiles.py", "Business profiles", ":material/storefront:"),
    ("views/post_management.py", "Posts", ":material/post_add:"),
    ("views/analytics.py", "Analytics", ":material/monitoring:"),
    ("views/ai_agent.py", "AI agent", ":material/smart_toy:"),
    ("views/content_generator.py", "Content generator", ":material/edit_note:"),
    ("views/hindsight_memory.py", "Memory center", ":material/memory:"),
    ("views/memory_comparison.py", "Before vs after", ":material/compare_arrows:"),
]


def render_sidebar() -> None:
    with st.sidebar:
        st.markdown('<div class="brand">EngageMind <b>AI</b></div>'
                    '<div class="tagline">Your audience has a memory. Now your AI does too.</div>',
                    unsafe_allow_html=True)
        st.caption(f"Signed in as {st.session_state['user']['name']}")
        if st.button("Log out", use_container_width=True):
            st.session_state.pop("user", None)
            st.session_state.pop("business_id", None)
            st.rerun()
        businesses = {b["id"]: b["name"] for b in db.list_businesses(st.session_state["user"]["id"])}
        if businesses:
            if st.session_state.get("business_id") not in businesses:
                st.session_state["business_id"] = next(iter(businesses))
            # Set by other pages that want to switch workspace before this widget exists.
            st.session_state["business_id"] = st.session_state.pop("switch_to", st.session_state["business_id"])
            st.selectbox("Workspace", list(businesses), format_func=businesses.get, key="business_id")
        else:
            st.session_state["business_id"] = None
        for page, label, icon in LINKS:
            st.page_link(page, label=label, icon=icon)
        st.divider()
        settings = get_settings()
        for name, ready in [("Groq", bool(settings.groq_api_key)), ("Hindsight", bool(settings.hindsight_api_key)
                            or "localhost" in settings.hindsight_base_url)]:
            st.caption(f"{'🟢' if ready else '🔴'} {name}: {'configured' if ready else 'not configured'}")

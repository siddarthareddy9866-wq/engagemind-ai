"""Design system: one stylesheet and a few reusable building blocks.

All user or model text placed inside raw HTML goes through html.escape.
"""
from html import escape

import streamlit as st

from backend import database as db

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
html, body, .stApp, .stApp button, .stApp input, .stApp textarea { font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif; }
.block-container { padding-top: 2.2rem; max-width: 1240px; }
h1, h2, h3, h4 { letter-spacing: -.02em; }
[data-testid="stSidebar"] { background: linear-gradient(180deg, #111433 0%, #1b1f4b 100%); }
[data-testid="stSidebar"] p, [data-testid="stSidebar"] span, [data-testid="stSidebar"] label { color: #e4e6ff; }
[data-testid="stSidebar"] [data-baseweb="select"] > div { background: #262a5c; border-color: #3b4085; }
[data-testid="stSidebar"] [data-baseweb="select"] div, [data-testid="stSidebar"] [data-baseweb="select"] span { color: #fff; }
[data-testid="stSidebar"] a:hover { background: rgba(255,255,255,.08); }
.brand { font-size: 1.35rem; font-weight: 800; color: #fff; }
.brand b { color: #8f8cff; }
.tagline { font-size: .76rem; color: #aab0e8; margin: -2px 0 10px; line-height: 1.4; }
.hero { background: linear-gradient(120deg, #1b1f4b, #3f37b8 65%, #0f8f8a); border-radius: 18px;
        padding: 22px 28px; margin-bottom: 20px; box-shadow: 0 10px 28px rgba(40,40,120,.18); }
.hero h1 { color: #fff; font-size: 1.65rem; margin: 0; padding: 0; }
.hero p { color: #dcdfff; margin: 6px 0 0; font-size: .93rem; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); gap: 14px; margin-bottom: 18px; }
.card { background: #fff; border: 1px solid #e7e8f3; border-radius: 14px; padding: 15px 18px;
        box-shadow: 0 3px 12px rgba(23,26,43,.05); }
.card .label { font-size: .72rem; text-transform: uppercase; letter-spacing: .07em; color: #6b7090; font-weight: 600; }
.card .value { font-size: 1.55rem; font-weight: 800; color: #171a2b; margin-top: 3px; }
.card .hint { font-size: .76rem; color: #7b809c; }
.pill { display: inline-block; padding: 3px 11px; border-radius: 99px; font-size: .74rem; font-weight: 700; margin: 0 6px 6px 0; }
.pill.ok { background: #e0f6ec; color: #0b6b43; } .pill.warn { background: #fff1d6; color: #8a5a00; }
.pill.bad { background: #fde5e5; color: #a12626; } .pill.info { background: #e8e9fd; color: #3730a3; }
.mem { background: #fff; border: 1px solid #e3e4f4; border-left: 4px solid #4f46e5; border-radius: 10px;
       padding: 11px 14px; margin-bottom: 10px; font-size: .88rem; }
.mem .meta { font-size: .73rem; color: #6b7090; font-weight: 700; margin-bottom: 3px; }
.empty { border: 1.5px dashed #c9cbe8; border-radius: 16px; padding: 34px; text-align: center; background: #fff; }
.empty h3 { margin: 0 0 6px; } .empty p { color: #6b7090; margin: 0; }
[data-testid="stPlotlyChart"] { background: #fff; border: 1px solid #e7e8f3; border-radius: 14px; padding: 6px; }
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button { border-radius: 10px; font-weight: 600; }
</style>
"""

MODE_LABELS = {
    "used": ("ok", "Hindsight memory used"),
    "off": ("info", "Memory not used"),
    "empty": ("warn", "Recall returned nothing: generated without memory"),
    "unavailable": ("bad", "Memory unavailable: generated without memory"),
}


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def header(title: str, subtitle: str) -> None:
    st.markdown(f'<div class="hero"><h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div>', unsafe_allow_html=True)


def pill(text: str, kind: str = "info") -> str:
    return f'<span class="pill {kind}">{escape(text)}</span>'


def pills(*items: str) -> None:
    st.markdown("".join(items), unsafe_allow_html=True)


def empty_state(title: str, text: str) -> None:
    st.markdown(f'<div class="empty"><h3>{escape(title)}</h3><p>{escape(text)}</p></div>', unsafe_allow_html=True)


def memory_card(meta: str, text: str) -> None:
    st.markdown(f'<div class="mem"><div class="meta">{escape(meta)}</div>{escape(text)}</div>', unsafe_allow_html=True)


def current_business() -> dict:
    """Return the selected workspace, or show an empty state and stop the page."""
    business = db.get_business(st.session_state.get("business_id") or 0)
    if not business:
        empty_state("No workspace selected",
                    "Create a business profile, or load the synthetic demo data from the Guided demo page.")
        st.write("")
        a, b = st.columns(2)
        a.page_link("views/guided_demo.py", label="Open guided demo", icon=":material/play_circle:")
        b.page_link("views/business_profiles.py", label="Create a business", icon=":material/add_business:")
        st.stop()
    return business


def show_result_status(result) -> None:
    kind, label = MODE_LABELS[result.memory_mode]
    extra = f" · {len(result.memories)} recalled" if result.memories else ""
    pills(pill(label + extra, kind))
    if result.memory_error:
        st.warning(result.memory_error + " Use the button again to retry.")


def show_memory_evidence(result) -> None:
    """What was recalled, and which items the model says it used."""
    if not result.memories:
        return
    if result.influences:
        st.markdown("**How past experience shaped this** (reported by the model, check against the memory text)")
        for item in result.influences:
            memory_card(f"{item['ref']} · {item['memory'].get('case_label', '')}: {item['influence']}",
                        item["memory"]["text"])
    else:
        st.info("Memories were supplied, but the model did not say that any of them changed its answer.")
    with st.expander(f"All {len(result.memories)} recalled memories"):
        for n, m in enumerate(result.memories, 1):
            memory_card(f"M{n} · {m.get('case_label', '')} · {m['type']} · {m['when'][:10]}", m["text"])


def show_flash() -> None:
    """One-time success message. The slot always exists, so tabs below it keep their place."""
    slot = st.empty()
    if message := st.session_state.pop("flash", None):
        slot.success(message)

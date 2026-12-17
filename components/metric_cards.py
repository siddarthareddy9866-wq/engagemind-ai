from html import escape

import streamlit as st


def cards(items: list[tuple]) -> None:
    """items = [(label, value, hint), ...] shown as a responsive grid."""
    html = "".join(
        f'<div class="card"><div class="label">{escape(str(label))}</div>'
        f'<div class="value">{escape(str(value))}</div><div class="hint">{escape(str(hint))}</div></div>'
        for label, value, hint in items)
    st.markdown(f'<div class="grid">{html}</div>', unsafe_allow_html=True)


def fmt_rate(value) -> str:
    return "n/a" if value is None else f"{value:.2f}%"

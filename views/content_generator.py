import streamlit as st

from backend.agent import as_list
from backend.models import CONTENT_TYPES, FORMATS, TONES
from backend.recommendations import generate_content
from components.reusable_ui import current_business, header, show_memory_evidence, show_result_status

header("Content generator", "Drafts grounded in your past performance and, when available, recalled experience.")
business = current_business()
bid = business["id"]

with st.form(f"gen{bid}"):
    a, b, c = st.columns(3)
    content_type = a.selectbox("What to create", CONTENT_TYPES)
    platform = b.selectbox("Platform", business["platforms"].split(","))
    content_format = c.selectbox("Content format", FORMATS, index=2)
    a, b = st.columns(2)
    domain = a.text_input("Business domain", business["industry"])
    audience = b.text_input("Target audience", business["audience"])
    a, b = st.columns(2)
    tone = a.selectbox("Tone", TONES)
    goal = b.text_input("Marketing goal", business["goals"])
    notes = st.text_input("Extra notes (optional)")
    use_memory = st.toggle("Use Hindsight memory", value=True)
    submitted = st.form_submit_button("Generate", type="primary")

if submitted:
    options = {"content_type": content_type, "platform": platform, "content_format": content_format,
               "domain": domain, "audience": audience, "tone": tone, "goal": goal, "notes": notes}
    with st.spinner("Recalling experiences and drafting..."):
        st.session_state[f"content{bid}"] = generate_content(business, options, use_memory)

if result := st.session_state.get(f"content{bid}"):
    if not result.ok:
        st.error(result.error + " Press Generate to retry.")
        st.stop()
    show_result_status(result)
    text = [f"# {result.data.get('title', 'Draft')}"]
    for section in result.data.get("sections") or []:
        if isinstance(section, dict):
            text.append(f"## {section.get('heading', '')}\n{section.get('body', '')}")
        else:
            text.append(str(section))
    if tags := as_list(result.data.get("hashtags")):
        text.append(" ".join(tags))
    body = "\n\n".join(text)
    with st.container(border=True):
        st.markdown(body)
        if result.data.get("rationale"):
            st.caption(f"Why: {result.data['rationale']}")
    st.download_button("Download as Markdown", body, "engagemind_draft.md")
    st.caption("AI draft. Check facts, claims and hashtags before publishing.")
    show_memory_evidence(result)
else:
    st.caption("Fill in the options and press Generate.")

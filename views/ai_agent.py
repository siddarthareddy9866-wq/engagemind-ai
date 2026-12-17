import streamlit as st

from backend import database as db
from backend import memory_service
from backend.agent import as_list, ask
from backend.engagement import patterns, to_frame
from backend.groq_service import GroqService
from backend.hindsight_service import HindsightService
from components.reusable_ui import (current_business, header, show_memory_evidence, show_result_status)

QUESTIONS = ["What type of posts perform best for my business?", "Why did my recent post receive low engagement?",
             "What should I post next?", "Which topics should I focus on?", "Suggest a weekly content strategy.",
             "What did we learn from our previous posts?",
             "Compare my recent performance with previous performance."]

header("AI engagement agent", "Ask about your own data. Relevant past experiences are recalled from Hindsight first.")
business = current_business()
bid = business["id"]

if not GroqService().configured:
    st.error("The AI agent is unavailable: add GROQ_API_KEY to .env and restart. Analytics still works.")

use_memory = st.toggle("Use Hindsight memory", value=True)
picked = st.pills("Suggested questions", QUESTIONS, key=f"q{bid}")
typed = st.chat_input("Ask about this business's performance")
question = typed or (picked if picked != st.session_state.get(f"asked{bid}") else None)

if question:
    st.session_state[f"asked{bid}"] = picked
    with st.spinner("Recalling experiences and analysing your data..."):
        st.session_state[f"answer{bid}"] = (question, ask(business, question, use_memory))

if f"answer{bid}" not in st.session_state:
    found = patterns(to_frame(db.get_posts(bid)))
    st.markdown("**Measured so far (calculated in Python, no AI)**")
    lines = [f"- {p['value']} ({p['dimension']}): {p['lift_pct']:+.0f}% vs average, {p['posts']} posts"
             for p in found["strong"][:3] + found["weak"][:3]]
    st.markdown("\n".join(lines) or "Add more posts to see patterns.")
    st.stop()

question, result = st.session_state[f"answer{bid}"]
with st.chat_message("user"):
    st.text(question)
with st.chat_message("assistant"):
    if not result.ok:
        st.error(result.error)
        if st.button("Retry"):
            st.session_state[f"answer{bid}"] = (question, ask(business, question, use_memory))
            st.rerun()
        st.stop()
    show_result_status(result)
    st.markdown(str(result.data.get("answer", "")))
    for key, title in [("measured_facts", "Facts cited from your data"), ("hypotheses", "Hypotheses (not proven)"),
                       ("next_actions", "Next actions")]:
        if items := as_list(result.data.get(key)):
            st.markdown(f"**{title}**")
            st.markdown("\n".join(f"- {i}" for i in items))
    show_memory_evidence(result)
    if st.button("Ask again", help="Re-run this question, for example after retaining a new outcome"):
        with st.spinner("Recalling experiences and analysing your data..."):
            st.session_state[f"answer{bid}"] = (question, ask(business, question, use_memory))
        st.rerun()

st.divider()
st.markdown("**Record what actually happened**")
st.caption("A confirmed outcome becomes a new experience the agent can recall next time.")
with st.form(f"feedback{bid}", clear_on_submit=True):
    rating = st.radio("Was this recommendation useful?", ["Useful", "Partly", "Not useful"], horizontal=True)
    note = st.text_area("What happened when you tried it (or why you rejected it)?")
    retain_now = st.checkbox("Retain in Hindsight now", value=True)
    if st.form_submit_button("Save outcome", type="primary"):
        try:
            fid = db.add_feedback(bid, note, rating, result.data.get("_recommendation_id"))
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.success("Outcome saved in the database.")
            if retain_now:
                items = [i for i in memory_service.build_experiences(bid) if i["document_id"] == f"outcome-{fid}"]
                if not items:  # feedback without a linked recommendation is stored as a lesson
                    items = [i for i in memory_service.build_experiences(bid) if i["document_id"] == f"lesson-{fid}"]
                with st.spinner("Retaining in Hindsight..."):
                    done = memory_service.retain_items(business, items, HindsightService())
                if done["retained"]:
                    st.success("Retained in Hindsight.")
                else:
                    st.error(f"Not retained: {done['error']} It stays pending; sync it in the Memory center.")

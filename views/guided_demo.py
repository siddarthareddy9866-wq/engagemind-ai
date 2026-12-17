import streamlit as st

from backend import database as db
from backend import memory_service
from backend.engagement import patterns, to_frame
from backend.hindsight_service import HindsightService
from backend.sample_data import load_demo_data
from components.reusable_ui import header, pill, pills, show_flash

header("Guided demo", "A technology startup learns from its own history. All demo businesses and figures are synthetic.")
show_flash()

tech = db.demo_map().get("tech")
business = db.get_business(tech) if tech else None
service = HindsightService()

with st.container(border=True):
    st.subheader("1. Load synthetic sample data")
    st.write("Four fictional businesses (technology, education, food, fashion) with 65 posts.")
    if business:
        pills(pill("Loaded", "ok"))
    if st.button("Load demo data", type="primary" if not business else "secondary"):
        created = load_demo_data()
        demo = db.demo_map().get("tech")
        if demo:
            st.session_state["switch_to"] = demo
        st.session_state["flash"] = f"Created {created} demo workspace(s)." if created else "Already loaded."
        st.rerun()
if not business:
    st.stop()
if st.session_state.get("business_id") != business["id"]:
    if st.button(f"Switch workspace to {business['name']}"):
        st.session_state["switch_to"] = business["id"]
        st.rerun()

with st.container(border=True):
    st.subheader("2. Analyse the history (Python)")
    found = patterns(to_frame(db.get_posts(business["id"])))
    for row in found["strong"][:4] + found["weak"][:4]:
        pills(pill(f"{row['value']}: {row['lift_pct']:+.0f}% vs average ({row['posts']} posts)",
                   "ok" if row["lift_pct"] > 0 else "warn"))
    st.page_link("views/analytics.py", label="Open full analytics", icon=":material/monitoring:")

with st.container(border=True):
    st.subheader("3. See the agent BEFORE it has memory (optional)")
    st.write("Run the comparison now to see that recall returns nothing for a new workspace.")
    st.page_link("views/memory_comparison.py", label="Open Before vs after", icon=":material/compare_arrows:")

with st.container(border=True):
    st.subheader("4. Retain experiences in Hindsight")
    plan = memory_service.sync_plan(business["id"])
    held = db.retained_documents(business["id"])
    st.write(f"{len(held)} retained · {len(plan['pending'])} waiting (post outcomes, patterns, team lessons, "
             "one campaign result).")
    if not service.configured:
        st.error("Set HINDSIGHT_API_KEY in .env to run this step. It will not be simulated.")
    if st.button("Retain experiences now", type="primary", disabled=not service.configured or not plan["pending"]):
        bar = st.progress(0.0, "Hindsight is processing the experiences...")
        done = memory_service.sync(business, service, bar.progress)
        if done["error"]:
            st.error(f"{done['error']} Retained {done['retained']}; press again to retry the rest.")
        else:
            st.session_state["flash"] = f"Retained {done['retained']} experiences in Hindsight."
            st.rerun()

with st.container(border=True):
    st.subheader("5. Ask: “Suggest our next social media campaign.”")
    st.write("Recall runs first; the recommendation shows which memories it used.")
    st.page_link("views/memory_comparison.py", label="Compare with and without memory",
                 icon=":material/compare_arrows:")
    st.page_link("views/ai_agent.py", label="Ask the AI agent", icon=":material/smart_toy:")

with st.container(border=True):
    st.subheader("6. Close the loop")
    st.write("On the AI agent page, record what happened and retain it. Ask again: the outcome can now be recalled.")
    st.page_link("views/hindsight_memory.py", label="Inspect memory and run Reflect", icon=":material/memory:")

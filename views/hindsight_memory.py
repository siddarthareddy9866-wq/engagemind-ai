import pandas as pd
import streamlit as st

from backend import database as db
from backend import memory_service
from backend.hindsight_service import HindsightService, MemoryUnavailable, bank_id_for
from components import charts
from components.metric_cards import cards
from components.reusable_ui import current_business, empty_state, header, memory_card, pill, pills, show_flash

header("Hindsight memory center", "Retain experiences, recall them, and let Hindsight reflect on them.")
business = current_business()
bid = business["id"]
service = HindsightService()

show_flash()

if not service.configured:
    pills(pill("Memory unavailable: not configured", "bad"))
    st.error("Hindsight is not configured, so nothing can be retained or recalled. No local substitute is used.")
    st.markdown("1. Sign up at https://ui.hindsight.ai and create an API key.\n"
                "2. Copy `.env.example` to `.env` and set `HINDSIGHT_API_KEY`.\n"
                "3. Restart the app, then press **Test connection**.")
with st.container():  # fixed slot so the tabs below do not reset
    if st.button("Test connection / retry"):
        try:
            with st.spinner("Contacting Hindsight..."):
                service.check()
            pills(pill("Connected: server reachable and key accepted", "ok"))
        except MemoryUnavailable as exc:
            pills(pill("Memory unavailable", "bad"))
            st.error(str(exc))

plan = memory_service.sync_plan(bid)
held = db.retained_documents(bid)
logs = db.memory_logs(bid)
cards([("Experiences in Hindsight", len(held), "per successful calls"),
       ("Waiting to retain", len(plan["pending"]), "new or changed"),
       ("Stale", len(plan["stale"]), "to be removed"),
       ("Recalls run", sum(x["operation"] == "recall" and x["status"] == "success" for x in logs), "successful")])
st.caption(f"Workspace: {business['name']} · Memory bank: {bank_id_for(business)}")

retain_tab, records, recall_tab, reflect_tab, lessons = st.tabs(
    ["Retain", "Memory records", "Recall", "Reflect", "Add experience"])

with retain_tab:
    st.write("Python selects notable posts (30% or more above or below average), format/topic/platform "
             "patterns, and your confirmed lessons, outcomes and campaign results.")
    if plan["pending"] or plan["stale"]:
        for item in plan["pending"]:
            memory_card(f"PENDING · {item['case_label']} · {item['kind']} · {business['name']}", item["content"])
        for row in plan["stale"]:
            memory_card(f"STALE · {row['case_label']} (will be deleted from Hindsight)", row["content"])
        if st.button("Sync with Hindsight", type="primary", disabled=not service.configured):
            bar = st.progress(0.0, "Retaining experiences. Hindsight extracts facts, so this can take a while.")
            done = memory_service.sync(business, service, bar.progress)
            if done["error"]:
                st.error(f"{done['error']} Retained {done['retained']}, not retained {done['failed']}. "
                         "Press Sync to retry.")
            else:
                st.session_state["flash"] = f"Retained {done['retained']}, removed {done['removed']}."
                st.rerun()
    elif plan["all"]:
        st.success("Everything is up to date.")
    else:
        empty_state("Nothing to retain", "Add at least 4 posts with metrics, or record a lesson.")

with records:
    st.markdown("**Experiences sent by this app** (audit log of retain calls)")
    retains = [x for x in logs if x["operation"] in ("retain", "delete")]
    if retains:
        st.dataframe(pd.DataFrame([{"Stored": x["created_at"], "Business": business["name"], "Case": x["case_label"],
                                    "ID": x["document_id"], "Operation": x["operation"], "Status": x["status"],
                                    "Content": x["content"], "Error": x["detail"]} for x in retains]),
                     hide_index=True, width="stretch")
        count, points = set(), []
        for x in sorted(retains, key=lambda r: r["id"]):
            if x["status"] == "success":
                (count.add if x["operation"] == "retain" else count.discard)(x["document_id"])
                points.append({"step": len(points) + 1, "experiences": len(count)})
        if points:
            charts.memory_growth(pd.DataFrame(points))
    else:
        st.caption("No retain calls yet.")
    st.markdown("**What Hindsight currently holds** (fetched live: facts it extracted from those experiences)")
    if st.button("Load from Hindsight", disabled=not service.configured):
        try:
            with st.spinner("Loading..."):
                st.session_state[f"live{bid}"] = service.list_memories(bank_id_for(business))
        except MemoryUnavailable as exc:
            st.session_state.pop(f"live{bid}", None)
            st.error(str(exc))
    if live := st.session_state.get(f"live{bid}"):
        st.caption(f"{live['total']} memory unit(s); showing up to 100.")
        for m in live["items"]:
            kind = m.get("fact_type") or m.get("type") or "memory"
            doc = m.get("document_id") or ""
            when = str(m.get("mentioned_at") or m.get("date") or "")[:10]
            memory_card(f"{kind} · {held.get(doc, {}).get('case_label') or doc or 'consolidated'} · {when}",
                        str(m.get("text", "")))

with recall_tab:
    query = st.text_input("Recall query", "Which kinds of posts worked and which did not?")
    if st.button("Recall", type="primary", disabled=not service.configured):
        try:
            with st.spinner("Recalling..."):
                st.session_state[f"recall{bid}"] = memory_service.recall(business, query, service)
        except MemoryUnavailable as exc:
            st.session_state.pop(f"recall{bid}", None)
            st.error(f"{exc} Press Recall to retry.")
    results = st.session_state.get(f"recall{bid}")
    if results == []:
        st.info("Hindsight returned no memories for this query.")
    for n, m in enumerate(results or [], 1):
        memory_card(f"{n}. {m['case_label']} · {m['type']} · {m['when'][:10]}", m["text"])

with reflect_tab:
    query = st.text_area("Reflection question",
                         "What higher-level patterns do you see in what this audience responds to?")
    if st.button("Reflect", type="primary", disabled=not service.configured):
        try:
            with st.spinner("Hindsight is reflecting..."):
                st.session_state[f"reflect{bid}"] = memory_service.reflect(business, query, service)
        except MemoryUnavailable as exc:
            st.session_state.pop(f"reflect{bid}", None)
            st.error(f"{exc} Press Reflect to retry.")
    if answer := st.session_state.get(f"reflect{bid}"):
        if answer["text"]:
            st.markdown(answer["text"])
            st.caption("Written by Hindsight Reflect from this bank's memories. Treat interpretations as hypotheses.")
            with st.expander(f"Based on {len(answer['facts'])} memories"):
                for f in answer["facts"]:
                    memory_card(f"{f['type']} · {held.get(f['document_id'], {}).get('case_label', '')}", f["text"])
        else:
            st.info("This bank has no memories yet.")

with lessons:
    st.write("Record what your team has confirmed. It is saved in SQLite, then retained when you sync.")
    with st.form(f"lesson{bid}", clear_on_submit=True):
        note = st.text_area("Confirmed lesson (for example, something customers told you)")
        if st.form_submit_button("Save lesson"):
            try:
                db.add_feedback(bid, note)
                st.session_state["flash"] = "Lesson saved. Open the Retain tab and sync."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    with st.form(f"campaign{bid}", clear_on_submit=True):
        name = st.text_input("Campaign name")
        goal = st.text_input("Campaign goal")
        outcome = st.text_area("What was the result?")
        if st.form_submit_button("Save campaign result"):
            try:
                db.add_campaign(bid, name, goal, outcome)
                st.session_state["flash"] = "Campaign saved. Open the Retain tab and sync."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
    if campaigns := db.list_campaigns(bid):
        st.dataframe(pd.DataFrame(campaigns)[["name", "goal", "result", "created_at"]], hide_index=True,
                     width="stretch")

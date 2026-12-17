import pandas as pd
import streamlit as st

from backend.agent import as_list
from backend.recommendations import compare, plan_differences
from components.reusable_ui import current_business, header, show_memory_evidence, show_result_status

header("Before vs after memory", "Same business data, same request, same model settings. Only Hindsight recall differs.")
business = current_business()
bid = business["id"]
request = st.text_input("Request", "Suggest our next social media campaign.", key=f"req{bid}")
st.caption("Team lessons, outcomes and campaign results are not in the post table. The agent only gets them "
           "through Hindsight, so that extra information is one honest source of difference. Model sampling "
           "can also cause small wording differences.")

if st.button("Run comparison", type="primary"):
    with st.spinner("Generating both recommendations..."):
        st.session_state[f"cmp{bid}"] = compare(business, request)

pair = st.session_state.get(f"cmp{bid}")
if not pair:
    st.stop()

without, with_memory = pair
for column, result, title in zip(st.columns(2), pair, ["Without Hindsight", "With Hindsight"]):
    with column.container(border=True):
        st.subheader(title)
        if not result.ok:
            st.error(result.error)
            continue
        show_result_status(result)
        plan = result.data
        st.markdown(f"#### {plan.get('campaign_title', '')}")
        st.markdown(str(plan.get("summary", "")))
        st.markdown(f"**Format:** {plan.get('format', '')}  \n**Topic:** {plan.get('topic', '')}  \n"
                    f"**Platform:** {plan.get('platform', '')}  \n**Hook:** {plan.get('hook', '')}")
        st.markdown("\n".join(f"- {a}" for a in as_list(plan.get("actions"))))
        st.caption(str(plan.get("rationale", "")))

if without.ok and with_memory.ok:
    st.subheader("What changed, and why")
    if with_memory.memory_mode != "used":
        st.warning("No memory reached the second run, so this is not a memory comparison. Any difference below "
                   "is model variation. Retain experiences in the Memory center, then run again.")
    rows = plan_differences(without.data, with_memory.data)
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    core = [r for r in rows if r["Field"] in ("Format", "Topic", "Platform") and r["Changed"] == "Yes"]
    if with_memory.memory_mode == "used":
        if core:
            st.write("The core choice differs in: " + ", ".join(r["Field"].lower() for r in core) +
                     ". The memories the model says it relied on are listed below. A different answer is not "
                     "proof of a better one; only publishing and measuring can show that.")
        else:
            st.write("Format, topic and platform are the same with and without memory. Here the post data alone "
                     "already led to the same core choice; memory changed at most the details.")
    show_memory_evidence(with_memory)

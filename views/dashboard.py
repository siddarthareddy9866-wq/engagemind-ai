import pandas as pd
import streamlit as st

from backend import database as db
from backend.engagement import FORMULA, describe_post, group_performance, summary, to_frame
from components import charts
from components.metric_cards import cards, fmt_rate
from components.reusable_ui import current_business, empty_state, header

header("Dashboard", "Every number here is calculated in Python from the posts stored in this workspace.")
business = current_business()
if business["id"] in db.demo_map().values():
    st.caption("SYNTHETIC DEMONSTRATION DATA: this business and its figures are fictional.")
df = to_frame(db.get_posts(business["id"]))
if df.empty:
    empty_state("No posts yet", "Add posts by hand or import a CSV on the Posts page.")
    st.stop()

s = summary(df)
cards([("Posts analysed", s["posts"], f"{s['rated_posts']} with a rate"),
       ("Total engagement", f"{s['engagements']:,}", "likes + comments + shares"),
       ("Avg engagement rate", fmt_rate(s["avg_rate"]), "mean of post rates"),
       ("Total reach", f"{s['reach']:,}", "sum across posts"),
       ("Likes", f"{s['likes']:,}", ""), ("Comments", f"{s['comments']:,}", ""), ("Shares", f"{s['shares']:,}", "")])
st.caption(FORMULA)

left, right = st.columns(2)
for column, key, title in [(left, "best", "Best-performing post"), (right, "worst", "Lowest-performing post")]:
    post = s[key]
    with column.container(border=True):
        st.markdown(f"**{title}**")
        if post:
            st.markdown(f"#### {post['rate']:.2f}%")
            st.text(f"{post['platform']} · {post['content_format']} · {post['topic']}\n{post['caption'][:110]}")

charts.trend(df)
left, right = st.columns(2)
with left:
    charts.rate_bars(group_performance(df, "platform"), "platform", "Mean rate by platform (%)")
with right:
    charts.rate_bars(group_performance(df, "topic"), "topic", "Mean rate by topic (%)")

frames = []
for other in db.list_businesses(st.session_state["user"]["id"]):
    f = to_frame(db.get_posts(other["id"]))
    f["domain"] = other["industry"]
    frames.append(f)
combined = pd.concat(frames).dropna(subset=["rate"])
if not combined.empty:
    st.subheader("Domain-wise content performance")
    st.caption("Across all workspaces in your local database. This cross-workspace view is never sent to the AI.")
    charts.domain_heatmap(combined.pivot_table(index="domain", columns="content_format", values="rate"))

st.subheader("Recent activity")
activity = [(p["created_at"], "Post added", f"{p['platform']} · {p['topic']}") for p in db.get_posts(business["id"])]
activity += [(r["created_at"], "AI recommendation", r["request"][:90]) for r in db.list_recommendations(business["id"])]
activity += [(m["created_at"], f"Hindsight {m['operation']} ({m['status']})", m["case_label"] or m["content"][:90])
             for m in db.memory_logs(business["id"], 30)]
st.dataframe(pd.DataFrame(sorted(activity, reverse=True)[:10], columns=["When", "Activity", "Detail"]),
             hide_index=True, width="stretch")
with st.expander("Most recent posts"):
    for p in df.sort_values("posted_date", ascending=False).head(5).to_dict("records"):
        st.text(describe_post(p))

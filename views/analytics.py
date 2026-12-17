import pandas as pd
import streamlit as st

from backend import database as db
from backend.engagement import FORMULA, group_performance, patterns, period_comparison, to_frame, summary
from components import charts
from components.metric_cards import cards, fmt_rate
from components.reusable_ui import current_business, empty_state, header

header("Engagement analytics", "Measured facts only. Nothing on this page is written by an AI.")
business = current_business()
df = to_frame(db.get_posts(business["id"]))
if df.empty:
    empty_state("Nothing to analyse yet", "Add some posts first.")
    st.stop()

st.info(f"**{FORMULA}**. A post missing any of these values has no rate and is left out of rate averages. "
        "The average rate is the mean of post rates; the weighted rate is total engagement ÷ total reach.")
platform = st.segmented_control("Platform", ["All", "Instagram", "LinkedIn"], default="All") or "All"
if platform != "All":
    df = df[df["platform"] == platform]
    if df.empty:
        st.warning(f"No {platform} posts in this workspace.")
        st.stop()

s = summary(df)
cards([("Average rate", fmt_rate(s["avg_rate"]), f"{s['rated_posts']} posts"),
       ("Weighted rate", fmt_rate(s["weighted_rate"]), "by reach"),
       ("Reach", f"{s['reach']:,}", ""), ("Impressions", f"{s['impressions']:,}", "")])

c = period_comparison(df)
st.subheader(f"Last {c['days']} days vs the {c['days']} days before")
st.caption(f"Window ends at the newest post ({c['end']}).")
a, b, d = st.columns(3)
for column, label, key, fmt in [(a, "Average rate", "avg_rate", "{:.2f}%"), (b, "Posts", "posts", "{}"),
                                (d, "Engagements", "engagements", "{:,}")]:
    new, old = c["recent"][key], c["previous"][key]
    delta = None if new is None or old is None or not c["previous"]["posts"] else round(new - old, 2)
    column.metric(label, "n/a" if new is None else fmt.format(new), delta)

charts.trend(df)
charts.totals_over_time(df)
charts.reach_impressions(df)
left, right = st.columns(2)
with left:
    charts.rate_bars(group_performance(df, "content_format"), "content_format", "Mean rate by format (%)")
with right:
    charts.rate_bars(group_performance(df, "topic"), "topic", "Mean rate by topic (%)")

st.subheader("Strong and weak patterns")
st.caption("Groups with at least 2 posts that differ from the overall average by 10% or more. "
           "These are correlations in your data, not proven causes.")
found = patterns(df)
for column, key, title in zip(st.columns(2), ["strong", "weak"], ["Above average", "Below average"]):
    column.markdown(f"**{title}**")
    if found[key]:
        column.dataframe(pd.DataFrame(found[key]), hide_index=True, width="stretch")
    else:
        column.write("No clear pattern.")
with st.expander("Platform table"):
    st.dataframe(group_performance(df, "platform"), hide_index=True, width="stretch")

from datetime import date

import pandas as pd
import streamlit as st

from backend import database as db
from backend.csv_service import import_rows, parse_csv, template_csv
from backend.engagement import to_frame
from backend.models import FORMATS, METRICS, PLATFORMS
from components.reusable_ui import current_business, empty_state, header, show_flash

header("Posts", "Add posts by hand or import a CSV. EngageMind does not connect to or fetch from social platforms.")
business = current_business()
bid = business["id"]
show_flash()


def post_form(key: str, current: dict | None = None):
    current = current or {}
    with st.form(key, clear_on_submit=not current):
        a, b, c = st.columns(3)
        day = a.date_input("Posting date", date.fromisoformat(current["posted_date"]) if current else date.today(),
                           max_value=date.today())
        platform = b.selectbox("Platform", PLATFORMS, index=PLATFORMS.index(current.get("platform", PLATFORMS[0])))
        fmt = c.selectbox("Content format", FORMATS, index=FORMATS.index(current.get("content_format", FORMATS[0])))
        topic = st.text_input("Topic", current.get("topic", ""), max_chars=80)
        caption = st.text_area("Caption", current.get("caption", ""), max_chars=2200)
        values = {}
        for column, metric in zip(st.columns(len(METRICS)), METRICS):
            values[metric] = column.number_input(metric.title(), min_value=0, step=1, value=current.get(metric),
                                                 placeholder="not recorded")
        if st.form_submit_button("Save changes" if current else "Add post", type="primary"):
            return {"posted_date": day.isoformat(), "platform": platform, "content_format": fmt,
                    "topic": topic, "caption": caption, **values}
    return None


def save(action, message):
    try:
        action()
    except ValueError as exc:
        st.error(str(exc))
        return
    st.session_state["flash"] = message
    st.rerun()


listing, add, upload = st.tabs(["All posts", "Add manually", "Import CSV"])
with add:
    if post := post_form(f"add{bid}"):
        save(lambda: db.add_post(bid, post), "Post added.")

with upload:
    st.download_button("Download CSV template", template_csv(), "engagemind_posts_template.csv", "text/csv")
    st.caption("Required: posted_date, platform, content_format, topic. Optional: caption, likes, comments, "
               "shares, reach, impressions. Blank numbers stay blank and are not counted as zero.")
    file = st.file_uploader("CSV file", type=["csv"], key=f"csv{bid}")
    if file:
        parsed = parse_csv(file.getvalue())
        for warning in parsed["warnings"]:
            st.warning(warning)
        if parsed["errors"]:
            st.error("Problems found:\n\n" + "\n".join(f"- {e}" for e in parsed["errors"][:15]))
        if parsed["rows"]:
            st.dataframe(pd.DataFrame(parsed["rows"]).head(20), hide_index=True, width="stretch")
            if st.button(f"Import {len(parsed['rows'])} valid row(s) into {business['name']}", type="primary"):
                added, skipped = import_rows(bid, parsed["rows"])
                st.session_state["flash"] = f"Imported {added} post(s); skipped {skipped} duplicate(s)."
                st.rerun()

with listing:
    posts = db.get_posts(bid)
    if not posts:
        empty_state("No posts yet", "Use 'Add manually' or 'Import CSV' above.")
    else:
        df = to_frame(posts).sort_values("posted_date", ascending=False)
        view = df.drop(columns=["business_id", "created_at"], errors="ignore")
        view["posted_date"] = view["posted_date"].dt.date
        st.dataframe(view, hide_index=True, width="stretch",
                     column_config={"rate": st.column_config.NumberColumn("engagement rate %", format="%.2f")})
        by_id = {p["id"]: p for p in posts}
        chosen = st.selectbox("Edit or delete a post", list(by_id)[::-1],
                              format_func=lambda i: f"#{i} · {by_id[i]['posted_date']} · {by_id[i]['topic']} · "
                                                    f"{by_id[i]['caption'][:50]}")
        if post := post_form(f"edit{chosen}", by_id[chosen]):
            save(lambda: db.update_post(bid, chosen, post),
                 "Post updated. Sync memory in the Memory center to update Hindsight.")
        sure = st.checkbox("Confirm deletion", key=f"del{chosen}")
        if st.button("Delete post", disabled=not sure):
            save(lambda: db.delete_post(bid, chosen),
                 "Post deleted. Sync memory in the Memory center to remove its experience from Hindsight.")

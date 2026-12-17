import streamlit as st

from backend import database as db
from backend.hindsight_service import HindsightService, MemoryUnavailable, bank_id_for
from backend.models import INDUSTRIES, PLATFORMS
from components.reusable_ui import header, show_flash

header("Business profiles", "Each business is a separate workspace with its own posts and its own memory bank.")
show_flash()


def profile_form(key: str, current: dict | None = None):
    current = current or {}
    with st.form(key, clear_on_submit=not current):
        name = st.text_input("Business name", current.get("name", ""), max_chars=120)
        options = [*INDUSTRIES, "Other (type below)"]
        industry = current.get("industry", INDUSTRIES[0])
        picked = st.selectbox("Industry", options,
                              index=options.index(industry) if industry in options else len(options) - 1)
        custom = st.text_input("Custom industry (used when 'Other' is selected)",
                               "" if industry in options else industry)
        description = st.text_area("Describe the business", current.get("description", ""))
        audience = st.text_area("Target audience", current.get("audience", ""))
        platforms = st.multiselect("Social platforms", PLATFORMS,
                                   default=current["platforms"].split(",") if current else PLATFORMS)
        goals = st.text_area("Marketing goals", current.get("goals", ""))
        if st.form_submit_button("Save profile" if current else "Create business", type="primary"):
            return {"name": name, "industry": custom if picked.startswith("Other") else picked,
                    "description": description, "audience": audience, "platforms": platforms, "goals": goals}
    return None


business = db.get_business(st.session_state.get("business_id") or 0)
new_tab, edit_tab = st.tabs(["Create a business", "Edit selected workspace"])
with new_tab:
    if data := profile_form("create"):
        try:
            st.session_state["switch_to"] = db.create_business(data, st.session_state["user"]["id"])
            st.session_state["flash"] = "Business created. It is now the selected workspace."
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
with edit_tab:
    if not business:
        st.info("Create a business first.")
    else:
        if data := profile_form(f"edit{business['id']}", business):
            try:
                db.update_business(business["id"], data)
                st.session_state["flash"] = "Profile saved."
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
        with st.expander("Delete this workspace"):
            st.write("Removes its posts, recommendations and logs, and its Hindsight memory bank.")
            local_only = st.checkbox("Delete locally even if the Hindsight bank cannot be deleted",
                                     key=f"local{business['id']}")
            sure = st.checkbox(f"I want to delete {business['name']}", key=f"sure{business['id']}")
            if st.button("Delete workspace", disabled=not sure):
                service = HindsightService()
                try:
                    if service.configured or db.retained_documents(business["id"]):
                        service.delete_bank(bank_id_for(business))
                except MemoryUnavailable as exc:
                    if not local_only:
                        st.error(f"{exc} Nothing was deleted.")
                        st.stop()
                db.delete_business(business["id"])
                st.session_state["flash"] = "Workspace deleted."
                st.rerun()

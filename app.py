"""EngageMind AI - run with:  streamlit run app.py"""
import streamlit as st

from backend import database as db
from components.reusable_ui import inject_css
from components.sidebar import LINKS, render_sidebar
from views.auth import render_auth

st.set_page_config(page_title="EngageMind AI", page_icon=":material/hub:", layout="wide")
db.init_db()
inject_css()
if not st.session_state.get("user"):
    render_auth()
    st.stop()
pages = [st.Page(path, title=title, icon=icon, default=path.endswith("dashboard.py"))
         for path, title, icon in LINKS]
navigation = st.navigation(pages, position="hidden")
render_sidebar()
navigation.run()

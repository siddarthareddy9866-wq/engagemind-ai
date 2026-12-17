"""EngageMind AI - run with:  streamlit run app.py"""
import streamlit as st

from backend import database as db
from components.reusable_ui import inject_css
from components.sidebar import LINKS, render_sidebar

st.set_page_config(page_title="EngageMind AI", page_icon=":material/hub:", layout="wide")
db.init_db()
inject_css()
pages = [st.Page(path, title=title, icon=icon, default=path.endswith("dashboard.py"))
         for path, title, icon in LINKS]
navigation = st.navigation(pages, position="hidden")
render_sidebar()
navigation.run()

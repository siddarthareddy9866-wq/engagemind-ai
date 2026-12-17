import streamlit as st
from backend import database as db


def render_auth():
    st.markdown("<div style='max-width:560px;margin:5vh auto 0;text-align:center'><h1>EngageMind <span style='color:#7667f5'>AI</span></h1><p>Your audience has a memory. Now your AI does too.</p></div>", unsafe_allow_html=True)
    left, center, right = st.columns([1, 2, 1])
    with center:
        login_tab, register_tab = st.tabs(["Login", "Create account"])
        with login_tab:
            st.subheader("Welcome back")
            with st.form("login_form"):
                email = st.text_input("Email", key="login_email")
                password = st.text_input("Password", type="password", key="login_password")
                submit = st.form_submit_button("Login", type="primary", use_container_width=True)
            if submit:
                user = db.authenticate_user(email, password)
                if user:
                    st.session_state["user"] = user
                    st.rerun()
                st.error("Email or password is incorrect.")
        with register_tab:
            st.subheader("Create your account")
            with st.form("register_form"):
                name = st.text_input("Full name")
                email = st.text_input("Email address", key="register_email")
                password = st.text_input("Password (minimum 8 characters)", type="password", key="register_password")
                confirm = st.text_input("Confirm password", type="password")
                submit = st.form_submit_button("Register", type="primary", use_container_width=True)
            if submit:
                if password != confirm:
                    st.error("Passwords do not match.")
                else:
                    try:
                        user_id = db.register_user(name, email, password)
                        st.session_state["user"] = {"id": user_id, "name": name.strip(), "email": email.strip().lower()}
                        st.success("Account created successfully.")
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))

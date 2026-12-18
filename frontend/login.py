"""Login and password reset page for BuildConnect."""

from __future__ import annotations

import streamlit as st

from backend.auth_service import login_user, request_password_reset, reset_password_with_token
from frontend.components import default_page_for_role, navigate_to


def render_login_page() -> None:
    col_l, col_mid, col_r = st.columns([1, 2, 1])
    with col_mid:
        st.markdown("## 🔐 Sign In to BuildConnect")
        st.caption("Access your Customer, Supplier, Delivery Staff, or Administrator portal.")

        tab_login, tab_reset = st.tabs(["Sign In", "Forgot / Reset Password"])

        with tab_login:
            redirect_target = None
            login_error = None
            with st.form("login_form"):
                identifier = st.text_input("Email or 10-Digit Mobile Number", placeholder="e.g., karthik.customer@buildconnect.in")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
                if submitted:
                    try:
                        user = login_user(identifier, password)
                        st.session_state["user"] = user
                        redirect_target = default_page_for_role(user["role"])
                        st.session_state["current_page"] = redirect_target
                    except Exception as exc:
                        login_error = str(exc)

            if login_error:
                st.error(login_error)
            if redirect_target:
                st.rerun()

            st.markdown("---")
            c_reg, c_home = st.columns(2)
            with c_reg:
                if st.button("New User? Create Account", key="login_to_reg", use_container_width=True):
                    navigate_to("register")
            with c_home:
                if st.button("← Back to Home", key="login_to_home", use_container_width=True):
                    navigate_to("home")

            with st.expander("📋 Demo / Academic Test Accounts (Seed Data)"):
                st.markdown(
                    """
                    | Role | Email | Password | City |
                    |---|---|---|---|
                    | Customer | `karthik.customer@buildconnect.in` | `Demo@1234` | Hyderabad |
                    | Customer | `lakshmi.builder@buildconnect.in` | `Demo@1234` | Guntur |
                    | Supplier (Approved) | `deccan.traders@buildconnect.in` | `Demo@1234` | Hyderabad |
                    | Supplier (Approved) | `amaravati.infra@buildconnect.in` | `Demo@1234` | Guntur |
                    | Supplier (Approved) | `krishna.steel@buildconnect.in` | `Demo@1234` | Vijayawada |
                    | Supplier (Approved) | `palnadu.bricks@buildconnect.in` | `Demo@1234` | Narasaraopet |
                    | Delivery Staff | `ramesh.delivery@buildconnect.in` | `Demo@1234` | Hyderabad |
                    | Administrator | `admin@buildconnect.in` | `Admin@BuildConnect2026` | Platform |
                    """
                )

        with tab_reset:
            st.info(
                "Password reset uses email verification via configured SMTP credentials. "
                "Request a verification token below, then enter it to set a new password."
            )
            with st.form("req_reset_form"):
                reset_email = st.text_input("Registered Email Address")
                req_btn = st.form_submit_button("Send Verification Token", use_container_width=True)
                if req_btn:
                    try:
                        msg = request_password_reset(reset_email)
                        st.success(msg)
                    except Exception as exc:
                        st.error(str(exc))

            with st.form("do_reset_form"):
                raw_token = st.text_input("Email Verification Token")
                new_pw = st.text_input("New Password", type="password")
                conf_pw = st.text_input("Confirm New Password", type="password")
                reset_btn = st.form_submit_button("Reset Password", type="primary", use_container_width=True)
                if reset_btn:
                    try:
                        reset_password_with_token(raw_token, new_pw, conf_pw)
                        st.success("Password updated! You can now sign in with your new password.")
                    except Exception as exc:
                        st.error(str(exc))

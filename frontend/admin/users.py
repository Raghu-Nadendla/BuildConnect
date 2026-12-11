"""Administrator User & Delivery Staff Management page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.admin_service import (
    create_delivery_staff_account,
    list_all_users,
    list_suppliers_admin,
    toggle_user_active,
)
from frontend.components import status_pill


def render_admin_users(user: dict) -> None:
    st.markdown("## 👥 User & Delivery Staff Management")

    tab_users, tab_del = st.tabs(["All Platform Users", "➕ Provision Delivery Staff"])

    with tab_users:
        role_f = st.selectbox("Filter by Role", ["All", "customer", "supplier", "delivery_staff", "admin"], key="au_role")
        users = list_all_users(user, role_filter=role_f)
        if not users:
            st.info("No users found.")
        else:
            for u in users:
                with st.container(border=True):
                    c1, c2, c3 = st.columns([2.5, 1.2, 1])
                    with c1:
                        st.markdown(f"**{u['full_name']}** ({u['role'].replace('_', ' ').title()})")
                        st.caption(f"Email: {u['email']} | Mobile: {u['mobile']} | Created: {str(u['created_at'])[:16]}")
                    with c2:
                        st.markdown(status_pill("Active" if u["is_active"] else "Inactive"), unsafe_allow_html=True)
                    with c3:
                        if int(u["user_id"]) != int(user["user_id"]):
                            new_st = not bool(u["is_active"])
                            lbl = "Deactivate" if u["is_active"] else "Activate"
                            if st.button(lbl, key=f"au_tog_{u['user_id']}", use_container_width=True):
                                try:
                                    toggle_user_active(user, u["user_id"], new_st)
                                    st.rerun()
                                except Exception as exc:
                                    st.error(str(exc))

    with tab_del:
        st.info("Delivery staff accounts can only be created by an Administrator (never via public registration).")
        sups = list_suppliers_admin(user, status_filter="approved")
        sup_opts = {"Platform-Wide (Unassigned to Single Supplier)": None, **{f"{s['business_name']} ({s['city']})": int(s["supplier_id"]) for s in sups}}
        with st.form("admin_create_del_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                full_name = st.text_input("Driver Full Name *")
                email = st.text_input("Email *")
                mobile = st.text_input("Mobile (10 digits) *")
                password = st.text_input("Initial Password *", type="password")
            with c2:
                vtype = st.text_input("Vehicle Type *", value="10-Ton Tipper Truck")
                vnum = st.text_input("Vehicle Registration Number *", placeholder="TS08AB1234")
                scity = st.text_input("Service City *", value="Hyderabad")
                lic = st.text_input("Driving License Number (Optional)")
            sel_sup = st.selectbox("Primary Linked Supplier", list(sup_opts.keys()))
            if st.form_submit_button("Create Delivery Staff Account", type="primary"):
                try:
                    create_delivery_staff_account(
                        user=user,
                        full_name=full_name,
                        email=email,
                        mobile=mobile,
                        password=password,
                        vehicle_type=vtype,
                        vehicle_number=vnum,
                        service_city=scity,
                        supplier_id=sup_opts[sel_sup],
                        license_number=lic,
                    )
                    st.success(f"Delivery staff account created for {full_name}!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

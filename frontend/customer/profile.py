"""Customer Profile, Saved Site Addresses, and Password Management."""

from __future__ import annotations

import streamlit as st

from backend.auth_service import change_password
from backend.customer_service import (
    add_address,
    delete_address,
    get_customer_profile,
    list_addresses,
    update_customer_profile,
)


def render_customer_profile(user: dict) -> None:
    st.markdown("## 👤 My Profile & Saved Construction Sites")
    prof = get_customer_profile(user)

    tab_prof, tab_addr, tab_pw = st.tabs(["Profile Details", "Construction Site Addresses", "Change Password"])

    with tab_prof:
        with st.form("cust_prof_form"):
            c1, c2 = st.columns(2)
            with c1:
                full_name = st.text_input("Full Name *", value=prof["full_name"])
                mobile = st.text_input("Mobile *", value=prof["mobile"])
                project = st.text_input("Project / Company Name", value=prof.get("company_or_project_name") or "")
                gstin = st.text_input("GSTIN (Optional)", value=prof.get("gstin") or "")
            with c2:
                state = st.text_input("Default State", value=prof.get("default_state") or "")
                city = st.text_input("Default City", value=prof.get("default_city") or "")
                area = st.text_input("Default Area", value=prof.get("default_area") or "")
                pin = st.text_input("Default PIN Code", value=prof.get("default_pincode") or "", max_chars=6)

            if st.form_submit_button("Save Profile", type="primary"):
                try:
                    update_customer_profile(user, full_name, mobile, project, state, city, area, pin, gstin)
                    st.session_state["user"]["full_name"] = full_name.strip()
                    st.session_state["user"]["mobile"] = mobile.strip()
                    st.success("Profile updated!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with tab_addr:
        addresses = list_addresses(user)
        for a in addresses:
            with st.container(border=True):
                c1, c2 = st.columns([4, 1])
                with c1:
                    def_tag = " · ⭐ Default" if a["is_default"] else ""
                    st.markdown(f"**{a['label']}**{def_tag}")
                    st.write(f"{a['recipient_name']} ({a['contact_phone']})")
                    st.caption(f"{a['address_line1']}, {a.get('address_line2') or ''}, {a['area']}, {a['city']}, {a['state']} - {a['pincode']}")
                with c2:
                    if st.button("🗑️ Delete", key=f"prof_del_addr_{a['address_id']}"):
                        delete_address(user, a["address_id"])
                        st.rerun()

        st.markdown("### ➕ Add New Site Address")
        with st.form("prof_add_addr"):
            a1, a2 = st.columns(2)
            with a1:
                lbl = st.text_input("Label *", value="New Site")
                recip = st.text_input("Site Contact Name *", value=prof["full_name"])
                phone = st.text_input("Site Phone *", value=prof["mobile"])
                line1 = st.text_input("Address Line 1 *")
                line2 = st.text_input("Address Line 2")
            with a2:
                area = st.text_input("Area *")
                city = st.text_input("City *", value=prof.get("default_city") or "Hyderabad")
                state = st.text_input("State *", value=prof.get("default_state") or "Telangana")
                pin = st.text_input("PIN Code *", max_chars=6)
                landmark = st.text_input("Landmark")
            is_def = st.checkbox("Set as Default", value=False)
            if st.form_submit_button("Add Address", type="primary"):
                try:
                    add_address(user, lbl, recip, phone, line1, line2, area, city, state, pin, landmark, is_def)
                    st.success("Address added!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with tab_pw:
        with st.form("cust_pw_form"):
            cur_pw = st.text_input("Current Password", type="password")
            new_pw = st.text_input("New Password", type="password")
            conf_pw = st.text_input("Confirm New Password", type="password")
            if st.form_submit_button("Update Password", type="primary"):
                try:
                    change_password(user, cur_pw, new_pw, conf_pw)
                    st.success("Password updated successfully!")
                except Exception as exc:
                    st.error(str(exc))

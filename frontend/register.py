"""Public registration page for Customers and Suppliers only."""

from __future__ import annotations

import streamlit as st

from backend.auth_service import register_customer, register_supplier
from frontend.components import navigate_to


def render_register_page() -> None:
    col_l, col_mid, col_r = st.columns([0.8, 2.4, 0.8])
    with col_mid:
        st.markdown("## 📝 Create a BuildConnect Account")
        st.caption(
            "Register as a Customer to order materials & compare quotes, or as a Supplier to list your products. "
            "(Administrator and Delivery Staff accounts can only be provisioned by a platform administrator.)"
        )

        tab_cust, tab_sup = st.tabs(["🏠 Customer Registration", "🏢 Supplier Registration"])

        with tab_cust:
            with st.form("reg_customer_form"):
                c1, c2 = st.columns(2)
                with c1:
                    full_name = st.text_input("Full Name *")
                    email = st.text_input("Email Address *")
                    mobile = st.text_input("Mobile Number (10 digits) *")
                    project_name = st.text_input("Project / Company Name (Optional)")
                with c2:
                    state = st.selectbox("State", ["Telangana", "Andhra Pradesh", "Karnataka", "Maharashtra", "Tamil Nadu", "Other"])
                    city = st.text_input("City *", value="Hyderabad")
                    area = st.text_input("Area / Locality")
                    pincode = st.text_input("PIN Code (6 digits)", max_chars=6)

                gstin = st.text_input("GSTIN (Optional, 15 characters)")
                p1, p2 = st.columns(2)
                with p1:
                    pw = st.text_input("Password * (min 8 chars, mixed case, digit, symbol)", type="password")
                with p2:
                    cpw = st.text_input("Confirm Password *", type="password")

                submitted = st.form_submit_button("Register as Customer", type="primary", use_container_width=True)
                if submitted:
                    try:
                        register_customer(
                            full_name=full_name,
                            email=email,
                            mobile=mobile,
                            password=pw,
                            confirm_password=cpw,
                            project_name=project_name,
                            state=state,
                            city=city,
                            area=area,
                            pincode=pincode,
                            gstin=gstin,
                        )
                        st.success("Customer account created successfully! Please sign in.")
                    except Exception as exc:
                        st.error(str(exc))

        with tab_sup:
            with st.form("reg_supplier_form"):
                c1, c2 = st.columns(2)
                with c1:
                    s_name = st.text_input("Owner / Contact Name *")
                    s_email = st.text_input("Business Email *")
                    s_mobile = st.text_input("Business Mobile (10 digits) *")
                    biz_name = st.text_input("Business / Trade Name *")
                    gstin = st.text_input("GSTIN (Optional, 15 characters)")
                with c2:
                    s_state = st.selectbox("State *", ["Telangana", "Andhra Pradesh", "Karnataka", "Maharashtra", "Tamil Nadu", "Other"], key="sup_state")
                    s_city = st.text_input("City *", value="Hyderabad", key="sup_city")
                    s_area = st.text_input("Area / Industrial Estate *", key="sup_area")
                    s_pin = st.text_input("PIN Code *", max_chars=6, key="sup_pin")
                    pan = st.text_input("PAN Number (Optional)")

                addr_line = st.text_input("Business Address Line *")
                svc_locs = st.text_input("Service Locations (comma-separated cities/areas)", placeholder="Hyderabad, Kukatpally, Miyapur")
                desc = st.text_area("About Your Business & Materials Supplied")
                d1, d2, d3 = st.columns(3)
                with d1:
                    del_avail = st.checkbox("Delivery Available", value=True)
                with d2:
                    base_del = st.number_input("Base Delivery Charge (₹)", min_value=0.0, value=500.0, step=50.0)
                with d3:
                    min_ord = st.number_input("Min Order Amount (₹)", min_value=0.0, value=1000.0, step=100.0)

                sp1, sp2 = st.columns(2)
                with sp1:
                    s_pw = st.text_input("Password *", type="password", key="sup_pw")
                with sp2:
                    s_cpw = st.text_input("Confirm Password *", type="password", key="sup_cpw")

                s_sub = st.form_submit_button("Submit Supplier Registration", type="primary", use_container_width=True)
                if s_sub:
                    try:
                        register_supplier(
                            full_name=s_name,
                            email=s_email,
                            mobile=s_mobile,
                            password=s_pw,
                            confirm_password=s_cpw,
                            business_name=biz_name,
                            address_line=addr_line,
                            area=s_area,
                            city=s_city,
                            state=s_state,
                            pincode=s_pin,
                            gstin=gstin,
                            pan_number=pan,
                            service_locations=svc_locs,
                            description=desc,
                            delivery_available=del_avail,
                            base_delivery_charge=base_del,
                            min_order_amount=min_ord,
                        )
                        st.success(
                            "Supplier registration submitted! Your business is pending verification by an administrator. You can log in to view status and set up your catalog."
                        )
                    except Exception as exc:
                        st.error(str(exc))

        st.markdown("---")
        c_log, c_home = st.columns(2)
        with c_log:
            if st.button("Already registered? Sign In", key="reg_to_login", use_container_width=True):
                navigate_to("login")
        with c_home:
            if st.button("← Back to Home", key="reg_to_home", use_container_width=True):
                navigate_to("home")

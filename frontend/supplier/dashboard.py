"""Supplier Dashboard, Business Profile, Subscriptions, Notifications & Messaging."""

from __future__ import annotations

import streamlit as st

from backend.supplier_service import (
    get_supplier_profile,
    get_supplier_sales_analytics,
    get_supplier_subscription,
    list_subscription_plans,
    switch_simulated_subscription,
    update_supplier_profile,
)
from frontend.components import (
    kpi_box,
    render_messaging_panel,
    render_notifications_panel,
    render_supplier_logo,
    section_selector,
    status_pill,
)
from utils.helpers import format_inr
from utils.validators import validate_image_upload


def render_supplier_dashboard(user: dict) -> None:
    prof = get_supplier_profile(user)
    analytics = get_supplier_sales_analytics(user)

    st.markdown(f"## 🏢 Supplier Portal — {prof['business_name']}")
    st.markdown(f"Verification Status: {status_pill(prof['verification_status'])}", unsafe_allow_html=True)
    if prof["verification_status"] == "pending":
        st.warning("Your business is awaiting admin verification. Once approved, your materials will appear on the public marketplace.")
    elif prof["verification_status"] == "rejected":
        st.error(f"Verification rejected: {prof.get('rejection_reason') or 'Please update your details and contact support.'}")

    totals = analytics["totals"]
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_box("Total Orders", str(totals["total_orders"]))
    with k2:
        kpi_box("Active Orders", str(totals["active_orders"] or 0))
    with k3:
        kpi_box("Gross Revenue", format_inr(totals["total_revenue"]))
    with k4:
        kpi_box("Quote Conversion", f"{analytics['quotation_stats']['conversion_rate']}%")

    section = section_selector(
        ["🏪 Business Profile & Settings", "💳 Subscription Plan (Demo)", "🔔 Notifications", "💬 Customer Messages"],
        key="sd_sec",
    )

    if section == "🏪 Business Profile & Settings":
        c_logo, c_form = st.columns([1, 3])
        with c_logo:
            render_supplier_logo(prof, width=150)
            st.caption(f"Rating: {prof['rating_avg']} ⭐ ({prof['rating_count']} reviews)")
        with c_form:
            with st.form("sup_biz_form"):
                b1, b2 = st.columns(2)
                with b1:
                    biz_name = st.text_input("Business Name *", value=prof["business_name"])
                    gstin = st.text_input("GSTIN", value=prof.get("gstin") or "")
                    addr = st.text_input("Address Line *", value=prof["address_line"])
                    area = st.text_input("Area *", value=prof["area"])
                    city = st.text_input("City *", value=prof["city"])
                with b2:
                    state = st.text_input("State *", value=prof["state"])
                    pin = st.text_input("PIN Code *", value=prof["pincode"], max_chars=6)
                    hours = st.text_input("Working Hours", value=prof["working_hours"])
                    svc_locs = st.text_input("Service Locations", value=prof.get("service_locations") or "")
                    del_avail = st.checkbox("Delivery Available", value=bool(prof["delivery_available"]))

                d1, d2, d3 = st.columns(3)
                with d1:
                    base_del = st.number_input("Base Delivery Charge (₹)", min_value=0.0, value=float(prof["base_delivery_charge"]), step=50.0)
                with d2:
                    free_th = st.number_input("Free Delivery Above (₹)", min_value=0.0, value=float(prof["free_delivery_threshold"]), step=500.0)
                with d3:
                    min_ord = st.number_input("Minimum Order (₹)", min_value=0.0, value=float(prof["min_order_amount"]), step=100.0)

                desc = st.text_area("Business Description", value=prof.get("description") or "")
                logo_file = st.file_uploader("Upload Business Logo (PNG/JPG/WEBP, stored persistently)", type=["png", "jpg", "jpeg", "webp"])

                if st.form_submit_button("💾 Save Business Details", type="primary"):
                    try:
                        l_bytes, l_mime = (None, None)
                        if logo_file is not None:
                            l_bytes, l_mime = validate_image_upload(logo_file)
                        update_supplier_profile(
                            user=user,
                            business_name=biz_name,
                            description=desc,
                            gstin=gstin,
                            address_line=addr,
                            area=area,
                            city=city,
                            state=state,
                            pincode=pin,
                            service_locations=svc_locs,
                            working_hours=hours,
                            delivery_available=del_avail,
                            base_delivery_charge=base_del,
                            free_delivery_threshold=free_th,
                            min_order_amount=min_ord,
                            logo_data=l_bytes,
                            logo_mime=l_mime,
                        )
                        st.session_state["user"]["business_name"] = biz_name.strip()
                        st.success("Business profile updated!")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

    elif section == "💳 Subscription Plan (Demo)":
        sub = get_supplier_subscription(user)
        st.info(
            "ℹ️ **Illustrative Supplier Revenue Model:** Subscription plans and platform order commissions are "
            "demonstration-only. Live subscription billing is disabled."
        )
        if sub:
            st.success(
                f"Active Plan: **{sub['plan_name']}** ({format_inr(sub['monthly_price'])}/month) · "
                f"Simulated Commission: **{sub['commission_percent']}%** · Max Products: **{sub['max_products']}**"
            )
        plans = list_subscription_plans()
        p_cols = st.columns(len(plans))
        for idx, pl in enumerate(plans):
            with p_cols[idx]:
                with st.container(border=True):
                    st.markdown(f"#### {pl['plan_name']}")
                    st.markdown(f"### {format_inr(pl['monthly_price'])}/mo")
                    st.caption(pl.get("description") or "")
                    st.write(f"• Max Products: **{pl['max_products']}**")
                    st.write(f"• Commission: **{pl['commission_percent']}%**")
                    st.write(f"• Featured Badge: **{'Yes' if pl['featured_listing'] else 'No'}**")
                    is_curr = sub and int(sub["plan_id"]) == int(pl["plan_id"])
                    if st.button(
                        "Current Plan" if is_curr else "Select Plan (Demo)",
                        disabled=bool(is_curr),
                        key=f"sub_sel_{pl['plan_id']}",
                        type="primary" if not is_curr else "secondary",
                        use_container_width=True,
                    ):
                        switch_simulated_subscription(user, pl["plan_id"])
                        st.success(f"Switched to {pl['plan_name']} (Simulated)!")
                        st.rerun()

    elif section == "🔔 Notifications":
        render_notifications_panel(user, key_prefix="sup_notif")

    else:
        render_messaging_panel(user, key_prefix="sup_msg")

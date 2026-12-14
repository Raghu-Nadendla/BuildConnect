"""Delivery Staff Dashboard with assigned, pending, completed KPIs and notifications."""

from __future__ import annotations

import streamlit as st

from backend.delivery_service import list_assigned_deliveries
from frontend.components import kpi_box, navigate_to, render_notifications_panel, status_pill


def render_delivery_dashboard(user: dict) -> None:
    st.markdown(f"## 🚛 Delivery Partner Dashboard — {user['full_name']}")
    deliveries = list_assigned_deliveries(user)

    pending_cnt = sum(1 for d in deliveries if d["delivery_status"] in ("Assigned", "Picked Up", "In Transit", "Out for Delivery"))
    completed_cnt = sum(1 for d in deliveries if d["delivery_status"] == "Delivered")
    failed_cnt = sum(1 for d in deliveries if d["delivery_status"] == "Delivery Failed")

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_box("Assigned Total", str(len(deliveries)))
    with k2:
        kpi_box("Pending / Active", str(pending_cnt))
    with k3:
        kpi_box("Completed", str(completed_cnt))
    with k4:
        kpi_box("Failed Attempts", str(failed_cnt))

    if st.button("📋 Open Assigned Deliveries & Update Status", type="primary"):
        navigate_to("delivery_assigned")

    tab_ov, tab_notif = st.tabs(["🚚 Active Schedule", "🔔 Notifications"])
    with tab_ov:
        if not deliveries:
            st.info("No deliveries assigned to you right now.")
        else:
            for d in deliveries:
                with st.container(border=True):
                    st.markdown(f"**{d['order_number']}** · {d['supplier_name']} → **{d['site_city']} ({d['site_pincode']})**")
                    st.markdown(status_pill(d["delivery_status"]), unsafe_allow_html=True)
                    st.write(f"📍 Site: {d['site_address']}, {d.get('site_area') or ''}, {d['site_city']}")
                    st.caption(f"Schedule: {d['scheduled_date']} ({d['scheduled_time_slot']}) · Contact: {d['site_recipient_name']} ({d['site_contact_phone']})")
    with tab_notif:
        render_notifications_panel(user, key_prefix="del_notif")

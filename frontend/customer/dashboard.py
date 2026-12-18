"""Customer Dashboard with KPIs, active orders, scheduled deliveries, notifications & messaging."""

from __future__ import annotations

import streamlit as st

from backend.customer_service import (
    create_complaint,
    get_customer_dashboard_summary,
    list_my_complaints,
)
from backend.order_service import list_customer_orders
from backend.quotation_service import list_customer_rfqs
from backend.supplier_service import list_public_suppliers
from frontend.components import (
    kpi_box,
    navigate_to,
    render_messaging_panel,
    render_notifications_panel,
    section_selector,
    status_pill,
)
from utils.helpers import format_inr


def render_customer_dashboard(user: dict) -> None:
    st.markdown(f"## 🏠 Customer Dashboard — {user['full_name']}")
    summary = get_customer_dashboard_summary(user)

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        kpi_box("Pending Quotes", str(summary["pending_quotations"]))
    with c2:
        kpi_box("Active Orders", str(summary["active_orders"]))
    with c3:
        kpi_box("Completed Orders", str(summary["completed_orders"]))
    with c4:
        kpi_box("Active Deliveries", str(summary["scheduled_deliveries"]))
    with c5:
        kpi_box("Total Spend", format_inr(summary["total_spend"]))

    q1, q2, q3, q4 = st.columns(4)
    with q1:
        if st.button("🔍 Find Suppliers", key="cd_sup", use_container_width=True):
            navigate_to("customer_suppliers")
    with q2:
        if st.button("🧱 Browse Materials", key="cd_mat", use_container_width=True):
            navigate_to("customer_products")
    with q3:
        if st.button("📑 New Bulk RFQ", key="cd_rfq", type="primary", use_container_width=True):
            navigate_to("customer_quotations")
    with q4:
        if st.button("🛒 Go to Cart", key="cd_cart", use_container_width=True):
            navigate_to("customer_cart")

    section = section_selector(
        ["📊 Overview & History", "🔔 Notifications", "💬 Supplier Messages", "⚠️ Complaints & Support"],
        key="cd_sec",
    )

    if section == "📊 Overview & History":
        orders = list_customer_orders(user)
        rfqs = list_customer_rfqs(user)

        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown("### 🚚 Recent Orders & Scheduled Deliveries")
            if not orders:
                st.info("You have not placed any orders yet.")
            else:
                for o in orders[:5]:
                    with st.container(border=True):
                        st.markdown(f"**{o['order_number']}** · {o['supplier_name']} — **{format_inr(o['total_amount'])}**")
                        st.markdown(
                            f"Order: {status_pill(o['order_status'])} · Delivery: {status_pill(o.get('delivery_status') or 'Pending')}",
                            unsafe_allow_html=True,
                        )
                        st.caption(f"Site: {o['site_city']} ({o['site_pincode']}) · Slot: {o['scheduled_delivery_date']} {o['scheduled_time_slot']}")

        with col_b:
            st.markdown("### 📑 Recent Quotation Requests (RFQs)")
            if not rfqs:
                st.info("No quotation requests submitted yet.")
            else:
                for r in rfqs[:5]:
                    with st.container(border=True):
                        st.markdown(f"**{r['rfq_number']}** — {r['title']}")
                        st.markdown(status_pill(r["status"]), unsafe_allow_html=True)
                        st.caption(
                            f"Invited: {r['suppliers_invited']} suppliers · Quotes Received: {r['quotes_received']} · Target Date: {r['required_delivery_date']}"
                        )

    elif section == "🔔 Notifications":
        render_notifications_panel(user, key_prefix="cust_notif")

    elif section == "💬 Supplier Messages":
        render_messaging_panel(user, key_prefix="cust_msg")

    else:
        st.markdown("### Raise a Support Ticket / Complaint")
        suppliers = list_public_suppliers(verified_only=True)
        orders = list_customer_orders(user)
        with st.form("cust_complaint_form"):
            subj = st.text_input("Subject *")
            ord_opts = {"None": None, **{f"{o['order_number']} ({o['supplier_name']})": o["order_id"] for o in orders}}
            sup_opts = {"None": None, **{f"{s['business_name']} ({s['city']})": s["supplier_id"] for s in suppliers}}
            c_o, c_s = st.columns(2)
            with c_o:
                sel_ord = st.selectbox("Related Order (Optional)", list(ord_opts.keys()))
            with c_s:
                sel_sup = st.selectbox("Related Supplier (Optional)", list(sup_opts.keys()))
            desc = st.text_area("Describe the issue *")
            if st.form_submit_button("Submit Complaint", type="primary"):
                try:
                    create_complaint(user, subj, desc, order_id=ord_opts[sel_ord], supplier_id=sup_opts[sel_sup])
                    st.success("Complaint logged. Our admin team will review it shortly.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

        st.markdown("### My Complaints")
        comps = list_my_complaints(user)
        if not comps:
            st.caption("No complaints filed.")
        else:
            for cp in comps:
                with st.container(border=True):
                    st.markdown(f"**#{cp['complaint_id']} — {cp['subject']}**")
                    st.markdown(status_pill(cp["status"]), unsafe_allow_html=True)
                    st.write(cp["description"])
                    if cp.get("admin_response"):
                        st.info(f"Admin Response: {cp['admin_response']}")

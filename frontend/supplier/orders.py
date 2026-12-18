"""Supplier Order Management, Delivery Staff Assignment, and PDF Invoice Generation."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.delivery_service import list_available_delivery_staff
from backend.order_service import (
    get_order_details,
    list_supplier_orders,
    supplier_assign_delivery,
    supplier_update_order_status,
)
from frontend.components import status_pill
from utils.helpers import format_inr
from utils.invoice_generator import generate_invoice_pdf


@st.cache_data(ttl=30, show_spinner=False)
def _cached_delivery_staff(supplier_id: int) -> list[dict]:
    return list_available_delivery_staff(supplier_id)


def render_supplier_orders(user: dict) -> None:
    st.markdown("## 🚚 Manage Customer Orders & Dispatch")
    orders = list_supplier_orders(user)

    if not orders:
        st.info("No customer orders received yet.")
        return

    status_filter = st.selectbox(
        "Filter by Order Status",
        ["All", "pending", "confirmed", "preparing", "dispatched", "in_transit", "delivered", "cancelled"],
        key="so_filter",
    )
    filtered = [o for o in orders if status_filter == "All" or o["order_status"] == status_filter]
    if not filtered:
        st.info("No orders under selected filter.")
        return

    ord_map = {
        f"{o['order_number']} — {o['customer_name']} ({format_inr(o['total_amount'])} · {o['order_status'].title()})": int(o["order_id"])
        for o in filtered
    }
    chosen = st.selectbox("Select Order", list(ord_map.keys()), key="so_sel")
    order_id = ord_map[chosen]
    details = get_order_details(user, order_id)
    order = details["order"]
    items = details["items"]
    payment = details["payment"]
    invoice = details["invoice"]

    with st.container(border=True):
        c1, c2, c3 = st.columns([2, 1.4, 1.4])
        with c1:
            st.markdown(f"### {order['order_number']}")
            st.write(f"Customer: **{order['customer_name']}** ({order['site_contact_phone']})")
            st.write(f"Site: {order['site_address']}, {order['site_area'] or ''}, {order['site_city']} - {order['site_pincode']}")
            st.caption(f"Scheduled: {order['scheduled_delivery_date']} ({order['scheduled_time_slot']})")
            if order.get("reschedule_requested_date"):
                st.warning(
                    f"Reschedule requested: {order['reschedule_requested_date']} ({order['reschedule_requested_slot']}) — {order.get('reschedule_reason') or ''}"
                )
        with c2:
            st.markdown(f"Order: {status_pill(order['order_status'])}", unsafe_allow_html=True)
            st.markdown(f"Payment: {status_pill(order['payment_status'])}", unsafe_allow_html=True)
            st.markdown(f"Delivery: {status_pill(order.get('delivery_status') or 'Unassigned')}", unsafe_allow_html=True)
        with c3:
            st.markdown(f"### {format_inr(order['total_amount'])}")
            if invoice:
                pdf_key = f"_sup_pdf_cache_{order_id}_{order.get('updated_at')}_{order['order_status']}_{order['payment_status']}"
                pdf_bytes = st.session_state.get(pdf_key)
                if pdf_bytes is None:
                    pdf_bytes = generate_invoice_pdf(invoice, order, items, payment)
                    st.session_state[pdf_key] = pdf_bytes
                st.download_button(
                    "📄 Download PDF Invoice",
                    data=pdf_bytes,
                    file_name=f"{invoice['invoice_number']}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )

    if items:
        st.dataframe(
            pd.DataFrame(items)[["product_name", "brand", "grade", "quantity", "unit", "unit_price", "line_total"]],
            use_container_width=True,
        )
    else:
        st.info("No line items found for this order.")

    if order["order_status"] not in ("delivered", "cancelled"):
        col_u, col_d = st.columns(2)
        with col_u:
            with st.form(f"so_status_{order_id}"):
                st.markdown("#### Update Order Status")
                new_st = st.selectbox("Status", ["confirmed", "preparing", "dispatched", "cancelled"])
                rem = st.text_input("Remarks / Dispatch Note")
                if st.form_submit_button("Update Status", type="primary"):
                    try:
                        supplier_update_order_status(user, order_id, new_st, rem)
                        st.success(f"Order updated to {new_st}!")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

        with col_d:
            staff_list = _cached_delivery_staff(user["supplier_id"])
            with st.form(f"so_assign_{order_id}"):
                st.markdown("#### Assign Delivery Partner")
                if not staff_list:
                    st.warning("No active delivery staff available.")
                    st.form_submit_button("Assign", disabled=True)
                else:
                    s_map = {
                        f"{s['full_name']} — {s['vehicle_type']} ({s['vehicle_number']}, {s['service_city']})": int(s["delivery_staff_id"])
                        for s in staff_list
                    }
                    sel_s = st.selectbox("Delivery Staff", list(s_map.keys()))
                    d_notes = st.text_input("Dispatch Instructions", value="Handle with tarpaulin cover.")
                    if st.form_submit_button("Assign & Schedule Dispatch", type="primary"):
                        try:
                            supplier_assign_delivery(user, order_id, s_map[sel_s], d_notes)
                            st.success("Delivery partner assigned!")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))

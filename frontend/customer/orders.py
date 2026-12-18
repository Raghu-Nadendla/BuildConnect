"""Customer Order Tracking, Rescheduling, Delivery Confirmation, PDF Invoices, and Reviews."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd
import streamlit as st

from backend.order_service import (
    VALID_TIME_SLOTS,
    confirm_customer_delivery,
    get_order_details,
    list_customer_orders,
    request_delivery_reschedule,
)
from backend.payment_service import list_customer_payments
from backend.review_service import submit_review
from frontend.components import section_selector, status_pill
from utils.helpers import format_inr, now_ist
from utils.invoice_generator import generate_invoice_pdf


def render_customer_orders(user: dict) -> None:
    st.markdown("## 📦 My Orders, Deliveries, Invoices & Reviews")

    section = section_selector(["🚚 Order Tracking & Invoices", "💳 Payment History"], key="co_sec")

    if section == "🚚 Order Tracking & Invoices":
        orders = list_customer_orders(user)
        if not orders:
            st.info("No orders placed yet.")
            return

        ord_map = {
            f"{o['order_number']} — {o['supplier_name']} ({format_inr(o['total_amount'])} · {o['order_status'].title()})": int(o["order_id"])
            for o in orders
        }
        chosen = st.selectbox("Select Order to View Details", list(ord_map.keys()), key="co_sel")
        order_id = ord_map[chosen]
        details = get_order_details(user, order_id)
        order = details["order"]
        items = details["items"]
        history = details["history"]
        payment = details["payment"]
        invoice = details["invoice"]

        with st.container(border=True):
            c1, c2, c3 = st.columns([2, 1.5, 1.5])
            with c1:
                st.markdown(f"### {order['order_number']}")
                st.write(f"🏢 Supplier: **{order['supplier_name']}** ({order['supplier_city']})")
                st.write(f"📍 Site: {order['site_address']}, {order['site_area'] or ''}, {order['site_city']} - {order['site_pincode']}")
                if order.get("special_instructions"):
                    st.caption(f"Instructions: {order['special_instructions']}")
            with c2:
                st.markdown(f"Order: {status_pill(order['order_status'])}", unsafe_allow_html=True)
                st.markdown(f"Payment: {status_pill(order['payment_status'])}", unsafe_allow_html=True)
                st.markdown(f"Delivery: {status_pill(order.get('delivery_status') or 'Pending')}", unsafe_allow_html=True)
                st.caption(f"Scheduled: {order['scheduled_delivery_date']} ({order['scheduled_time_slot']})")
            with c3:
                st.markdown(f"### {format_inr(order['total_amount'])}")
                st.caption(
                    f"Subtotal: {format_inr(order['subtotal_amount'])}\n"
                    f"Discount: -{format_inr(order['discount_amount'])}\n"
                    f"GST: {format_inr(order['gst_amount'])}\n"
                    f"Delivery: {format_inr(order['delivery_charge'])}"
                )
                if invoice:
                    pdf_key = f"_pdf_cache_{order_id}_{order.get('updated_at')}_{order['order_status']}_{order['payment_status']}"
                    pdf_bytes = st.session_state.get(pdf_key)
                    if pdf_bytes is None:
                        pdf_bytes = generate_invoice_pdf(invoice, order, items, payment)
                        st.session_state[pdf_key] = pdf_bytes
                    st.download_button(
                        "📄 Download PDF Invoice",
                        data=pdf_bytes,
                        file_name=f"{invoice['invoice_number']}.pdf",
                        mime="application/pdf",
                        type="primary",
                        use_container_width=True,
                        key=f"dl_inv_{order_id}",
                    )

        st.markdown("#### 🧱 Ordered Materials")
        if items:
            st.dataframe(
                pd.DataFrame(items)[["product_name", "brand", "grade", "quantity", "unit", "unit_price", "line_discount", "line_gst", "line_total"]],
                use_container_width=True,
            )
        else:
            st.info("No line items found for this order.")

        col_hist, col_act = st.columns(2)
        with col_hist:
            st.markdown("#### 🕒 Order & Delivery Timeline")
            for h in history:
                st.write(f"• **{h['status'].replace('_', ' ').title()}** ({str(h['created_at'])[:16]}) — {h.get('remarks') or ''}")
            if order.get("proof_image_data"):
                st.markdown("**Proof of Delivery Image:**")
                st.image(bytes(order["proof_image_data"]), width=260)

        with col_act:
            if order["order_status"] == "delivered" and not order.get("customer_confirmed_delivery"):
                if st.button("✅ Confirm Delivery Received at Site", key=f"conf_del_{order_id}", type="primary", use_container_width=True):
                    confirm_customer_delivery(user, order_id)
                    st.success("Delivery confirmed!")
                    st.rerun()

            if order["order_status"] not in ("delivered", "cancelled"):
                with st.expander("📅 Request Delivery Reschedule"):
                    with st.form(f"resched_{order_id}"):
                        new_d = st.date_input("New Delivery Date", min_value=now_ist().date() + timedelta(days=1))
                        new_s = st.selectbox("New Time Slot", sorted(VALID_TIME_SLOTS))
                        reason = st.text_input("Reason for Reschedule")
                        if st.form_submit_button("Submit Reschedule Request"):
                            try:
                                request_delivery_reschedule(user, order_id, new_d.strftime("%Y-%m-%d"), new_s, reason)
                                st.success("Reschedule request sent to supplier.")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

            if order["order_status"] == "delivered":
                with st.expander("⭐ Rate Supplier, Material Quality & Delivery"):
                    with st.form(f"rev_{order_id}"):
                        ov = st.slider("Overall Rating", 1, 5, 5)
                        ql = st.slider("Material Quality Rating", 1, 5, 5)
                        dl = st.slider("Delivery Punctuality Rating", 1, 5, 5)
                        cmt = st.text_area("Feedback / Review")
                        if st.form_submit_button("Submit Verified Review", type="primary"):
                            try:
                                submit_review(user, order_id, ov, ql, dl, cmt)
                                st.success("Thank you! Your review has been published.")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

    else:
        payments = list_customer_payments(user)
        if not payments:
            st.info("No payment transactions recorded yet.")
        else:
            df_pay = pd.DataFrame(payments)[
                ["order_number", "supplier_name", "payment_method", "transaction_reference", "amount", "payment_status", "invoice_number", "created_at"]
            ]
            st.dataframe(df_pay, use_container_width=True)
            st.caption("ℹ️ Demonstration payment ledger. Live gateway charges are disabled.")

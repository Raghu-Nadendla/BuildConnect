"""Administrator Order Monitoring, Complaints, and Review Moderation page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.admin_service import (
    list_all_complaints,
    list_all_orders_admin,
    list_all_reviews_admin,
    moderate_review,
    resolve_complaint,
)
from frontend.components import status_pill


def render_admin_orders(user: dict) -> None:
    st.markdown("## 📦 Platform Orders, Complaints & Reviews")

    tab_ord, tab_comp, tab_rev = st.tabs(["Orders & Payments", "Customer Complaints", "Review Moderation"])

    with tab_ord:
        st_filter = st.selectbox(
            "Filter Order Status",
            ["All", "pending", "confirmed", "preparing", "dispatched", "in_transit", "delivered", "cancelled"],
            key="ao_filter",
        )
        orders = list_all_orders_admin(user, status_filter=st_filter)
        if not orders:
            st.info("No orders found.")
        else:
            df = pd.DataFrame(orders)[
                [
                    "order_number",
                    "customer_name",
                    "supplier_name",
                    "site_city",
                    "total_amount",
                    "platform_commission",
                    "order_status",
                    "payment_method",
                    "payment_status",
                    "delivery_status",
                    "created_at",
                ]
            ]
            st.dataframe(df, use_container_width=True)

    with tab_comp:
        comps = list_all_complaints(user)
        if not comps:
            st.info("No complaints logged.")
        else:
            for cp in comps:
                with st.container(border=True):
                    c1, c2 = st.columns([2, 1.5])
                    with c1:
                        st.markdown(f"**#{cp['complaint_id']} — {cp['subject']}**")
                        st.markdown(status_pill(cp["status"]), unsafe_allow_html=True)
                        st.write(f"Raised by: {cp['raised_by']} ({cp['raised_role']}) | Order: {cp.get('order_number') or '-'} | Supplier: {cp.get('supplier_name') or '-'}")
                        st.write(cp["description"])
                    with c2:
                        with st.form(f"adm_cp_{cp['complaint_id']}"):
                            nst = st.selectbox("Status", ["open", "in_review", "resolved", "closed"], index=["open", "in_review", "resolved", "closed"].index(cp["status"]))
                            resp = st.text_area("Admin Resolution Note", value=cp.get("admin_response") or "")
                            if st.form_submit_button("Update Complaint", type="primary"):
                                resolve_complaint(user, cp["complaint_id"], nst, resp)
                                st.success("Complaint updated!")
                                st.rerun()

    with tab_rev:
        revs = list_all_reviews_admin(user)
        if not revs:
            st.info("No reviews yet.")
        else:
            for r in revs:
                with st.container(border=True):
                    c1, c2 = st.columns([3, 1])
                    with c1:
                        st.markdown(f"**{r['supplier_name']}** · Order {r['order_number']} · By {r['customer_name']}")
                        st.markdown(status_pill("Approved" if r["is_approved"] else "Hidden"), unsafe_allow_html=True)
                        st.write(f"Overall: {r['overall_rating']}/5 · Quality: {r['quality_rating']}/5 · Delivery: {r['delivery_rating']}/5")
                        st.caption(r.get("comment") or "")
                    with c2:
                        new_app = not bool(r["is_approved"])
                        if st.button("Hide" if r["is_approved"] else "Approve", key=f"adm_rev_{r['review_id']}", use_container_width=True):
                            moderate_review(user, r["review_id"], new_app)
                            st.rerun()

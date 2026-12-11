"""Administrator Supplier Verification & Listing Moderation page."""

from __future__ import annotations

import streamlit as st

from backend.admin_service import (
    list_suppliers_admin,
    review_supplier_verification,
    toggle_supplier_featured,
)
from frontend.components import status_pill
from utils.helpers import render_stars


def render_admin_suppliers(user: dict) -> None:
    st.markdown("## 🏢 Supplier Approvals & Verification")

    status_f = st.selectbox("Filter by Verification Status", ["All", "pending", "approved", "rejected"], key="as_filter")
    suppliers = list_suppliers_admin(user, status_filter=status_f)

    if not suppliers:
        st.info("No suppliers match this filter.")
        return

    for s in suppliers:
        with st.container(border=True):
            c1, c2 = st.columns([2.3, 1.5])
            with c1:
                st.markdown(f"### {s['business_name']} ({s['city']}, {s['state']})")
                st.markdown(status_pill(s["verification_status"]), unsafe_allow_html=True)
                st.write(f"Owner: {s['owner_name']} ({s['email']}, {s['mobile']})")
                st.write(f"GSTIN: `{s.get('gstin') or 'Not Provided'}` · PIN: {s['pincode']} · Plan: {s.get('plan_name') or 'Free Plan'}")
                st.caption(f"Address: {s['address_line']}, {s['area']} | Rating: {render_stars(s['rating_avg'])}")
            with c2:
                reason = st.text_input("Approval / Rejection Notes", key=f"as_rsn_{s['supplier_id']}")
                b1, b2 = st.columns(2)
                with b1:
                    if st.button("✅ Approve", key=f"as_app_{s['supplier_id']}", type="primary", use_container_width=True):
                        review_supplier_verification(user, s["supplier_id"], "approved", reason)
                        st.success("Supplier approved!")
                        st.rerun()
                with b2:
                    if st.button("❌ Reject", key=f"as_rej_{s['supplier_id']}", use_container_width=True):
                        review_supplier_verification(user, s["supplier_id"], "rejected", reason or "Verification failed")
                        st.warning("Supplier rejected.")
                        st.rerun()

                feat_lbl = "Remove Featured" if s["is_featured"] else "Mark Featured"
                if st.button(feat_lbl, key=f"as_feat_{s['supplier_id']}", use_container_width=True):
                    toggle_supplier_featured(user, s["supplier_id"], not bool(s["is_featured"]))
                    st.rerun()

"""Delivery Staff Assigned Orders, Status Updates, and Proof-of-Delivery Upload."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.delivery_service import (
    ALLOWED_DELIVERY_STATUSES,
    list_assigned_deliveries,
    update_delivery_status,
)
from frontend.components import status_pill
from utils.validators import validate_image_upload


def render_assigned_deliveries(user: dict) -> None:
    st.markdown("## 📦 Assigned Deliveries & Dispatch Updates")

    status_filter = st.selectbox("Filter by Status", ["All"] + ALLOWED_DELIVERY_STATUSES, key="da_filter")
    deliveries = list_assigned_deliveries(user, status_filter=status_filter)

    if not deliveries:
        st.info("No assigned deliveries match this filter.")
        return

    for d in deliveries:
        with st.container(border=True):
            c1, c2 = st.columns([2, 1.4])
            with c1:
                st.markdown(f"### {d['order_number']} — {d['site_city']} ({d['site_pincode']})")
                st.markdown(status_pill(d["delivery_status"]), unsafe_allow_html=True)
                st.write(f"**Pickup:** {d['supplier_name']} ({d['supplier_address']}, {d['supplier_city']})")
                st.write(f"**Drop Site:** {d['site_recipient_name']} ({d['site_contact_phone']}) — {d['site_address']}, {d.get('site_area') or ''}")
                st.caption(f"Scheduled: {d['scheduled_date']} ({d['scheduled_time_slot']})")
                if d.get("special_instructions"):
                    st.info(f"Site Instructions: {d['special_instructions']}")
                if d.get("dispatch_notes"):
                    st.caption(f"Dispatch Notes: {d['dispatch_notes']}")
                if d.get("items"):
                    st.dataframe(pd.DataFrame(d["items"]), use_container_width=True)
                if d.get("proof_image_data"):
                    st.markdown("**Uploaded Proof of Delivery:**")
                    st.image(bytes(d["proof_image_data"]), width=220)
            with c2:
                with st.form(f"del_upd_{d['delivery_id']}"):
                    curr_idx = ALLOWED_DELIVERY_STATUSES.index(d["delivery_status"]) if d["delivery_status"] in ALLOWED_DELIVERY_STATUSES else 0
                    new_status = st.selectbox("Update Delivery Status", ALLOWED_DELIVERY_STATUSES, index=curr_idx, key=f"ds_st_{d['delivery_id']}")
                    remarks = st.text_area("Delivery Remarks / Confirmation Note", value=d.get("delivery_remarks") or "", key=f"ds_rm_{d['delivery_id']}")
                    pod = st.file_uploader("Optional Proof of Delivery Photo", type=["png", "jpg", "jpeg", "webp"], key=f"ds_pod_{d['delivery_id']}")
                    if st.form_submit_button("Save Delivery Update", type="primary", use_container_width=True):
                        try:
                            p_bytes, p_mime = (None, None)
                            if pod is not None:
                                p_bytes, p_mime = validate_image_upload(pod)
                            update_delivery_status(user, d["delivery_id"], new_status, remarks, p_bytes, p_mime)
                            st.success(f"Delivery updated to '{new_status}'!")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))

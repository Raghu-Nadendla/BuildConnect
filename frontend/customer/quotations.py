"""Customer Request for Quotation (RFQ), side-by-side comparison, and conversion to order."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd
import streamlit as st

from backend.customer_service import list_addresses
from backend.order_service import VALID_TIME_SLOTS
from backend.product_service import list_categories
from backend.quotation_service import (
    convert_quotation_to_order,
    create_quotation_request,
    get_rfq_comparison,
    list_customer_rfqs,
    respond_to_quotation,
)
from backend.supplier_service import list_public_suppliers
from frontend.components import navigate_to, status_pill
from utils.helpers import format_inr, now_ist, render_stars
from utils.security import generate_idempotency_key


def render_customer_quotations(user: dict) -> None:
    st.markdown("## 📑 Bulk Quotations (RFQ) & Supplier Comparison")

    tab_list, tab_new = st.tabs(["📊 My RFQs & Compare Quotes", "➕ Create New Bulk RFQ"])

    with tab_new:
        categories = list_categories(active_only=True)
        suppliers = list_public_suppliers(verified_only=True)
        cat_map = {c["name"]: c for c in categories}

        if "rfq_draft_items" not in st.session_state:
            st.session_state["rfq_draft_items"] = []

        st.markdown("### 1. Add Material Requirements")
        with st.form("rfq_add_item_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            with c1:
                cat_name = st.selectbox("Category *", list(cat_map.keys()))
                mat_name = st.text_input("Material Name *", placeholder="e.g., OPC 53 Grade Cement")
            with c2:
                pref_brand = st.text_input("Preferred Brand", placeholder="e.g., UltraTech / Any")
                req_grade = st.text_input("Required Grade", placeholder="e.g., OPC 53 / Fe 550D")
            with c3:
                unit = st.text_input("Measurement Unit *", value="Bag (50 kg)")
                qty = st.number_input("Required Quantity *", min_value=1.0, value=100.0, step=10.0)
            specs = st.text_input("Technical / Delivery Specifications", placeholder="IS code, batch freshness, packing...")
            if st.form_submit_button("➕ Add Requirement Line"):
                if not mat_name.strip():
                    st.error("Material name is required.")
                else:
                    st.session_state["rfq_draft_items"].append(
                        {
                            "category_id": cat_map[cat_name]["category_id"],
                            "category_name": cat_name,
                            "material_name": mat_name.strip(),
                            "preferred_brand": pref_brand.strip(),
                            "required_grade": req_grade.strip(),
                            "unit": unit.strip() or cat_map[cat_name]["default_unit"],
                            "quantity": qty,
                            "specifications": specs.strip(),
                        }
                    )
                    st.rerun()

        draft_items = st.session_state["rfq_draft_items"]
        if draft_items:
            st.dataframe(pd.DataFrame(draft_items)[["category_name", "material_name", "preferred_brand", "required_grade", "quantity", "unit"]], use_container_width=True)
            if st.button("Clear Draft Lines", key="rfq_clear_draft"):
                st.session_state["rfq_draft_items"] = []
                st.rerun()
        else:
            st.info("Add one or more material lines above before sending the RFQ.")

        st.markdown("### 2. Select Suppliers & Site Details")
        sup_options = {f"{s['business_name']} ({s['city']} · ⭐ {s['rating_avg']})": int(s["supplier_id"]) for s in suppliers}
        with st.form("rfq_submit_form"):
            selected_sups = st.multiselect("Invite Verified Suppliers *", list(sup_options.keys()), default=list(sup_options.keys())[:2])
            rfq_title = st.text_input("RFQ Project Title *", placeholder="e.g., G+2 Foundation Cement & Steel Package")
            d1, d2, d3 = st.columns(3)
            with d1:
                s_city = st.text_input("Site City *", value="Hyderabad")
            with d2:
                s_area = st.text_input("Site Area", value="Kukatpally")
            with d3:
                s_pin = st.text_input("Site PIN Code *", value="500072", max_chars=6)
            s_addr = st.text_input("Full Construction Site Address *")
            req_date = st.date_input("Required Delivery Date *", min_value=now_ist().date() + timedelta(days=1), value=now_ist().date() + timedelta(days=4))
            notes = st.text_area("Additional Notes for Suppliers")

            if st.form_submit_button("📤 Send Quotation Request", type="primary", use_container_width=True):
                try:
                    rfq_id = create_quotation_request(
                        user=user,
                        title=rfq_title,
                        site_address=s_addr,
                        site_city=s_city,
                        site_area=s_area,
                        site_pincode=s_pin,
                        required_delivery_date=req_date.strftime("%Y-%m-%d"),
                        notes=notes,
                        items=draft_items,
                        supplier_ids=[sup_options[k] for k in selected_sups],
                    )
                    st.session_state["rfq_draft_items"] = []
                    st.success(f"Quotation Request #{rfq_id} sent to {len(selected_sups)} supplier(s)!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with tab_list:
        rfqs = list_customer_rfqs(user)
        if not rfqs:
            st.info("You haven't created any quotation requests yet.")
            return

        rfq_labels = {
            f"{r['rfq_number']} — {r['title']} ({r['quotes_received']}/{r['suppliers_invited']} quotes · {r['status']})": int(r["rfq_id"])
            for r in rfqs
        }
        chosen_lbl = st.selectbox("Select RFQ to Inspect & Compare", list(rfq_labels.keys()), key="rfq_cmp_sel")
        data = get_rfq_comparison(user, rfq_labels[chosen_lbl])
        rfq = data["rfq"]
        rfq_items = data["rfq_items"]
        quotes = data["quotations"]

        with st.container(border=True):
            st.markdown(f"### {rfq['rfq_number']} — {rfq['title']}")
            st.markdown(status_pill(rfq["status"]), unsafe_allow_html=True)
            st.write(f"📍 {rfq['site_address']}, {rfq['site_area'] or ''}, {rfq['site_city']} - {rfq['site_pincode']}")
            st.caption(f"Target Delivery Date: {rfq['required_delivery_date']} | Notes: {rfq.get('notes') or '-'}")
            st.markdown("**Requested Items:**")
            if rfq_items:
                st.dataframe(
                    pd.DataFrame(rfq_items)[["category_name", "material_name", "preferred_brand", "required_grade", "quantity", "unit"]],
                    use_container_width=True,
                )
            else:
                st.info("No items attached to this RFQ.")

        st.markdown(f"### ⚖️ Side-by-Side Supplier Quotations ({len(quotes)})")
        if not quotes:
            st.info("Awaiting supplier quotations for this request.")
            return

        # Summary comparison table
        comp_rows = [
            {
                "Quote #": q["quote_number"],
                "Supplier": q["supplier_name"],
                "City": q["supplier_city"],
                "Rating": render_stars(q["rating_avg"]),
                "Subtotal": format_inr(q["subtotal_amount"]),
                "Discount": format_inr(q["discount_amount"]),
                "GST": format_inr(q["tax_amount"]),
                "Delivery": format_inr(q["delivery_charge"]),
                "Grand Total": format_inr(q["total_amount"]),
                "Est. Delivery": str(q.get("estimated_delivery_date") or "-"),
                "Valid Until": str(q["valid_until"]),
                "Status": q["status"].title(),
            }
            for q in quotes
        ]
        st.dataframe(pd.DataFrame(comp_rows), use_container_width=True)

        # Item-by-item normalized unit comparison
        item_comp = []
        for q in quotes:
            for qi in q["items"]:
                item_comp.append(
                    {
                        "Supplier": q["supplier_name"],
                        "Item": qi["item_name"],
                        "Brand": qi.get("brand") or "-",
                        "Grade": qi.get("grade") or "-",
                        "Unit": qi["unit"],
                        "Qty": float(qi["quantity"]),
                        "Unit Price (₹)": float(qi["unit_price"]),
                        "Disc %": float(qi["discount_percent"]),
                        "GST %": float(qi["gst_percent"]),
                        "Line Total (₹)": float(qi["line_total"]),
                    }
                )
        if item_comp:
            with st.expander("🔍 Item-by-Item Specification & Unit Price Comparison", expanded=True):
                st.dataframe(pd.DataFrame(item_comp), use_container_width=True)

        # Actions per quotation
        addresses = list_addresses(user)
        for q in quotes:
            with st.container(border=True):
                c1, c2 = st.columns([2.4, 1.4])
                with c1:
                    st.markdown(f"#### {q['quote_number']} — {q['supplier_name']} ({format_inr(q['total_amount'])})")
                    st.markdown(status_pill(q["status"]), unsafe_allow_html=True)
                    st.caption(f"Terms & Notes: {q.get('terms_and_notes') or 'Standard terms'}")
                with c2:
                    if q["status"] == "submitted":
                        b1, b2 = st.columns(2)
                        with b1:
                            if st.button("✅ Accept", key=f"qt_acc_{q['quotation_id']}", type="primary", use_container_width=True):
                                respond_to_quotation(user, q["quotation_id"], "accept")
                                st.success("Quotation accepted!")
                                st.rerun()
                        with b2:
                            if st.button("❌ Reject", key=f"qt_rej_{q['quotation_id']}", use_container_width=True):
                                respond_to_quotation(user, q["quotation_id"], "reject")
                                st.info("Quotation rejected.")
                                st.rerun()

                if q["status"] in ("accepted", "submitted"):
                    with st.expander(f"🚚 Convert {q['quote_number']} to Order"):
                        with st.form(f"conv_qt_{q['quotation_id']}"):
                            r_name = st.text_input("Recipient Name *", value=user["full_name"])
                            r_phone = st.text_input("Contact Phone *", value=user["mobile"])
                            r_addr = st.text_input("Site Address *", value=rfq["site_address"])
                            d_c1, d_c2, d_c3 = st.columns(3)
                            with d_c1:
                                r_area = st.text_input("Area", value=rfq.get("site_area") or "")
                            with d_c2:
                                r_city = st.text_input("City *", value=rfq["site_city"])
                            with d_c3:
                                r_state = st.text_input("State *", value="Telangana" if rfq["site_city"].lower() == "hyderabad" else "Andhra Pradesh")
                            r_pin = st.text_input("PIN Code *", value=rfq["site_pincode"], max_chars=6)

                            s_c1, s_c2 = st.columns(2)
                            with s_c1:
                                s_date = st.date_input("Delivery Date *", min_value=now_ist().date() + timedelta(days=1), value=now_ist().date() + timedelta(days=2))
                            with s_c2:
                                s_slot = st.selectbox("Time Slot *", sorted(VALID_TIME_SLOTS))

                            p_method = st.selectbox("Payment Method (Demo) *", ["Cash on Delivery", "Simulated UPI", "Bank Transfer Reference"])
                            p_ref = st.text_input("Transaction Reference (Optional)")
                            s_instr = st.text_area("Special Instructions")
                            if st.form_submit_button("Confirm & Convert to Order", type="primary"):
                                try:
                                    idem_key = f"qt-{q['quotation_id']}-{generate_idempotency_key()[:8]}"
                                    oid = convert_quotation_to_order(
                                        user=user,
                                        quotation_id=q["quotation_id"],
                                        site_recipient_name=r_name,
                                        site_contact_phone=r_phone,
                                        site_address=r_addr,
                                        site_area=r_area,
                                        site_city=r_city,
                                        site_state=r_state,
                                        site_pincode=r_pin,
                                        scheduled_delivery_date=s_date.strftime("%Y-%m-%d"),
                                        scheduled_time_slot=s_slot,
                                        payment_method=p_method,
                                        payment_reference=p_ref,
                                        special_instructions=s_instr,
                                        idempotency_key=idem_key,
                                    )
                                    st.success(f"Converted to Order #{oid}!")
                                    navigate_to("customer_orders")
                                except Exception as exc:
                                    st.error(str(exc))

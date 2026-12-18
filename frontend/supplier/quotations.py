"""Supplier Quotation Request Inbox and Quote Submission."""

from __future__ import annotations

from datetime import timedelta

import pandas as pd
import streamlit as st

from backend.product_service import list_supplier_products
from backend.quotation_service import get_rfq_comparison, list_supplier_rfqs, submit_supplier_quotation
from frontend.components import status_pill
from utils.helpers import format_inr, now_ist


def render_supplier_quotations(user: dict) -> None:
    st.markdown("## 📑 Customer Quotation Requests (RFQs)")
    rfqs = list_supplier_rfqs(user)

    if not rfqs:
        st.info("No bulk quotation requests have been sent to you yet.")
        return

    rfq_map = {
        f"{r['rfq_number']} — {r['title']} ({r['site_city']} · {r['recipient_status'].title()})": int(r["rfq_id"])
        for r in rfqs
    }
    chosen_lbl = st.selectbox("Select RFQ", list(rfq_map.keys()), key="sq_rfq_sel")
    rfq_id = rfq_map[chosen_lbl]
    comp = get_rfq_comparison(user, rfq_id)
    rfq = comp["rfq"]
    rfq_items = comp["rfq_items"]
    my_quotes = [q for q in comp["quotations"] if int(q["supplier_id"]) == int(user["supplier_id"])]

    with st.container(border=True):
        st.markdown(f"### {rfq['rfq_number']} — {rfq['title']}")
        st.markdown(status_pill(rfq["status"]), unsafe_allow_html=True)
        st.write(f"📍 Delivery Site: {rfq['site_address']}, {rfq['site_area'] or ''}, {rfq['site_city']} - {rfq['site_pincode']}")
        st.caption(f"Required Delivery Date: {rfq['required_delivery_date']} | Customer Notes: {rfq.get('notes') or '-'}")
        if rfq_items:
            st.dataframe(
                pd.DataFrame(rfq_items)[["category_name", "material_name", "preferred_brand", "required_grade", "quantity", "unit", "specifications"]],
                use_container_width=True,
            )
        else:
            st.info("No items attached to this RFQ.")

    if my_quotes:
        q = my_quotes[0]
        st.success(f"You submitted **{q['quote_number']}** (Total: {format_inr(q['total_amount'])}) — Status: **{q['status'].title()}**")
        if q.get("items"):
            st.dataframe(
                pd.DataFrame(q["items"])[["item_name", "brand", "grade", "quantity", "unit", "unit_price", "discount_percent", "gst_percent", "line_total"]],
                use_container_width=True,
            )
        return

    if rfq["status"] in ("accepted", "closed", "cancelled"):
        st.warning("This RFQ is already closed and no longer accepts new quotes.")
        return

    st.markdown("### 📝 Submit Your Custom Quotation")
    sup_products = list_supplier_products(user, include_inactive=False)
    prod_lookup = {"Custom / Non-Catalog Item": None, **{f"{p['name']} ({format_inr(p['unit_price'])})": p for p in sup_products}}

    with st.form(f"submit_quote_form_{rfq_id}"):
        quote_lines = []
        for idx, it in enumerate(rfq_items):
            st.markdown(f"**Line {idx + 1}: {it['material_name']} — {it['quantity']} {it['unit']}** (Pref: {it.get('preferred_brand') or 'Any'} / {it.get('required_grade') or 'Standard'})")
            c1, c2, c3, c4 = st.columns([1.8, 1, 0.9, 0.9])
            with c1:
                matched = st.selectbox("Link Catalog Product (Optional)", list(prod_lookup.keys()), key=f"sq_p_{rfq_id}_{it['rfq_item_id']}")
                mp = prod_lookup[matched]
                brand_in = st.text_input("Offered Brand", value=mp["brand"] if mp else (it.get("preferred_brand") or ""), key=f"sq_b_{rfq_id}_{it['rfq_item_id']}")
                grade_in = st.text_input("Offered Grade", value=mp["grade"] if mp and mp.get("grade") else (it.get("required_grade") or ""), key=f"sq_g_{rfq_id}_{it['rfq_item_id']}")
            with c2:
                price_in = st.number_input("Unit Price (₹) *", min_value=1.0, value=float(mp["unit_price"]) if mp else 400.0, step=10.0, key=f"sq_pr_{rfq_id}_{it['rfq_item_id']}")
            with c3:
                disc_in = st.number_input("Discount %", min_value=0.0, max_value=50.0, value=float(mp["bulk_discount_percent"]) if mp else 5.0, step=0.5, key=f"sq_dc_{rfq_id}_{it['rfq_item_id']}")
            with c4:
                gst_in = st.number_input("GST %", min_value=0.0, max_value=28.0, value=float(mp["gst_percent"]) if mp else 18.0, step=1.0, key=f"sq_gs_{rfq_id}_{it['rfq_item_id']}")

            quote_lines.append(
                {
                    "rfq_item_id": it["rfq_item_id"],
                    "product_id": mp["product_id"] if mp else None,
                    "item_name": mp["name"] if mp else it["material_name"],
                    "brand": brand_in,
                    "grade": grade_in,
                    "unit": it["unit"],
                    "quantity": it["quantity"],
                    "unit_price": price_in,
                    "discount_percent": disc_in,
                    "gst_percent": gst_in,
                }
            )

        st.divider()
        d1, d2, d3 = st.columns(3)
        with d1:
            del_charge = st.number_input("Total Delivery Charge (₹)", min_value=0.0, value=500.0, step=100.0)
        with d2:
            valid_until = st.date_input("Quote Valid Until *", min_value=now_ist().date() + timedelta(days=1), value=now_ist().date() + timedelta(days=7))
        with d3:
            est_del = st.date_input("Estimated Delivery Date *", min_value=now_ist().date() + timedelta(days=1), value=now_ist().date() + timedelta(days=3))
        terms = st.text_area("Terms, Loading & Dispatch Notes", value="Standard unloading at accessible site road.")

        if st.form_submit_button("📤 Submit Quotation to Customer", type="primary", use_container_width=True):
            try:
                qid = submit_supplier_quotation(
                    user=user,
                    rfq_id=rfq_id,
                    quote_items=quote_lines,
                    delivery_charge=del_charge,
                    valid_until=valid_until.strftime("%Y-%m-%d"),
                    estimated_delivery_date=est_del.strftime("%Y-%m-%d"),
                    terms_and_notes=terms,
                )
                st.success(f"Quotation #{qid} submitted successfully!")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

"""Customer Supplier Search, Comparison, and Distance Filter page."""

from __future__ import annotations

import streamlit as st

from backend.customer_service import get_customer_profile
from backend.product_service import list_public_products
from backend.review_service import list_supplier_reviews
from backend.supplier_service import list_public_suppliers
from frontend.components import navigate_to, render_supplier_logo, status_pill
from utils.helpers import format_inr, render_stars


def render_customer_suppliers(user: dict) -> None:
    st.markdown("## 🏢 Search & Compare Local Suppliers")
    prof = get_customer_profile(user)

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            state = st.selectbox("State", ["All", "Telangana", "Andhra Pradesh"], key="cs_state")
        with c2:
            city = st.selectbox("City", ["All", "Hyderabad", "Guntur", "Vijayawada", "Narasaraopet"], key="cs_city")
        with c3:
            area = st.text_input("Area / Locality", placeholder="e.g., Kukatpally, Autonagar", key="cs_area")
        with c4:
            pincode = st.text_input("PIN Code", max_chars=6, key="cs_pin")

        f1, f2, f3, f4 = st.columns(4)
        with f1:
            search = st.text_input("Keyword", placeholder="Business name or material...", key="cs_search")
        with f2:
            min_rating = st.slider("Min Rating", 0.0, 5.0, 0.0, 0.5, key="cs_rating")
        with f3:
            delivery_only = st.checkbox("Delivery Available Only", value=False, key="cs_del")
        with f4:
            verified_only = st.checkbox("Verified Suppliers Only", value=True, key="cs_ver")

        use_dist = st.checkbox(
            "Filter / Sort by Distance from My Coordinates",
            value=bool(prof.get("latitude") and prof.get("longitude")),
            key="cs_use_dist",
        )
        max_km = None
        clat = prof.get("latitude")
        clon = prof.get("longitude")
        if use_dist:
            dc1, dc2, dc3 = st.columns(3)
            with dc1:
                clat = st.number_input("Site Latitude", value=float(clat or 17.4849), format="%.6f", key="cs_lat")
            with dc2:
                clon = st.number_input("Site Longitude", value=float(clon or 78.4138), format="%.6f", key="cs_lon")
            with dc3:
                max_km = st.number_input("Max Distance (km, 0 = no cap)", min_value=0.0, value=0.0, step=10.0, key="cs_maxkm")
        else:
            clat, clon = None, None

    suppliers = list_public_suppliers(
        state=state,
        city=city,
        area=area,
        pincode=pincode,
        search=search,
        min_rating=min_rating,
        delivery_only=delivery_only,
        verified_only=verified_only,
        customer_lat=clat,
        customer_lon=clon,
        max_distance_km=max_km,
    )

    st.caption(f"Showing **{len(suppliers)}** supplier(s)")
    if not suppliers:
        st.info("No suppliers match these filters.")
        return

    for s in suppliers:
        with st.container(border=True):
            c_logo, c_info, c_act = st.columns([1, 3, 1.3])
            with c_logo:
                render_supplier_logo(s, width=100)
            with c_info:
                feat = " · 🌟 Featured" if s["is_featured"] else ""
                st.markdown(f"### {s['business_name']}{feat}")
                st.markdown(status_pill(s["verification_status"]), unsafe_allow_html=True)
                dist_str = f" · 📏 **{s['distance_km']} km away**" if s.get("distance_km") is not None else ""
                st.write(f"📍 {s['address_line']}, {s['area']}, {s['city']}, {s['state']} - {s['pincode']}{dist_str}")
                st.write(f"⭐ {render_stars(s['rating_avg'])} ({s['rating_count']} reviews) · 🕒 {s['working_hours']}")
                st.caption(
                    f"Delivery: {'Yes' if s['delivery_available'] else 'Pickup Only'} | "
                    f"Base Delivery: {format_inr(s['base_delivery_charge'])} | "
                    f"Free Over: {format_inr(s['free_delivery_threshold'])} | "
                    f"Min Order: {format_inr(s['min_order_amount'])}"
                )
                st.caption(f"Service Areas: {s.get('service_locations') or s['city']}")
            with c_act:
                if st.button("📦 View Materials", key=f"cs_prod_{s['supplier_id']}", type="primary", use_container_width=True):
                    st.session_state["filter_supplier_id"] = s["supplier_id"]
                    navigate_to("customer_products")
                if st.button("💬 Message", key=f"cs_msg_{s['supplier_id']}", use_container_width=True):
                    st.session_state["cust_msg_active_partner"] = int(s["user_id"])
                    navigate_to("customer_dashboard")

            if st.checkbox("Preview Catalog & Customer Reviews", key=f"cs_prev_{s['supplier_id']}"):
                prods = list_public_products(supplier_id=s["supplier_id"], verified_only=False)
                if prods:
                    for p in prods[:5]:
                        st.write(f"• **{p['name']}** ({p['brand']}) — {format_inr(p['unit_price'])}/{p['unit']} · Stock: {float(p['available_qty']):.0f}")
                else:
                    st.caption("No active products listed yet.")
                revs = list_supplier_reviews(s["supplier_id"])
                if revs:
                    st.markdown("**Verified Customer Reviews:**")
                    for rv in revs[:3]:
                        st.caption(f"⭐ {rv['overall_rating']}/5 by {rv['customer_name']}: {rv.get('comment') or ''}")

"""Customer Material Catalog, Filtering, and Add-to-Cart page."""

from __future__ import annotations

import html

import streamlit as st

from backend.customer_service import add_to_cart
from backend.product_service import list_categories, list_public_products
from backend.supplier_service import list_public_suppliers
from frontend.components import navigate_to, render_product_image
from utils.helpers import format_inr, render_stars


@st.cache_data(ttl=60, show_spinner=False)
def _cached_cp_categories() -> list[dict]:
    return list_categories(active_only=True)


@st.cache_data(ttl=30, show_spinner=False)
def _cached_cp_suppliers() -> list[dict]:
    return list_public_suppliers(verified_only=True)


@st.cache_data(ttl=30, show_spinner=False)
def _cached_cp_products(category_id, supplier_id, search, state, city, pincode, min_price, max_price, in_stock_only, delivery_only) -> list[dict]:
    return list_public_products(
        category_id=category_id,
        supplier_id=supplier_id,
        search=search,
        state=state,
        city=city,
        pincode=pincode,
        min_price=min_price,
        max_price=max_price,
        in_stock_only=in_stock_only,
        delivery_only=delivery_only,
        verified_only=True,
    )


def render_customer_products(user: dict) -> None:
    st.markdown(
        """
        <div class="onx-section-head">CONSTRUCTION MATERIALS CATALOG</div>
        <div class="onx-section-sub">Filter by category, brand, supplier, city, or PIN code and order in bulk.</div>
        """,
        unsafe_allow_html=True,
    )

    categories = _cached_cp_categories()
    suppliers = _cached_cp_suppliers()

    cat_map = {"All Categories": None, **{c["name"]: c["category_id"] for c in categories}}
    sup_map = {"All Verified Suppliers": None, **{f"{s['business_name']} ({s['city']})": s["supplier_id"] for s in suppliers}}

    preset_sup = st.session_state.pop("filter_supplier_id", None)
    default_sup_label = "All Verified Suppliers"
    if preset_sup:
        for lbl, sid in sup_map.items():
            if sid == preset_sup:
                default_sup_label = lbl
                break

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            search = st.text_input("Search Material / Brand / Grade", key="cp_search")
        with c2:
            cat_lbl = st.selectbox("Category", list(cat_map.keys()), key="cp_cat")
        with c3:
            sup_lbl = st.selectbox("Supplier", list(sup_map.keys()), index=list(sup_map.keys()).index(default_sup_label), key="cp_sup")
        with c4:
            city = st.selectbox("City", ["All", "Hyderabad", "Guntur", "Vijayawada", "Narasaraopet"], key="cp_city")

        f1, f2, f3, f4, f5 = st.columns(5)
        with f1:
            state = st.selectbox("State", ["All", "Telangana", "Andhra Pradesh"], key="cp_state")
        with f2:
            pincode = st.text_input("PIN Code", max_chars=6, key="cp_pin")
        with f3:
            min_p = st.number_input("Min Price (₹)", min_value=0.0, value=0.0, step=100.0, key="cp_minp")
        with f4:
            max_p = st.number_input("Max Price (₹, 0=any)", min_value=0.0, value=0.0, step=500.0, key="cp_maxp")
        with f5:
            in_stock = st.checkbox("In Stock Only", value=True, key="cp_stock")
            del_only = st.checkbox("Delivery Only", value=False, key="cp_del")

    products = _cached_cp_products(
        category_id=cat_map[cat_lbl],
        supplier_id=sup_map[sup_lbl],
        search=search,
        state=state,
        city=city,
        pincode=pincode,
        min_price=min_p if min_p > 0 else None,
        max_price=max_p if max_p > 0 else None,
        in_stock_only=in_stock,
        delivery_only=del_only,
    )

    top_l, top_r = st.columns([3, 1])
    with top_l:
        st.caption(f"Found **{len(products)}** material listing(s)")
    with top_r:
        if st.button("🛒 View Cart & Checkout", type="primary", use_container_width=True, key="cp_go_cart"):
            navigate_to("customer_cart")

    if not products:
        st.warning("No products matched your filters.")
        return

    show_all = st.session_state.get("cp_show_all", False)
    visible = products if (show_all or len(products) <= 12) else products[:12]

    cols = st.columns(3)
    for idx, p in enumerate(visible):
        with cols[idx % 3]:
            with st.container(border=True):
                disc_pct = float(p.get("bulk_discount_percent") or 0)
                if disc_pct > 0:
                    st.markdown(
                        f"<span class='onx-off-badge'>{disc_pct:.0f}% BULK OFF ({float(p['bulk_min_qty']):.0f}+)</span>",
                        unsafe_allow_html=True,
                    )
                render_product_image(p)
                st.markdown(
                    f"<div class='onx-brand-mono'>{html.escape(p['brand'])} · {html.escape(p['category_name'])}</div>"
                    f"<div class='onx-prod-title'>{html.escape(p['name'])}</div>",
                    unsafe_allow_html=True,
                )
                st.caption(f"Grade: {p.get('grade') or 'Standard'} · 🏢 {p['supplier_name']} ({p['supplier_city']} - {p['supplier_pincode']})")
                unit_p = float(p["unit_price"])
                bulk_price = unit_p * (1.0 - disc_pct / 100.0)
                save_str = f"<div class='onx-save-text'>Bulk Rate: {format_inr(bulk_price)} / {html.escape(p['unit'])}</div>" if disc_pct > 0 else ""
                st.markdown(
                    f"<div class='onx-price-mono'>{format_inr(unit_p)} "
                    f"<span style='font-size:0.78rem;color:#667085;font-weight:500;'>/ {html.escape(p['unit'])}</span></div>"
                    f"{save_str}",
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"⭐ {render_stars(p['rating_avg'])} · Stock: {float(p['available_qty']):.0f} {p['unit']} · MOQ: {float(p['min_order_qty']):.0f} · GST: {p['gst_percent']}%"
                )
                with st.expander("Description & Specifications"):
                    st.write(p.get("description") or "")
                    st.caption(p.get("specifications") or "")

                avail = float(p["available_qty"] or 0)
                moq = float(p["min_order_qty"] or 1)
                if avail >= moq:
                    qty = st.number_input(
                        f"Order Qty ({p['unit']})",
                        min_value=moq,
                        max_value=avail,
                        value=moq,
                        step=1.0,
                        key=f"cp_qty_{p['product_id']}",
                    )
                    if st.button("➕ Add to Cart", key=f"cp_add_{p['product_id']}", type="primary", use_container_width=True):
                        try:
                            add_to_cart(user, p["product_id"], qty)
                            st.success(f"Added {qty:.0f} {p['unit']} of {p['name']} to cart!")
                        except Exception as exc:
                            st.error(str(exc))
                else:
                    st.error("Out of Stock / Below MOQ")

    if len(products) > 12:
        tog_lbl = "Show Fewer Materials" if show_all else f"Show All {len(products)} Materials"
        if st.button(tog_lbl, key="cp_tog_all", use_container_width=True):
            st.session_state["cp_show_all"] = not show_all
            st.rerun()

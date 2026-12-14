"""Supplier Product Management (CRUD + persistent image uploads)."""

from __future__ import annotations

import streamlit as st

from backend.product_service import (
    create_product,
    list_categories,
    list_supplier_products,
    toggle_product_active,
    update_product,
)
from frontend.components import render_product_image, status_pill
from utils.helpers import format_inr
from utils.validators import validate_image_upload


def render_supplier_products(user: dict) -> None:
    st.markdown("## 📦 Manage Products & Bulk Pricing")

    categories = list_categories(active_only=True)
    cat_by_name = {c["name"]: c for c in categories}
    cat_by_id = {c["category_id"]: c for c in categories}

    tab_list, tab_add = st.tabs(["My Catalog", "➕ Add New Material"])

    with tab_add:
        with st.form("sup_add_prod_form", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            with c1:
                cat_name = st.selectbox("Category *", list(cat_by_name.keys()))
                name = st.text_input("Material Name *")
                brand = st.text_input("Brand *")
                grade = st.text_input("Grade / Variant", placeholder="e.g., OPC 53, Fe 550D")
            with c2:
                sku = st.text_input("SKU (Optional)")
                unit = st.text_input("Unit *", value=cat_by_name[cat_name]["default_unit"])
                unit_price = st.number_input("Unit Price (₹) *", min_value=1.0, value=400.0, step=10.0)
                gst_pct = st.number_input("GST % *", min_value=0.0, max_value=28.0, value=float(cat_by_name[cat_name]["default_gst_percent"]), step=1.0)
            with c3:
                moq = st.number_input("Min Order Qty *", min_value=1.0, value=10.0, step=1.0)
                bulk_qty = st.number_input("Bulk Discount Min Qty", min_value=0.0, value=50.0, step=5.0)
                bulk_disc = st.number_input("Bulk Discount %", min_value=0.0, max_value=50.0, value=5.0, step=0.5)
                init_stock = st.number_input("Opening Stock Qty *", min_value=0.0, value=200.0, step=10.0)

            r1, r2 = st.columns(2)
            with r1:
                reorder_lvl = st.number_input("Low-Stock Alert Threshold", min_value=0.0, value=25.0, step=5.0)
            with r2:
                wh_loc = st.text_input("Warehouse / Yard Location", placeholder="e.g., Jeedimetla Yard A")

            specs = st.text_input("Technical Specifications", placeholder="IS code, dimensions, packaging...")
            desc = st.text_area("Product Description")
            img_file = st.file_uploader("Upload Product Image (PNG/JPG/WEBP)", type=["png", "jpg", "jpeg", "webp"], key="sup_add_img")

            if st.form_submit_button("Create Product", type="primary", use_container_width=True):
                try:
                    img_bytes, img_mime = (None, None)
                    if img_file is not None:
                        img_bytes, img_mime = validate_image_upload(img_file)
                    create_product(
                        user=user,
                        category_id=cat_by_name[cat_name]["category_id"],
                        name=name,
                        brand=brand,
                        grade=grade,
                        specifications=specs,
                        description=desc,
                        unit=unit,
                        unit_price=unit_price,
                        gst_percent=gst_pct,
                        min_order_qty=moq,
                        bulk_min_qty=bulk_qty,
                        bulk_discount_percent=bulk_disc,
                        initial_stock=init_stock,
                        reorder_level=reorder_lvl,
                        warehouse_location=wh_loc,
                        sku=sku,
                        image_data=img_bytes,
                        image_mime=img_mime,
                    )
                    st.success(f"Product '{name}' added to catalog!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    with tab_list:
        prods = list_supplier_products(user, include_inactive=True)
        if not prods:
            st.info("No products added yet. Use 'Add New Material' to list your inventory.")
            return

        for p in prods:
            with st.container(border=True):
                col_i, col_m, col_b = st.columns([1, 2.5, 1])
                with col_i:
                    render_product_image(p, width=130)
                with col_m:
                    st.markdown(f"#### {p['name']} ({p['brand']})")
                    st.markdown(status_pill("Active" if p["is_active"] else "Inactive"), unsafe_allow_html=True)
                    st.write(f"Category: **{p['category_name']}** · Grade: {p.get('grade') or '-'}")
                    st.write(
                        f"Price: **{format_inr(p['unit_price'])}/{p['unit']}** · GST: {p['gst_percent']}% · "
                        f"Bulk: {p['bulk_discount_percent']}% off on {float(p['bulk_min_qty']):.0f}+"
                    )
                    st.caption(f"Available: {float(p['available_qty']):.1f} | Reserved: {float(p['reserved_qty']):.1f} | MOQ: {float(p['min_order_qty']):.1f}")
                with col_b:
                    new_state = not bool(p["is_active"])
                    btn_txt = "Deactivate" if p["is_active"] else "Reactivate"
                    if st.button(btn_txt, key=f"tog_p_{p['product_id']}", use_container_width=True):
                        toggle_product_active(user, p["product_id"], new_state)
                        st.rerun()

                with st.expander("✏️ Edit Product Details & Image"):
                    with st.form(f"edit_p_{p['product_id']}"):
                        e1, e2, e3 = st.columns(3)
                        curr_cat_name = cat_by_id.get(p["category_id"], categories[0])["name"]
                        with e1:
                            ecat = st.selectbox("Category", list(cat_by_name.keys()), index=list(cat_by_name.keys()).index(curr_cat_name))
                            ename = st.text_input("Name", value=p["name"])
                            ebrand = st.text_input("Brand", value=p["brand"])
                        with e2:
                            egrade = st.text_input("Grade", value=p.get("grade") or "")
                            eunit = st.text_input("Unit", value=p["unit"])
                            eprice = st.number_input("Unit Price (₹)", min_value=1.0, value=float(p["unit_price"]), step=5.0)
                        with e3:
                            egst = st.number_input("GST %", min_value=0.0, max_value=28.0, value=float(p["gst_percent"]), step=1.0)
                            emoq = st.number_input("MOQ", min_value=1.0, value=float(p["min_order_qty"]), step=1.0)
                            ebulk_q = st.number_input("Bulk Min Qty", min_value=0.0, value=float(p["bulk_min_qty"]), step=5.0)
                            ebulk_d = st.number_input("Bulk Disc %", min_value=0.0, max_value=50.0, value=float(p["bulk_discount_percent"]), step=0.5)
                        especs = st.text_input("Specifications", value=p.get("specifications") or "")
                        edesc = st.text_area("Description", value=p.get("description") or "")
                        eimg = st.file_uploader("Replace Image (Optional)", type=["png", "jpg", "jpeg", "webp"], key=f"eimg_{p['product_id']}")
                        if st.form_submit_button("Save Changes", type="primary"):
                            try:
                                ib, im = (None, None)
                                if eimg is not None:
                                    ib, im = validate_image_upload(eimg)
                                update_product(
                                    user=user,
                                    product_id=p["product_id"],
                                    category_id=cat_by_name[ecat]["category_id"],
                                    name=ename,
                                    brand=ebrand,
                                    grade=egrade,
                                    specifications=especs,
                                    description=edesc,
                                    unit=eunit,
                                    unit_price=eprice,
                                    gst_percent=egst,
                                    min_order_qty=emoq,
                                    bulk_min_qty=ebulk_q,
                                    bulk_discount_percent=ebulk_d,
                                    image_data=ib,
                                    image_mime=im,
                                )
                                st.success("Product updated!")
                                st.rerun()
                            except Exception as exc:
                                st.error(str(exc))

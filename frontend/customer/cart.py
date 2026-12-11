"""Customer Bulk Cart & Checkout (ONEXPO /cart-inspired header, 4-step stepper & 2-column checkout)."""

from __future__ import annotations

from datetime import timedelta
import html

import streamlit as st

from backend.customer_service import (
    add_address,
    clear_cart,
    get_cart,
    list_addresses,
    remove_cart_item,
    save_cart_metadata,
    update_cart_item,
)
from backend.order_service import VALID_TIME_SLOTS, place_orders_from_cart
from frontend.components import navigate_to, render_product_image
from utils.helpers import format_inr, now_ist
from utils.security import generate_idempotency_key


def _render_cart_header(item_count: int) -> None:
    st.markdown("<div class='onx-breadcrumb'>Home &gt; Shopping Cart</div>", unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="onx-cart-header">
          <div>
            <div class="onx-cart-h1">
              <span>Shopping Cart</span>
              <span class="onx-count-pill">{item_count} {'Item' if item_count == 1 else 'Items'}</span>
            </div>
            <div style="font-size:0.86rem;color:#667085;margin-top:0.2rem;">
              Transparent INR (₹) pricing with automatic bulk slab discounts &amp; GST breakdown
            </div>
          </div>
          <div class="onx-stepper">
            <div class="onx-step onx-step-active"><span class="onx-step-num">1</span> CART</div>
            <span class="onx-step-sep" style="color:#CBD5E1;">—</span>
            <div class="onx-step"><span class="onx-step-num">2</span> DELIVERY</div>
            <span class="onx-step-sep" style="color:#CBD5E1;">—</span>
            <div class="onx-step"><span class="onx-step-num">3</span> PAYMENT</div>
            <span class="onx-step-sep" style="color:#CBD5E1;">—</span>
            <div class="onx-step"><span class="onx-step-num">4</span> CONFIRMATION</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_customer_cart(user: dict) -> None:
    cart_data = get_cart(user)
    items = cart_data["items"]
    summary = cart_data["summary"]

    _render_cart_header(summary["item_count"])

    if not items:
        st.markdown(
            """
            <div class="onx-empty-cart">
              <div class="onx-empty-icon">🛍️</div>
              <h3 style="color:#0A2E63;margin:0 0 0.45rem 0;font-weight:800;">Your BuildConnect Cart is Empty</h3>
              <p style="color:#667085;font-size:0.94rem;margin:0;">
                Looks like you haven't added any construction materials yet. Explore our 20+ verified categories or request a multi-supplier quotation.
              </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        _, c_mid, _ = st.columns([1.2, 2, 1.2])
        with c_mid:
            b1, b2 = st.columns(2)
            with b1:
                if st.button("Continue Shopping →", type="primary", use_container_width=True, key="empty_shop"):
                    navigate_to("customer_products")
            with b2:
                if st.button("Browse Categories", use_container_width=True, key="empty_cats"):
                    navigate_to("home")
        return

    col_items, col_summary = st.columns([1.85, 1.15])

    with col_items:
        h_left, h_right = st.columns([3, 1])
        with h_left:
            st.markdown(f"### 📦 Cart Line Items ({summary['item_count']})")
        with h_right:
            if st.button("🧹 Clear Cart", key="cart_clear_all", use_container_width=True):
                clear_cart(user)
                st.rerun()

        for grp in cart_data["supplier_groups"]:
            with st.container(border=True):
                st.markdown(
                    f"#### 🏢 {grp['supplier_name']} · Delivery: **{format_inr(grp['delivery_charge'])}** "
                    f"<span style='font-size:0.82rem;color:#667085;'>(Free above {format_inr(grp['free_delivery_threshold'])})</span>",
                    unsafe_allow_html=True,
                )
                if grp["taxable_sum"] < grp["min_order_amount"]:
                    st.warning(f"Supplier minimum order value is {format_inr(grp['min_order_amount'])}.")

                for it in grp["items"]:
                    c_img, c_det, c_qty, c_tot = st.columns([0.9, 2.2, 1.2, 1.2])
                    with c_img:
                        render_product_image(it, width=82)
                    with c_det:
                        st.markdown(f"**{it['name']}**")
                        st.caption(
                            f"Brand: {it['brand']} | {format_inr(it['unit_price'])}/{it['unit']} | GST {it['gst_percent']}%"
                        )
                        if float(it["bulk_discount_percent"] or 0) > 0:
                            st.caption(
                                f"🏷️ Bulk {float(it['bulk_discount_percent']):.1f}% off at {float(it['bulk_min_qty']):.0f}+ {it['unit']}"
                            )
                    with c_qty:
                        new_q = st.number_input(
                            f"Qty ({it['unit']})",
                            min_value=float(it["min_order_qty"]),
                            max_value=max(float(it["min_order_qty"]), float(it["available_qty"])),
                            value=float(it["quantity"]),
                            step=1.0,
                            key=f"cart_q_{it['cart_item_id']}",
                        )
                        b_u, b_d = st.columns(2)
                        with b_u:
                            if st.button("✔", key=f"cart_upd_{it['cart_item_id']}", help="Update Qty", use_container_width=True):
                                try:
                                    update_cart_item(user, it["cart_item_id"], new_q)
                                    st.rerun()
                                except Exception as exc:
                                    st.error(str(exc))
                        with b_d:
                            if st.button("🗑️", key=f"cart_del_{it['cart_item_id']}", help="Remove Item", use_container_width=True):
                                remove_cart_item(user, it["cart_item_id"])
                                st.rerun()
                    with c_tot:
                        st.markdown(f"<div class='onx-price-mono'>{format_inr(it['line_total'])}</div>", unsafe_allow_html=True)
                        st.caption(f"Disc: -{format_inr(it['line_discount'])}")
                        st.caption(f"GST: +{format_inr(it['line_gst'])}")

    with col_summary:
        st.markdown(
            f"""
            <div class="bc-summary-card">
              <h4 style="margin-top:0;color:#0A2E63;">🧾 Order &amp; GST Summary</h4>
              <div class="bc-summary-row"><span>Items Subtotal</span><b>{html.escape(format_inr(summary['subtotal']))}</b></div>
              <div class="bc-summary-row"><span>Bulk Tier Discount</span><b style="color:#047857;">- {html.escape(format_inr(summary['discount']))}</b></div>
              <div class="bc-summary-row"><span>Applicable GST</span><b>+ {html.escape(format_inr(summary['gst']))}</b></div>
              <div class="bc-summary-row"><span>Estimated Delivery</span><b>{html.escape(format_inr(summary['delivery_charge']))}</b></div>
              <div class="bc-summary-total"><span>Total Payable</span><span style="color:#D96F08;">{html.escape(format_inr(summary['grand_total']))}</span></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        addresses = list_addresses(user)
        with st.expander("➕ Add Construction Site Address", expanded=len(addresses) == 0):
            with st.form("cart_add_addr"):
                lbl = st.text_input("Site Label *", value="Main Construction Site")
                recip = st.text_input("Site Engineer / Recipient *", value=user["full_name"])
                phone = st.text_input("Site Phone *", value=user["mobile"])
                line1 = st.text_input("Plot / Street Address *")
                line2 = st.text_input("Phase / Colony (Optional)")
                a_c1, a_c2 = st.columns(2)
                with a_c1:
                    area = st.text_input("Area / Locality *")
                    city = st.text_input("City *", value="Hyderabad")
                with a_c2:
                    state = st.selectbox("State *", ["Telangana", "Andhra Pradesh", "Karnataka", "Maharashtra", "Other"])
                    pin = st.text_input("PIN Code *", max_chars=6)
                landmark = st.text_input("Landmark (Optional)")
                is_def = st.checkbox("Default Site Address", value=True)
                if st.form_submit_button("Save Site Address", use_container_width=True):
                    try:
                        add_address(user, lbl, recip, phone, line1, line2, area, city, state, pin, landmark, is_def)
                        st.success("Site address saved!")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

        addresses = list_addresses(user)
        if not addresses:
            st.warning("Add a construction site address above to proceed to checkout.")
            return

        addr_options = {
            f"{a['label']} — {a['address_line1']}, {a['area']}, {a['city']} - {a['pincode']}": int(a["address_id"])
            for a in addresses
        }

        if "checkout_idempotency_key" not in st.session_state:
            st.session_state["checkout_idempotency_key"] = generate_idempotency_key()

        with st.container(border=True):
            st.markdown("#### 🚚 Site Delivery & Checkout")
            with st.form("checkout_form"):
                sel_addr_lbl = st.selectbox("Delivery Site *", list(addr_options.keys()))
                min_date = now_ist().date() + timedelta(days=1)
                del_date = st.date_input("Delivery Date *", min_value=min_date, value=min_date)
                del_slot = st.selectbox("Time Slot *", sorted(VALID_TIME_SLOTS))
                instructions = st.text_area(
                    "Unloading / Site Instructions",
                    value=cart_data["cart"].get("special_instructions") or "",
                    placeholder="e.g., 10-ton tipper access via east gate; call supervisor 30 mins prior.",
                )
                pay_method = st.selectbox(
                    "Payment Mode (Demonstration) *",
                    ["Cash on Delivery", "Simulated UPI", "Bank Transfer Reference"],
                )
                pay_ref = st.text_input(
                    "UPI / UTR Reference (Optional)",
                    placeholder="e.g., UPI-2026-DEMO123",
                )
                st.caption("ℹ️ Demonstration checkout only; live gateway billing is disabled.")

                c_save, c_place = st.columns(2)
                with c_save:
                    save_btn = st.form_submit_button("💾 Save Cart", use_container_width=True)
                with c_place:
                    place_btn = st.form_submit_button("✅ Place Order", type="primary", use_container_width=True)

                if save_btn:
                    save_cart_metadata(user, addr_options[sel_addr_lbl], instructions)
                    st.success("Cart metadata saved.")

                if place_btn:
                    try:
                        order_ids = place_orders_from_cart(
                            user=user,
                            site_address_id=addr_options[sel_addr_lbl],
                            scheduled_delivery_date=del_date.strftime("%Y-%m-%d"),
                            scheduled_time_slot=del_slot,
                            payment_method=pay_method,
                            payment_reference=pay_ref,
                            special_instructions=instructions,
                            idempotency_key=st.session_state["checkout_idempotency_key"],
                        )
                        st.session_state["checkout_idempotency_key"] = generate_idempotency_key()
                        st.success(f"Placed {len(order_ids)} order(s)! Stock reserved & GST invoice generated.")
                        navigate_to("customer_orders")
                    except Exception as exc:
                        st.error(str(exc))

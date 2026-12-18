"""Public e-commerce home page for BuildConnect (ONEXPO-inspired marketplace layout)."""

from __future__ import annotations

import html

import streamlit as st

from backend.customer_service import add_to_cart
from backend.product_service import list_categories, list_public_products
from backend.review_service import list_supplier_reviews
from backend.supplier_service import list_public_suppliers
from frontend.components import (
    local_image_data_uri,
    navigate_to,
    render_footer,
    render_product_image,
    render_supplier_logo,
    section_selector,
    status_pill,
)
from utils.helpers import format_inr, render_stars


@st.cache_data(ttl=60, show_spinner=False)
def _cached_categories() -> list[dict]:
    return list_categories(active_only=True)


@st.cache_data(ttl=30, show_spinner=False)
def _cached_public_products(category_id, search: str, state: str, city: str, pincode: str) -> list[dict]:
    return list_public_products(
        category_id=category_id,
        search=search,
        state=state,
        city=city,
        pincode=pincode,
        verified_only=True,
    )


@st.cache_data(ttl=30, show_spinner=False)
def _cached_public_suppliers(state: str, city: str, pincode: str, search: str) -> list[dict]:
    return list_public_suppliers(
        state=state,
        city=city,
        pincode=pincode,
        search=search,
        verified_only=True,
    )


@st.cache_data(ttl=60, show_spinner=False)
def _cached_supplier_reviews(supplier_id: int) -> list[dict]:
    return list_supplier_reviews(supplier_id)


def _select_home_category(cat_id: int | None, cat_name: str = "All Materials") -> None:
    st.session_state["home_selected_cat_id"] = cat_id
    st.session_state["_pending_home_pill"] = cat_name


def _on_pill_change(cat_by_name: dict[str, int]) -> None:
    chosen = st.session_state.get("home_quick_pills")
    if not chosen or chosen == "All Materials":
        st.session_state["home_selected_cat_id"] = None
    else:
        st.session_state["home_selected_cat_id"] = cat_by_name.get(chosen)


def _render_products_grid(products: list[dict], user: dict | None, key_prefix: str = "home", max_initial: int = 9) -> None:
    if not products:
        st.warning("No matching materials found for your current filters. Try clearing PIN code, city, or category filters.")
        return

    show_all_key = f"{key_prefix}_show_all_prods"
    show_all = st.session_state.get(show_all_key, False)
    visible = products if (show_all or len(products) <= max_initial) else products[:max_initial]

    p_cols = st.columns(3)
    for idx, p in enumerate(visible):
        with p_cols[idx % 3]:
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
                st.caption(f"Grade: {p.get('grade') or 'Standard'} · {p['supplier_name']} ({p['supplier_city']})")
                unit_p = float(p["unit_price"])
                bulk_price = unit_p * (1.0 - disc_pct / 100.0)
                save_str = (
                    f"<div class='onx-save-text'>Bulk Rate: {format_inr(bulk_price)} / {html.escape(p['unit'])}</div>"
                    if disc_pct > 0
                    else ""
                )
                st.markdown(
                    f"<div class='onx-price-mono'>{format_inr(unit_p)} "
                    f"<span style='font-size:0.78rem;color:#667085;font-weight:500;'>/ {html.escape(p['unit'])}</span></div>"
                    f"{save_str}",
                    unsafe_allow_html=True,
                )
                st.caption(
                    f"⭐ {render_stars(p.get('rating_avg', 0))} · Stock: {float(p['available_qty']):.0f} · MOQ: {float(p['min_order_qty']):.0f}"
                )
                with st.expander("Specifications & GST"):
                    st.write(p.get("description") or "")
                    st.caption(f"Specs: {p.get('specifications') or 'Standard IS specification'}")
                    st.caption(f"GST: {p['gst_percent']}% | Supplier PIN: {p['supplier_pincode']}")

                if user and user["role"] == "customer":
                    qty_in = st.number_input(
                        f"Qty ({p['unit']})",
                        min_value=float(p["min_order_qty"]),
                        max_value=max(float(p["min_order_qty"]), float(p["available_qty"])),
                        value=float(p["min_order_qty"]),
                        step=1.0,
                        key=f"{key_prefix}_qty_{p['product_id']}",
                    )
                    if st.button("🛒 Add to Basket", key=f"{key_prefix}_add_{p['product_id']}", type="primary", use_container_width=True):
                        try:
                            add_to_cart(user, p["product_id"], qty_in)
                            st.success("Added to basket!")
                        except Exception as exc:
                            st.error(str(exc))
                elif not user:
                    if st.button("🔐 Login to Order / Quote", key=f"{key_prefix}_login_btn_{p['product_id']}", use_container_width=True):
                        navigate_to("login")

    if len(products) > max_initial:
        tog_lbl = "Show Fewer Materials" if show_all else f"Show All {len(products)} Materials"
        if st.button(tog_lbl, key=f"{key_prefix}_tog_all_btn", use_container_width=True):
            st.session_state[show_all_key] = not show_all
            st.rerun()


def render_home_page() -> None:
    user = st.session_state.get("user")
    categories = _cached_categories()
    selected_cat_id = st.session_state.get("home_selected_cat_id")
    cat_by_name = {c["name"]: c["category_id"] for c in categories}
    cat_by_id = {c["category_id"]: c for c in categories}

    # Search Bar Row (Mobile-friendly Search + Location Filter)
    with st.container(border=True):
        c1, c2 = st.columns([2.2, 1.2])
        with c1:
            search_q = st.text_input(
                "Search materials, brands & suppliers",
                placeholder="Search cement, TMT steel, sand, plywood, windows, quartz...",
                key="home_search_q",
            )
        with c2:
            city_sel = st.selectbox(
                "City / Hub",
                ["All", "Hyderabad", "Guntur", "Vijayawada", "Narasaraopet"],
                key="home_city_sel",
            )
        with st.expander("📍 More Location Filters (State & PIN Code)", expanded=False):
            st.markdown('<span class="onx-mob-2col"></span>', unsafe_allow_html=True)
            f1, f2 = st.columns(2)
            with f1:
                state_sel = st.selectbox("State", ["All", "Telangana", "Andhra Pradesh"], key="home_state_sel")
            with f2:
                pin_sel = st.text_input("PIN Code", placeholder="500072", max_chars=6, key="home_pin_sel")

    # Sync pending pill update BEFORE instantiating st.pills to avoid StreamlitWidgetAlreadyInstantiatedError
    if "_pending_home_pill" in st.session_state:
        st.session_state["home_quick_pills"] = st.session_state.pop("_pending_home_pill")
    pill_options = ["All Materials"] + [c["name"] for c in categories]
    if "home_quick_pills" not in st.session_state:
        st.session_state["home_quick_pills"] = cat_by_id[selected_cat_id]["name"] if selected_cat_id in cat_by_id else "All Materials"

    if hasattr(st, "pills"):
        st.pills(
            "Quick Category Filter",
            pill_options,
            label_visibility="collapsed",
            key="home_quick_pills",
            on_change=_on_pill_change,
            args=(cat_by_name,),
        )

    selected_cat_id = st.session_state.get("home_selected_cat_id")
    products = _cached_public_products(
        category_id=selected_cat_id,
        search=search_q,
        state=state_sel,
        city=city_sel,
        pincode=pin_sel,
    )

    is_filtered = bool(
        selected_cat_id
        or (search_q and search_q.strip())
        or state_sel != "All"
        or city_sel != "All"
        or (pin_sel and pin_sel.strip())
    )

    # When a category View button, pill, or search filter is active, show matching products immediately at top!
    if is_filtered:
        active_cat_name = cat_by_id[selected_cat_id]["name"] if selected_cat_id in cat_by_id else "Filtered Materials"
        res_l, res_r = st.columns([3.5, 1.5])
        with res_l:
            st.markdown(
                f"""
                <div class="onx-section-head">{html.escape(active_cat_name.upper())} ({len(products)})</div>
                <div class="onx-section-sub">Showing verified suppliers &amp; live stock matching your selection.</div>
                """,
                unsafe_allow_html=True,
            )
        with res_r:
            if st.button("← Back to All Categories", key="home_back_all_top", type="primary", use_container_width=True):
                _select_home_category(None, "All Materials")
                st.rerun()
        _render_products_grid(products, user, key_prefix="filtered")
        st.divider()

    if not is_filtered:
        # Hero Section (ONEXPO Cinematic Navy Banner with Barlow Condensed + IBM Plex Mono)
        st.markdown(
            f"""
            <div class="onx-hero">
              <div class="onx-hero-eyebrow">
                <span class="onx-hero-rule"></span>
                <span>STRUCTURAL STRENGTH &amp; ARCHITECTURAL FINISHES</span>
                <span class="onx-hero-counter">{len(categories)} CATEGORIES LIVE</span>
              </div>
              <h1>BUILT FOR EVERY CONSTRUCTION SITE</h1>
              <p>
                Source Ready-Mix Concrete, OPC/PPC Cement, Fe-550D TMT Steel, Aggregates, Bricks, BWP Plywood,
                Laminates, Toughened Glass, UPVC Windows, Kitchen Quartz, Paints, Electrical &amp; Machinery —
                compare supplier quotes side-by-side and track direct site delivery.
              </p>
              <div class="onx-hero-stats">
                <span class="onx-stat-glass">✓ VERIFIED SUPPLIERS</span>
                <span class="onx-stat-glass">✓ BULK BOQ &amp; RFQ QUOTES</span>
                <span class="onx-stat-glass">✓ GST PDF TAX INVOICES</span>
                <span class="onx-stat-glass">✓ INR (₹) · ASIA/KOLKATA</span>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # TOP CATEGORY Section Container (ONEXPO Rounded White Showcase + 2-Col Mobile / 5-Col Desktop)
    with st.container(border=True):
        h_left, h_right = st.columns([3.5, 1.5])
        with h_left:
            st.markdown(
                """
                <div class="onx-section-head">TOP CATEGORY</div>
                <div class="onx-section-sub">Explore essential construction materials from trusted categories, selected for smarter sourcing.</div>
                """,
                unsafe_allow_html=True,
            )
        with h_right:
            show_all = st.session_state.get("home_show_all_cats", False)
            if len(categories) > 8:
                tog_lbl = "Show Less" if show_all else f"View All {len(categories)}"
                if st.button(tog_lbl, key="home_tog_cats", use_container_width=True):
                    st.session_state["home_show_all_cats"] = not show_all
                    st.rerun()
            if selected_cat_id and st.button("✖ Reset Filter", key="home_clear_cat", use_container_width=True):
                _select_home_category(None, "All Materials")
                st.rerun()

        visible_cats = categories if st.session_state.get("home_show_all_cats", False) else categories[:10]
        # Render in rows of 5 on desktop, automatically wrapping to 2-per-row on mobile via .onx-mob-2col
        for row_start in range(0, len(visible_cats), 5):
            row_cats = visible_cats[row_start : row_start + 5]
            with st.container():
                st.markdown('<span class="onx-mob-2col"></span>', unsafe_allow_html=True)
                cat_cols = st.columns(len(row_cats))
                for col_idx, cat in enumerate(row_cats):
                    with cat_cols[col_idx]:
                        is_sel = selected_cat_id == cat["category_id"]
                        card_cls = "onx-cat-card onx-cat-card-active" if is_sel else "onx-cat-card"
                        img_uri = local_image_data_uri(cat.get("image_path"))
                        img_tag = f"<img src='{img_uri}' alt='{html.escape(cat['name'])}' />" if img_uri else "🧱"
                        st.markdown(
                            f"""
                            <div class="{card_cls}">
                              <div class="onx-cat-ring">{img_tag}</div>
                              <div class="onx-cat-title">{html.escape(cat['name'])}</div>
                              <div class="onx-cat-arrow">→</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        btn_lbl = "✓ Active" if is_sel else "View"
                        if st.button(
                            btn_lbl,
                            key=f"home_cat_{cat['category_id']}",
                            type="primary" if is_sel else "secondary",
                            use_container_width=True,
                        ):
                            if is_sel:
                                _select_home_category(None, "All Materials")
                            else:
                                _select_home_category(cat["category_id"], cat["name"])
                            st.rerun()

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)

    sec_mat = f"📦 Popular Materials ({len(products)})"
    sec_feat = "⭐ Verified Suppliers"
    sec_bulk = "🏷️ Bulk Discounts"
    sec_how = "🛠️ How It Works"
    sec_info = "ℹ️ About & Policies"
    home_section = section_selector([sec_mat, sec_feat, sec_bulk, sec_how, sec_info], key="home_sec", default=sec_mat)

    if home_section == sec_mat:
        st.markdown(
            """
            <div class="onx-section-head">POPULAR IN CONSTRUCTION MATERIALS</div>
            <div class="onx-section-sub">Transparent unit rates, bulk slab savings, live stock &amp; direct supplier dispatch.</div>
            """,
            unsafe_allow_html=True,
        )
        _render_products_grid(products, user, key_prefix="home")

    elif home_section == sec_feat:
        st.markdown(
            """
            <div class="onx-section-head">VERIFIED REGIONAL SUPPLIERS</div>
            <div class="onx-section-sub">Approved stockists across Hyderabad, Guntur, Vijayawada &amp; Narasaraopet.</div>
            """,
            unsafe_allow_html=True,
        )
        suppliers = _cached_public_suppliers(
            state=state_sel,
            city=city_sel,
            pincode=pin_sel,
            search=search_q,
        )
        if not suppliers:
            st.info("No verified suppliers matched your location filter.")
        else:
            s_cols = st.columns(2)
            for idx, s in enumerate(suppliers):
                with s_cols[idx % 2]:
                    with st.container(border=True):
                        c_img, c_body = st.columns([1, 3])
                        with c_img:
                            render_supplier_logo(s, width=90)
                        with c_body:
                            feat_tag = " · 🌟 Featured" if s["is_featured"] else ""
                            st.markdown(f"**{s['business_name']}** {feat_tag}")
                            st.markdown(status_pill(s["verification_status"]), unsafe_allow_html=True)
                            st.write(f"📍 {s['area']}, {s['city']}, {s['state']} - {s['pincode']}")
                            st.write(f"⭐ {render_stars(s['rating_avg'])} ({s['rating_count']} reviews) · 📦 {s['active_products_count']} materials")
                            st.caption(
                                f"Delivery: {'Available' if s['delivery_available'] else 'Pickup Only'} | "
                                f"Base Charge: {format_inr(s['base_delivery_charge'])} | Free over {format_inr(s['free_delivery_threshold'])}"
                            )
                            st.caption(f"Service Areas: {s.get('service_locations') or s['city']}")
                        with st.expander("Recent Customer Reviews"):
                            revs = _cached_supplier_reviews(s["supplier_id"])
                            if not revs:
                                st.caption("No reviews yet.")
                            else:
                                for rv in revs[:3]:
                                    st.markdown(f"**{rv['customer_name']}** — {render_stars(rv['overall_rating'])}")
                                    st.caption(rv.get("comment") or "")

    elif home_section == sec_bulk:
        bulk_prods = [p for p in products if float(p.get("bulk_discount_percent") or 0) > 0]
        if not bulk_prods:
            st.info("No bulk discount deals available under current filter.")
        else:
            for p in bulk_prods[:12]:
                with st.container(border=True):
                    b1, b2, b3 = st.columns([2.5, 1.5, 1])
                    with b1:
                        st.markdown(f"**{p['name']}** ({p['brand']})")
                        st.caption(f"{p['category_name']} · Supplier: {p['supplier_name']} · {p['supplier_city']}")
                    with b2:
                        st.markdown(
                            f"<span class='onx-off-badge'>{float(p['bulk_discount_percent']):.1f}% OFF</span> on **{float(p['bulk_min_qty']):.0f}+ {html.escape(p['unit'])}**",
                            unsafe_allow_html=True,
                        )
                        st.caption(f"Base Price: {format_inr(p['unit_price'])} / {p['unit']}")
                    with b3:
                        if st.button("Request Quote", key=f"bulk_rfq_{p['product_id']}", type="primary", use_container_width=True):
                            navigate_to("customer_quotations" if user and user["role"] == "customer" else "login")

    elif home_section == sec_how:
        st.markdown("<div class='onx-section-head'>HOW BUILDCONNECT WORKS</div>", unsafe_allow_html=True)
        h1, h2, h3, h4 = st.columns(4)
        with h1:
            with st.container(border=True):
                st.markdown("#### 1️⃣ Search & Filter")
                st.write("Browse verified local suppliers by State, City, Area or PIN code across 20 building categories.")
        with h2:
            with st.container(border=True):
                st.markdown("#### 2️⃣ Bulk Cart or RFQ")
                st.write("Order directly with bulk discounts or send a BOQ Request for Quotation to multiple suppliers.")
        with h3:
            with st.container(border=True):
                st.markdown("#### 3️⃣ Jobsite Delivery")
                st.write("Suppliers reserve stock, assign tippers/vehicles, and update dispatch status live.")
        with h4:
            with st.container(border=True):
                st.markdown("#### 4️⃣ GST Invoice & Review")
                st.write("Confirm site receipt, download PDF GST tax invoices, and rate material & delivery quality.")

    else:
        a_tab, c_tab, p_tab, t_tab = st.tabs(["About Us", "Contact & Support", "Privacy Policy", "Terms & Conditions"])
        with a_tab:
            st.write(
                "**BuildConnect** is a centralized B2B and B2C digital construction material marketplace serving "
                "homeowners, architects, builders, and trade contractors across Telangana and Andhra Pradesh. "
                "From structural concrete, steel, and sand to architectural glass, timber, quartz, and machinery, "
                "BuildConnect streamlines transparent pricing, RFQ comparisons, and scheduled site deliveries."
            )
        with c_tab:
            st.write("**Customer & Supplier Support Desk**")
            st.write("- Email: `support@buildconnect.in`")
            st.write("- Phone: `+91-40-4800-2026` (Mon–Sat, 08:00 AM – 07:00 PM IST)")
            st.write("- Regional Hubs: Hyderabad (Kukatpally/Jeedimetla), Guntur (Autonagar), Vijayawada (Bhavanipuram), Narasaraopet.")
        with p_tab:
            st.write(
                "BuildConnect stores only essential account, site delivery, quotation and order records in a secured MySQL "
                "database over TLS. Passwords are hashed with bcrypt, and private customer/supplier data is protected by "
                "strict role-based authorization."
            )
        with t_tab:
            st.write(
                "1. All material prices are listed in Indian Rupees (₹) with transparent GST breakdown.\n"
                "2. Online payment methods (Simulated UPI / Bank Transfer Reference) and supplier subscriptions are for "
                "demonstration purposes unless an authorized payment gateway is configured.\n"
                "3. The Budget Calculator provides material cost estimates only and does not offer structural engineering advice."
            )

    render_footer()

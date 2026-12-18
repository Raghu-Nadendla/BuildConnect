"""Shared UI components, styling, messaging, and notification widgets for BuildConnect."""

from __future__ import annotations

import base64
import html
import time
from pathlib import Path
from typing import Optional

import streamlit as st

from backend.messaging_service import get_thread, list_conversations, list_messageable_contacts, send_message
from backend.notification_service import get_unread_count, get_user_notifications, mark_all_read, mark_notification_read
from utils.helpers import format_inr, get_project_root, render_stars, resolve_image


@st.cache_data(show_spinner=False)
def _read_static_css() -> str:
    css_path = get_project_root() / "assets" / "style.css"
    return css_path.read_text(encoding="utf-8") if css_path.exists() else ""


def load_css() -> None:
    css = _read_static_css()
    if css:
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def local_image_data_uri(rel_path: Optional[str], fallback: str = "assets/images/default_product.png") -> str:
    root = get_project_root()
    target = (root / rel_path) if rel_path else (root / fallback)
    if not target.exists():
        target = root / fallback
    if not target.exists():
        return ""
    ext = target.suffix.lstrip(".").lower() or "png"
    b64 = base64.b64encode(target.read_bytes()).decode("ascii")
    return f"data:image/{ext};base64,{b64}"


def navigate_to(page: str) -> None:
    st.session_state["current_page"] = page
    st.rerun()


def section_selector(options: list[str], key: str, default: Optional[str] = None) -> str:
    """Render a fast horizontal section switcher so hidden sections do not execute DB queries."""
    fallback = default or options[0]
    if hasattr(st, "segmented_control"):
        chosen = st.segmented_control(
            "Section",
            options,
            default=fallback,
            label_visibility="collapsed",
            key=key,
        )
        return chosen or fallback
    return st.radio("Section", options, horizontal=True, label_visibility="collapsed", key=key) or fallback


def render_top_navbar() -> None:
    user = st.session_state.get("user")
    logo_path = get_project_root() / "assets" / "logo.png"

    st.markdown(
        """
        <div class="onx-announce">
          <span class="onx-pulse-dot"></span>
          <span>B2B &amp; B2C CONSTRUCTION MARKETPLACE · DIRECT SUPPLIER PRICING · HYDERABAD · GUNTUR · VIJAYAWADA · NARASARAOPET</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        col_logo, col_nav = st.columns([2.6, 5.4])
        with col_logo:
            if logo_path.exists():
                st.image(str(logo_path), width=250)
            else:
                st.markdown("### 🏗️ BuildConnect")

        with col_nav:
            if not user:
                st.markdown('<span class="onx-mob-2col"></span>', unsafe_allow_html=True)
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    if st.button("🏠 Home", key="nav_pub_home", use_container_width=True):
                        navigate_to("home")
                with c2:
                    if st.button("🧱 Catalog", key="nav_pub_mat", use_container_width=True):
                        st.session_state["home_tab_hint"] = "materials"
                        navigate_to("home")
                with c3:
                    if st.button("🔐 Login", key="nav_pub_login", use_container_width=True):
                        navigate_to("login")
                with c4:
                    if st.button("Sign Up", key="nav_pub_reg", type="primary", use_container_width=True):
                        navigate_to("register")
            else:
                now_ts = time.monotonic()
                cache_uid = st.session_state.get("_nav_unread_uid")
                cache_ts = st.session_state.get("_nav_unread_ts", 0.0)
                if cache_uid == user["user_id"] and (now_ts - cache_ts) < 20.0:
                    unread = st.session_state.get("_nav_unread_val", 0)
                else:
                    unread = 0
                    try:
                        unread = get_unread_count(user)
                    except Exception:
                        unread = 0
                    st.session_state["_nav_unread_uid"] = user["user_id"]
                    st.session_state["_nav_unread_val"] = unread
                    st.session_state["_nav_unread_ts"] = now_ts
                role_label = user["role"].replace("_", " ").title()
                st.markdown(
                    f"<div style='padding:0.35rem 0.7rem;margin-bottom:0.35rem;background:#EEF4FF;border:1px solid #DBEAFE;border-radius:10px;font-size:0.82rem;color:#102A72;display:flex;justify-content:space-between;align-items:center;'>"
                    f"<span><b>{html.escape(user['full_name'])}</b></span>"
                    f"<span style='color:#D96F08;font-weight:700;'>{html.escape(role_label)}</span>"
                    f"</div>"
                    f"<span class='onx-mob-2col'></span>",
                    unsafe_allow_html=True,
                )
                if user["role"] == "customer":
                    c2, c3, c4, c5 = st.columns(4)
                else:
                    c2, c4, c5 = st.columns(3)
                with c2:
                    if st.button("🌐 Store", key="nav_auth_home", use_container_width=True):
                        navigate_to("home")
                if user["role"] == "customer":
                    with c3:
                        if st.button("🛒 Basket", key="nav_auth_cart", use_container_width=True):
                            navigate_to("customer_cart")
                with c4:
                    badge = f" ({unread})" if unread > 0 else ""
                    if st.button(f"📊 Portal{badge}", key="nav_auth_portal", type="primary", use_container_width=True):
                        navigate_to(default_page_for_role(user["role"]))
                with c5:
                    if st.button("🚪 Exit", key="nav_auth_logout", use_container_width=True):
                        for k in list(st.session_state.keys()):
                            del st.session_state[k]
                        st.session_state["current_page"] = "home"
                        st.rerun()


def default_page_for_role(role: str) -> str:
    return {
        "customer": "customer_dashboard",
        "supplier": "supplier_dashboard",
        "delivery_staff": "delivery_dashboard",
        "admin": "admin_dashboard",
    }.get(role, "home")


def kpi_box(label: str, value: str) -> None:
    st.markdown(
        f"""
        <div class="bc-kpi">
          <div class="bc-kpi-label">{html.escape(str(label))}</div>
          <div class="bc-kpi-value">{html.escape(str(value))}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_pill(status: str) -> str:
    s = (status or "").lower()
    if s in {"approved", "delivered", "paid", "completed", "resolved", "accepted", "active", "in stock"}:
        cls = "bc-pill-green"
    elif s in {"pending", "submitted", "open", "assigned", "picked up", "in transit", "out for delivery", "in_review", "low stock", "cod_pending"}:
        cls = "bc-pill-orange"
    elif s in {"confirmed", "preparing", "dispatched", "quoted", "converted"}:
        cls = "bc-pill-blue"
    elif s in {"rejected", "cancelled", "failed", "delivery failed", "expired", "out of stock"}:
        cls = "bc-pill-red"
    else:
        cls = "bc-pill-gray"
    return f"<span class='bc-pill {cls}'>{html.escape(str(status).replace('_', ' ').title())}</span>"


def render_product_image(product: dict, width: Optional[int] = None) -> None:
    img_src = resolve_image(
        product.get("image_path") or product.get("category_image_path"),
        product.get("image_data"),
        "assets/images/default_product.png",
    )
    if img_src is not None:
        if width:
            st.image(img_src, width=width)
        else:
            st.image(img_src, use_container_width=True)


def render_supplier_logo(supplier: dict, width: int = 96) -> None:
    img_src = resolve_image(
        supplier.get("logo_path"),
        supplier.get("logo_data"),
        "assets/images/default_supplier.png",
    )
    if img_src is not None:
        st.image(img_src, width=width)


def render_notifications_panel(user: dict, key_prefix: str = "notif") -> None:
    st.subheader("🔔 Notifications")
    col1, col2 = st.columns([3, 1])
    with col2:
        if st.button("Mark All Read", key=f"{key_prefix}_mark_all", use_container_width=True):
            mark_all_read(user)
            st.rerun()

    notifs = get_user_notifications(user, unread_only=False, limit=30)
    if not notifs:
        st.info("No notifications yet.")
        return

    for n in notifs:
        is_unread = not n["is_read"]
        bg = "#FFF7ED" if is_unread else "#FFFFFF"
        border = "#F97316" if is_unread else "#E2E8F0"
        st.markdown(
            f"""
            <div style="background:{bg};border:1px solid {border};border-radius:10px;padding:0.75rem 1rem;margin-bottom:0.5rem;">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong style="color:#0F2942;">{html.escape(n['title'])}</strong>
                <span style="font-size:0.78rem;color:#64748B;">{html.escape(str(n['created_at'])[:16])}</span>
              </div>
              <div style="font-size:0.9rem;color:#334155;margin-top:0.25rem;">{html.escape(n['message'])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if is_unread:
            if st.button("Mark Read", key=f"{key_prefix}_rd_{n['notification_id']}"):
                mark_notification_read(user, n["notification_id"])
                st.rerun()


def render_messaging_panel(user: dict, key_prefix: str = "msg") -> None:
    st.subheader("💬 Direct In-App Messaging")
    col_refresh, _ = st.columns([1, 4])
    with col_refresh:
        if st.button("🔄 Refresh Messages", key=f"{key_prefix}_refresh", use_container_width=True):
            st.rerun()

    contacts = list_messageable_contacts(user)
    conversations = list_conversations(user)

    col_left, col_right = st.columns([1.2, 2.3])
    with col_left:
        st.markdown("**Active Conversations**")
        if conversations:
            for conv in conversations:
                unread_tag = f" 🔴({conv['unread_count']})" if conv["unread_count"] else ""
                label = f"{conv['display_name']}{unread_tag}"
                if st.button(label, key=f"{key_prefix}_conv_{conv['user_id']}", use_container_width=True):
                    st.session_state[f"{key_prefix}_active_partner"] = int(conv["user_id"])
        else:
            st.caption("No conversations yet.")

        st.divider()
        st.markdown("**Start / Select Recipient**")
        if contacts:
            options = {
                f"{c['display_name']} ({c['role'].title()}{' - ' + c['city'] if c.get('city') else ''})": int(c["user_id"])
                for c in contacts
            }
            selected_label = st.selectbox("Choose contact", list(options.keys()), key=f"{key_prefix}_contact_sel")
            if st.button("Open Chat", key=f"{key_prefix}_open_chat", use_container_width=True):
                st.session_state[f"{key_prefix}_active_partner"] = options[selected_label]
                st.rerun()

    with col_right:
        partner_id = st.session_state.get(f"{key_prefix}_active_partner")
        if not partner_id and conversations:
            partner_id = int(conversations[0]["user_id"])
            st.session_state[f"{key_prefix}_active_partner"] = partner_id

        if not partner_id:
            st.info("Select a conversation or start a new chat from the left panel.")
            return

        thread = get_thread(user, partner_id)
        st.markdown("**Conversation Thread**")
        if not thread:
            st.caption("No messages in this thread yet. Send a message below.")
        else:
            for m in thread:
                mine = int(m["sender_user_id"]) == int(user["user_id"])
                align = "flex-end" if mine else "flex-start"
                bubble_bg = "#0F2942" if mine else "#F1F5F9"
                bubble_fg = "#FFFFFF" if mine else "#0F172A"
                subj_html = f"<div style='font-size:0.75rem;opacity:0.85;margin-bottom:2px;'><b>{html.escape(m['subject'])}</b></div>" if m.get("subject") else ""
                st.markdown(
                    f"""
                    <div style="display:flex;justify-content:{align};margin-bottom:0.5rem;">
                      <div style="max-width:80%;background:{bubble_bg};color:{bubble_fg};padding:0.65rem 0.9rem;border-radius:10px;">
                        {subj_html}
                        <div style="font-size:0.9rem;">{html.escape(m['body'])}</div>
                        <div style="font-size:0.72rem;opacity:0.75;margin-top:4px;">{html.escape(m['sender_name'])} · {html.escape(str(m['created_at'])[:16])}</div>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        with st.form(f"{key_prefix}_send_form", clear_on_submit=True):
            ctx_type = st.selectbox("Topic", ["general", "product", "rfq", "order"], key=f"{key_prefix}_ctx")
            subj = st.text_input("Subject (optional)", key=f"{key_prefix}_subj")
            body = st.text_area("Message", placeholder="Ask about availability, bulk rates, or delivery timing...", key=f"{key_prefix}_body")
            submitted = st.form_submit_button("Send Message", type="primary")
            if submitted:
                try:
                    send_message(user, partner_id, body, subject=subj, context_type=ctx_type)
                    st.success("Message sent!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))


def render_footer() -> None:
    st.markdown(
        """
        <div class="bc-footer">
          <div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:1.5rem;">
            <div style="flex:2;min-width:240px;">
              <h4><strong>Build</strong>Connect</h4>
              <p style="margin:0;color:#CBD5E1;">
                Centralized Construction Material Marketplace connecting builders, homeowners and contractors with verified local suppliers across Hyderabad, Guntur, Vijayawada and Narasaraopet.
              </p>
            </div>
            <div style="flex:1;min-width:170px;">
              <h4>Platform</h4>
              <div>• Verified Regional Suppliers</div>
              <div>• Bulk Quotations &amp; Comparison</div>
              <div>• Scheduled Site Deliveries</div>
              <div>• GST Tax Invoices (INR ₹)</div>
            </div>
            <div style="flex:1;min-width:190px;">
              <h4>Support &amp; Compliance</h4>
              <div>📧 support@buildconnect.in</div>
              <div>📞 +91-40-4800-2026 (IST)</div>
              <div>🕒 Mon–Sat: 08:00 AM – 07:00 PM</div>
              <div>🔒 HTTPS &amp; Role-Protected Access</div>
            </div>
          </div>
          <hr style="border-color:rgba(255,255,255,0.12);margin:1rem 0 0.75rem 0;" />
          <div style="font-size:0.8rem;color:#94A3B8;display:flex;justify-content:space-between;flex-wrap:wrap;">
            <span>© 2026 BuildConnect Marketplace. Academic &amp; Demonstration Cloud Deployment.</span>
            <span>Currency: INR (₹) · Time Zone: Asia/Kolkata (IST)</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

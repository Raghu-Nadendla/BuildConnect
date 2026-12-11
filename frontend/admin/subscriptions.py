"""Administrator Subscription Plans & Revenue Model Management page."""

from __future__ import annotations

import streamlit as st

from backend.admin_service import list_subscription_plans_admin, update_subscription_plan
from utils.helpers import format_inr


def render_admin_subscriptions(user: dict) -> None:
    st.markdown("## 💳 Subscription Plans & Simulated Commission Model")
    st.info(
        "Illustrative supplier revenue plans (Free, Basic ₹499/mo, Professional ₹999/mo, Premium ₹1,999/mo). "
        "Actual subscription payment collection is disabled by default."
    )

    plans = list_subscription_plans_admin(user)
    for pl in plans:
        with st.container(border=True):
            st.markdown(f"### {pl['plan_name']} — {format_inr(pl['monthly_price'])}/month")
            st.caption(pl.get("description") or "")
            with st.form(f"adm_plan_{pl['plan_id']}"):
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    price = st.number_input("Monthly Price (₹)", min_value=0.0, value=float(pl["monthly_price"]), step=100.0)
                with c2:
                    comm = st.number_input("Commission %", min_value=0.0, max_value=25.0, value=float(pl["commission_percent"]), step=0.25)
                with c3:
                    max_p = st.number_input("Max Products", min_value=1, value=int(pl["max_products"]), step=5)
                with c4:
                    feat = st.checkbox("Featured Listing", value=bool(pl["featured_listing"]))
                    act = st.checkbox("Active Plan", value=bool(pl["is_active"]))
                if st.form_submit_button("Save Plan Settings", type="primary"):
                    try:
                        update_subscription_plan(user, pl["plan_id"], price, comm, max_p, feat, act)
                        st.success("Subscription plan updated!")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

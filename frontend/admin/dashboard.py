"""Administrator Overview Dashboard with Platform KPIs and Notifications."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from backend.admin_service import get_admin_reports, get_platform_kpis, list_audit_logs
from frontend.components import kpi_box, render_notifications_panel, section_selector
from utils.helpers import format_inr


def render_admin_dashboard(user: dict) -> None:
    st.markdown(f"## 🛡️ BuildConnect Administrator Dashboard")
    kpis = get_platform_kpis(user)

    r1c1, r1c2, r1c3, r1c4, r1c5 = st.columns(5)
    with r1c1:
        kpi_box("Customers", str(kpis.get("total_customers", 0)))
    with r1c2:
        kpi_box("Suppliers (Verified)", f"{kpis.get('total_suppliers', 0)} ({kpis.get('verified_suppliers', 0)})")
    with r1c3:
        kpi_box("Pending Approvals", str(kpis.get("pending_suppliers", 0)))
    with r1c4:
        kpi_box("Active Products", str(kpis.get("total_products", 0)))
    with r1c5:
        kpi_box("Total Orders", str(kpis.get("total_orders", 0)))

    r2c1, r2c2, r2c3, r2c4, r2c5 = st.columns(5)
    with r2c1:
        kpi_box("Total RFQs", str(kpis.get("total_quotations", 0)))
    with r2c2:
        kpi_box("Completed Deliveries", str(kpis.get("completed_deliveries", 0)))
    with r2c3:
        kpi_box("Total GMV", format_inr(kpis.get("gmv_total", 0)))
    with r2c4:
        kpi_box("Platform Commission", format_inr(kpis.get("platform_commission_revenue", 0)))
    with r2c5:
        kpi_box("Open Complaints", str(kpis.get("open_complaints", 0)))

    section = section_selector(["📊 Platform Analytics", "📜 Administrative Audit Logs", "🔔 Notifications"], key="ad_sec")

    if section == "📊 Platform Analytics":
        rep = get_admin_reports(user)
        c1, c2 = st.columns(2)
        with c1:
            if rep["by_city"]:
                df_c = pd.DataFrame(rep["by_city"])
                df_c["total_gmv"] = df_c["total_gmv"].astype(float)
                st.plotly_chart(
                    px.bar(df_c, x="city", y="total_gmv", title="Order Value (GMV ₹) by City", color_discrete_sequence=["#0F2942"]),
                    use_container_width=True,
                )
        with c2:
            if rep["by_category"]:
                df_cat = pd.DataFrame(rep["by_category"])
                df_cat["sales_amount"] = df_cat["sales_amount"].astype(float)
                st.plotly_chart(
                    px.pie(df_cat, names="category_name", values="sales_amount", title="Sales Share by Material Category", hole=0.4),
                    use_container_width=True,
                )

    elif section == "📜 Administrative Audit Logs":
        logs = list_audit_logs(user, limit=150)
        if logs:
            st.dataframe(pd.DataFrame(logs)[["created_at", "actor_name", "action", "entity_type", "entity_id", "details"]], use_container_width=True)
        else:
            st.info("No audit logs recorded yet.")

    else:
        render_notifications_panel(user, key_prefix="admin_notif")

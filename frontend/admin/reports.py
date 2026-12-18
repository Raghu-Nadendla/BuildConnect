"""Administrator Analytical Reports, CSV Downloads, and Audit Log Viewer."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from backend.admin_service import get_admin_reports, list_audit_logs


def render_admin_reports(user: dict) -> None:
    st.markdown("## 📈 Platform Reports & CSV Exports")
    rep = get_admin_reports(user)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("### 📍 Orders & GMV by City")
        if rep["by_city"]:
            df_city = pd.DataFrame(rep["by_city"])
            df_city["total_gmv"] = df_city["total_gmv"].astype(float)
            st.plotly_chart(px.bar(df_city, x="city", y="total_gmv", color="orders_count", title="City-Wise GMV (₹)"), use_container_width=True)
            st.download_button(
                "⬇️ Download City Report (CSV)",
                data=df_city.to_csv(index=False).encode("utf-8"),
                file_name="buildconnect_city_report.csv",
                mime="text/csv",
            )
    with c2:
        st.markdown("### 🧱 Sales by Material Category")
        if rep["by_category"]:
            df_cat = pd.DataFrame(rep["by_category"])
            df_cat["sales_amount"] = df_cat["sales_amount"].astype(float)
            st.plotly_chart(px.bar(df_cat, x="category_name", y="sales_amount", color_discrete_sequence=["#F97316"], title="Category-Wise Revenue (₹)"), use_container_width=True)
            st.download_button(
                "⬇️ Download Category Report (CSV)",
                data=df_cat.to_csv(index=False).encode("utf-8"),
                file_name="buildconnect_category_report.csv",
                mime="text/csv",
            )

    st.markdown("### 🏢 Supplier Performance Report")
    if rep["supplier_performance"]:
        df_sup = pd.DataFrame(rep["supplier_performance"])
        st.dataframe(df_sup, use_container_width=True)
        st.download_button(
            "⬇️ Download Supplier Performance (CSV)",
            data=df_sup.to_csv(index=False).encode("utf-8"),
            file_name="buildconnect_supplier_performance.csv",
            mime="text/csv",
        )

    st.markdown("### 📜 Administrative Audit Log Export")
    logs = list_audit_logs(user, limit=300)
    if logs:
        df_logs = pd.DataFrame(logs)[["audit_id", "created_at", "actor_name", "actor_email", "action", "entity_type", "entity_id", "details"]]
        st.dataframe(df_logs, use_container_width=True)
        st.download_button(
            "⬇️ Download Audit Logs (CSV)",
            data=df_logs.to_csv(index=False).encode("utf-8"),
            file_name="buildconnect_audit_logs.csv",
            mime="text/csv",
        )

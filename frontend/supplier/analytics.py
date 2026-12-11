"""Supplier Sales Analytics, Charts, and CSV Report Exports."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from backend.inventory_service import get_supplier_inventory
from backend.supplier_service import get_supplier_sales_analytics
from frontend.components import kpi_box
from utils.helpers import format_inr, render_stars


def render_supplier_analytics(user: dict) -> None:
    st.markdown("## 📈 Sales, Inventory & Quotation Analytics")
    data = get_supplier_sales_analytics(user)
    totals = data["totals"]

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_box("Gross Sales", format_inr(totals["total_revenue"]))
    with k2:
        kpi_box("Delivered Revenue", format_inr(totals["delivered_revenue"]))
    with k3:
        kpi_box("Customer Rating", render_stars(data["rating_avg"]))
    with k4:
        kpi_box("Quote Conversion", f"{data['quotation_stats']['conversion_rate']}% ({data['quotation_stats']['won']}/{data['quotation_stats']['total']})")

    c1, c2 = st.columns(2)
    with c1:
        daily = data["daily_sales"]
        if daily:
            df_d = pd.DataFrame(daily)
            df_d["revenue"] = df_d["revenue"].astype(float)
            fig = px.bar(df_d, x="sale_date", y="revenue", title="Daily Sales Revenue (₹)", color_discrete_sequence=["#0F2942"])
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No daily sales data yet.")

    with c2:
        monthly = data["monthly_sales"]
        if monthly:
            df_m = pd.DataFrame(monthly)
            df_m["revenue"] = df_m["revenue"].astype(float)
            fig_m = px.line(df_m, x="sale_month", y="revenue", markers=True, title="Monthly Revenue Trend (₹)", color_discrete_sequence=["#F97316"])
            st.plotly_chart(fig_m, use_container_width=True)
        else:
            st.info("No monthly sales data yet.")

    st.markdown("### 🏆 Best-Selling Materials")
    best = data["best_selling"]
    if best:
        df_b = pd.DataFrame(best)
        df_b["total_sales"] = df_b["total_sales"].astype(float)
        st.dataframe(df_b, use_container_width=True)
        st.download_button(
            "⬇️ Download Sales Report (CSV)",
            data=df_b.to_csv(index=False).encode("utf-8"),
            file_name="supplier_best_selling_report.csv",
            mime="text/csv",
        )
    else:
        st.caption("No completed line items yet.")

    st.markdown("### 📦 Inventory Status Report")
    inv = get_supplier_inventory(user)
    if inv:
        df_inv = pd.DataFrame(inv)[["sku", "name", "category_name", "unit", "unit_price", "available_qty", "reserved_qty", "reorder_level", "stock_status"]]
        st.dataframe(df_inv, use_container_width=True)
        st.download_button(
            "⬇️ Download Inventory Report (CSV)",
            data=df_inv.to_csv(index=False).encode("utf-8"),
            file_name="supplier_inventory_report.csv",
            mime="text/csv",
        )

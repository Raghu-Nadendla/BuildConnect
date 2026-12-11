"""Customer Construction Material Budget Calculator (cost estimation only)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from backend.product_service import list_categories, list_public_products
from frontend.components import kpi_box
from utils.helpers import format_inr


def render_customer_budget(user: dict) -> None:
    st.markdown("## 🧮 Construction Material Budget Calculator")
    st.warning(
        "⚠️ **Disclaimer:** This calculator estimates material expenditure based on user-entered quantities and "
        "marketplace rates. It does **not** provide structural engineering designs, load calculations, or architectural recommendations."
    )

    total_budget = st.number_input(
        "Enter Your Total Construction Material Budget (₹)",
        min_value=10000.0,
        value=500000.0,
        step=25000.0,
    )

    categories = list_categories(active_only=True)
    products = list_public_products(verified_only=True)

    # Compute average marketplace rate per category as sensible editable defaults
    cat_defaults = {}
    for c in categories:
        cat_prods = [float(p["unit_price"]) for p in products if p["category_id"] == c["category_id"]]
        avg_rate = round(sum(cat_prods) / len(cat_prods), 2) if cat_prods else 500.0
        cat_defaults[c["category_id"]] = avg_rate

    if "budget_lines" not in st.session_state:
        st.session_state["budget_lines"] = [
            {"Category": "Cement", "Unit": "Bag (50 kg)", "Qty": 250.0, "Unit Rate (₹)": cat_defaults.get(1, 385.0), "GST %": 28.0},
            {"Category": "Sand", "Unit": "Ton", "Qty": 35.0, "Unit Rate (₹)": cat_defaults.get(2, 1350.0), "GST %": 5.0},
            {"Category": "Bricks", "Unit": "1000 Nos", "Qty": 12.0, "Unit Rate (₹)": cat_defaults.get(3, 7200.0), "GST %": 12.0},
            {"Category": "Steel and TMT bars", "Unit": "Ton", "Qty": 3.5, "Unit Rate (₹)": cat_defaults.get(4, 63500.0), "GST %": 18.0},
            {"Category": "Aggregates", "Unit": "Ton", "Qty": 30.0, "Unit Rate (₹)": cat_defaults.get(5, 1120.0), "GST %": 5.0},
        ]

    st.markdown("### Edit Material Quantities & Estimated Rates")
    cat_names = [c["name"] for c in categories]
    with st.form("add_budget_line"):
        b1, b2, b3, b4, b5 = st.columns([1.8, 1.2, 1, 1.2, 0.9])
        with b1:
            sel_cat = st.selectbox("Category", cat_names)
        cat_obj = next(c for c in categories if c["name"] == sel_cat)
        with b2:
            b_unit = st.text_input("Unit", value=cat_obj["default_unit"])
        with b3:
            b_qty = st.number_input("Quantity", min_value=0.0, value=10.0, step=1.0)
        with b4:
            b_rate = st.number_input("Rate (₹)", min_value=0.0, value=float(cat_defaults.get(cat_obj["category_id"], 500.0)), step=10.0)
        with b5:
            b_gst = st.number_input("GST %", min_value=0.0, max_value=28.0, value=float(cat_obj["default_gst_percent"]), step=1.0)
        if st.form_submit_button("➕ Add / Append Category Item"):
            st.session_state["budget_lines"].append(
                {"Category": sel_cat, "Unit": b_unit, "Qty": b_qty, "Unit Rate (₹)": b_rate, "GST %": b_gst}
            )
            st.rerun()

    df = pd.DataFrame(st.session_state["budget_lines"])
    edited_df = st.data_editor(
        df,
        num_rows="dynamic",
        use_container_width=True,
        key="budget_editor",
    )
    st.session_state["budget_lines"] = edited_df.to_dict("records")

    if edited_df.empty:
        st.info("Add material rows to calculate your construction budget.")
        return

    calc_df = edited_df.copy()
    calc_df["Base Cost (₹)"] = calc_df["Qty"].astype(float) * calc_df["Unit Rate (₹)"].astype(float)
    calc_df["GST Amount (₹)"] = calc_df["Base Cost (₹)"] * calc_df["GST %"].astype(float) / 100.0
    calc_df["Total Estimated (₹)"] = calc_df["Base Cost (₹)"] + calc_df["GST Amount (₹)"]

    est_total = float(calc_df["Total Estimated (₹)"].sum())
    remaining = float(total_budget) - est_total
    utilization = round((est_total / total_budget) * 100, 1) if total_budget > 0 else 0.0

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_box("Target Budget", format_inr(total_budget))
    with k2:
        kpi_box("Estimated Expense", format_inr(est_total))
    with k3:
        kpi_box("Remaining Balance", format_inr(remaining))
    with k4:
        kpi_box("Budget Utilization", f"{utilization}%")

    if remaining < 0:
        st.error(f"Estimated material expense exceeds your target budget by {format_inr(abs(remaining))}.")
    else:
        st.success(f"Estimated expense is within budget with {format_inr(remaining)} remaining.")

    cat_summary = calc_df.groupby("Category", as_index=False)["Total Estimated (₹)"].sum()
    c_chart1, c_chart2 = st.columns(2)
    with c_chart1:
        fig_bar = px.bar(
            cat_summary,
            x="Category",
            y="Total Estimated (₹)",
            title="Category-Wise Estimated Material Spend (₹)",
            color_discrete_sequence=["#F97316"],
        )
        st.plotly_chart(fig_bar, use_container_width=True)
    with c_chart2:
        fig_pie = px.pie(
            cat_summary,
            names="Category",
            values="Total Estimated (₹)",
            title="Budget Allocation Share",
            hole=0.4,
        )
        st.plotly_chart(fig_pie, use_container_width=True)

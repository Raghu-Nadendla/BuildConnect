"""Supplier Inventory Management, Low-Stock Alerts, and Transaction Log."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from backend.inventory_service import adjust_stock, get_inventory_transactions, get_supplier_inventory
from frontend.components import kpi_box, status_pill


def render_supplier_inventory(user: dict) -> None:
    st.markdown("## 📊 Inventory & Stock Management")
    inv_rows = get_supplier_inventory(user)

    out_cnt = sum(1 for r in inv_rows if r["stock_status"] == "Out of Stock")
    low_cnt = sum(1 for r in inv_rows if r["stock_status"] == "Low Stock")
    total_reserved = sum(float(r["reserved_qty"]) for r in inv_rows)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        kpi_box("Tracked SKUs", str(len(inv_rows)))
    with k2:
        kpi_box("Low-Stock Alerts", str(low_cnt))
    with k3:
        kpi_box("Out of Stock", str(out_cnt))
    with k4:
        kpi_box("Reserved Units", f"{total_reserved:.1f}")

    if low_cnt > 0 or out_cnt > 0:
        st.warning(f"⚠️ Attention: {out_cnt} out-of-stock item(s) and {low_cnt} low-stock item(s) require restocking.")

    tab_stock, tab_hist = st.tabs(["📦 Live Stock Levels & Adjustments", "📜 Inventory Ledger"])

    with tab_stock:
        if not inv_rows:
            st.info("Add products first to manage stock.")
        else:
            for r in inv_rows:
                with st.container(border=True):
                    c1, c2 = st.columns([2.2, 1.8])
                    with c1:
                        st.markdown(f"**{r['name']}** ({r['brand']}) · {r['category_name']}")
                        st.markdown(status_pill(r["stock_status"]), unsafe_allow_html=True)
                        st.write(
                            f"Available: **{float(r['available_qty']):.2f} {r['unit']}** | "
                            f"Reserved: **{float(r['reserved_qty']):.2f}** | "
                            f"Reorder Level: {float(r['reorder_level']):.1f}"
                        )
                        st.caption(f"Warehouse: {r.get('warehouse_location') or 'Main Yard'}")
                    with c2:
                        with st.form(f"inv_adj_{r['product_id']}"):
                            a1, a2 = st.columns(2)
                            with a1:
                                tx_type = st.selectbox("Action", ["restock", "manual_adjustment"], key=f"tx_{r['product_id']}")
                                delta = st.number_input("Qty Change (+/-)", value=50.0, step=10.0, key=f"dl_{r['product_id']}")
                            with a2:
                                reord = st.number_input("Reorder Alert", min_value=0.0, value=float(r["reorder_level"]), step=5.0, key=f"ro_{r['product_id']}")
                                wh = st.text_input("Warehouse", value=r.get("warehouse_location") or "", key=f"wh_{r['product_id']}")
                            notes = st.text_input("Notes", placeholder="Batch # / Weighbridge ref", key=f"nt_{r['product_id']}")
                            if st.form_submit_button("Apply Stock Update", type="primary"):
                                try:
                                    adjust_stock(user, r["product_id"], delta, tx_type, notes, reord, wh)
                                    st.success("Inventory updated!")
                                    st.rerun()
                                except Exception as exc:
                                    st.error(str(exc))

    with tab_hist:
        txs = get_inventory_transactions(user, limit=150)
        if not txs:
            st.info("No inventory movements recorded yet.")
        else:
            df = pd.DataFrame(txs)[
                ["created_at", "product_name", "transaction_type", "quantity_change", "available_after", "reserved_after", "unit", "notes"]
            ]
            st.dataframe(df, use_container_width=True)

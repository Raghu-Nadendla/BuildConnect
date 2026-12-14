"""Administrator Material Categories Management page."""

from __future__ import annotations

import streamlit as st

from backend.admin_service import create_or_update_category
from backend.product_service import list_categories
from frontend.components import status_pill


def render_admin_categories(user: dict) -> None:
    st.markdown("## 🧱 Manage Material Categories")
    categories = list_categories(active_only=False)

    with st.expander("➕ Create New Material Category"):
        with st.form("admin_add_cat", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            with c1:
                cname = st.text_input("Category Name *")
            with c2:
                cunit = st.text_input("Default Unit *", value="Unit")
            with c3:
                cgst = st.number_input("Default GST % *", min_value=0.0, max_value=28.0, value=18.0, step=1.0)
            cdesc = st.text_input("Description")
            if st.form_submit_button("Create Category", type="primary"):
                try:
                    create_or_update_category(user, cname, cdesc, cunit, cgst, True)
                    st.success("Category created!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    for cat in categories:
        with st.container(border=True):
            c1, c2 = st.columns([2.5, 1.5])
            with c1:
                st.markdown(f"**{cat['name']}** (`{cat['slug']}`)")
                st.markdown(status_pill("Active" if cat["is_active"] else "Inactive"), unsafe_allow_html=True)
                st.caption(f"Default Unit: {cat['default_unit']} | Default GST: {cat['default_gst_percent']}% | {cat.get('description') or ''}")
            with c2:
                with st.form(f"edit_cat_{cat['category_id']}"):
                    en = st.text_input("Name", value=cat["name"], key=f"cn_{cat['category_id']}")
                    eu = st.text_input("Unit", value=cat["default_unit"], key=f"cu_{cat['category_id']}")
                    eg = st.number_input("GST %", min_value=0.0, max_value=28.0, value=float(cat["default_gst_percent"]), key=f"cg_{cat['category_id']}")
                    ea = st.checkbox("Active", value=bool(cat["is_active"]), key=f"ca_{cat['category_id']}")
                    if st.form_submit_button("Update"):
                        try:
                            create_or_update_category(user, en, cat.get("description") or "", eu, eg, ea, category_id=cat["category_id"])
                            st.success("Updated!")
                            st.rerun()
                        except Exception as exc:
                            st.error(str(exc))

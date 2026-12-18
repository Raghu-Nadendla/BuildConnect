"""BuildConnect — Main Streamlit Application Entry Point."""

from __future__ import annotations

import streamlit as st

from database.connection import get_active_backend_mode, health_check
from frontend.admin.categories import render_admin_categories
from frontend.admin.dashboard import render_admin_dashboard
from frontend.admin.orders import render_admin_orders
from frontend.admin.reports import render_admin_reports
from frontend.admin.subscriptions import render_admin_subscriptions
from frontend.admin.suppliers import render_admin_suppliers
from frontend.admin.users import render_admin_users
from frontend.components import default_page_for_role, load_css, navigate_to, render_top_navbar
from frontend.customer.budget import render_customer_budget
from frontend.customer.cart import render_customer_cart
from frontend.customer.dashboard import render_customer_dashboard
from frontend.customer.orders import render_customer_orders
from frontend.customer.products import render_customer_products
from frontend.customer.profile import render_customer_profile
from frontend.customer.quotations import render_customer_quotations
from frontend.customer.suppliers import render_customer_suppliers
from frontend.delivery.assigned_orders import render_assigned_deliveries
from frontend.delivery.dashboard import render_delivery_dashboard
from frontend.home import render_home_page
from frontend.login import render_login_page
from frontend.register import render_register_page
from frontend.supplier.analytics import render_supplier_analytics
from frontend.supplier.dashboard import render_supplier_dashboard
from frontend.supplier.inventory import render_supplier_inventory
from frontend.supplier.orders import render_supplier_orders
from frontend.supplier.products import render_supplier_products
from frontend.supplier.quotations import render_supplier_quotations
from utils.helpers import get_project_root

st.set_page_config(
    page_title="BuildConnect | Construction Material Marketplace",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="auto",
)


def _render_role_sidebar(user: dict | None) -> None:
    logo_path = get_project_root() / "assets" / "logo.png"
    with st.sidebar:
        if logo_path.exists():
            st.image(str(logo_path), use_container_width=True)
        st.markdown("---")

        if not user:
            st.markdown("### 🌐 Public Navigation")
            if st.button("🏠 Marketplace Home", key="sb_home", use_container_width=True):
                navigate_to("home")
            if st.button("🔐 Sign In", key="sb_login", use_container_width=True):
                navigate_to("login")
            if st.button("📝 Register (Customer / Supplier)", key="sb_reg", use_container_width=True):
                navigate_to("register")
            st.markdown("---")
            st.caption("Browse verified suppliers and prices freely. Login required to place orders or request quotes.")
            return

        role = user["role"]
        st.markdown(f"**{user['full_name']}**")
        st.caption(f"Role: {role.replace('_', ' ').title()}")
        st.markdown("---")

        if st.button("🌐 Public Marketplace", key="sb_pub", use_container_width=True):
            navigate_to("home")

        if role == "customer":
            nav_items = [
                ("📊 Dashboard & Messages", "customer_dashboard"),
                ("🏢 Search Suppliers", "customer_suppliers"),
                ("🧱 Browse Materials", "customer_products"),
                ("🛒 Bulk Cart & Checkout", "customer_cart"),
                ("📑 RFQs & Compare Quotes", "customer_quotations"),
                ("📦 Orders & Invoices", "customer_orders"),
                ("🧮 Budget Calculator", "customer_budget"),
                ("👤 Profile & Addresses", "customer_profile"),
            ]
        elif role == "supplier":
            nav_items = [
                ("🏢 Dashboard & Business", "supplier_dashboard"),
                ("📦 Manage Products", "supplier_products"),
                ("📊 Inventory & Alerts", "supplier_inventory"),
                ("📑 Quotation Requests", "supplier_quotations"),
                ("🚚 Orders & Dispatch", "supplier_orders"),
                ("📈 Sales Analytics", "supplier_analytics"),
            ]
        elif role == "delivery_staff":
            nav_items = [
                ("🚛 Delivery Dashboard", "delivery_dashboard"),
                ("📦 Assigned Deliveries", "delivery_assigned"),
            ]
        elif role == "admin":
            nav_items = [
                ("🛡️ Admin Overview", "admin_dashboard"),
                ("👥 Users & Delivery Staff", "admin_users"),
                ("🏢 Supplier Approvals", "admin_suppliers"),
                ("🧱 Material Categories", "admin_categories"),
                ("📦 Orders & Complaints", "admin_orders"),
                ("💳 Subscription Plans", "admin_subscriptions"),
                ("📈 Reports & Audit Logs", "admin_reports"),
            ]
        else:
            nav_items = []

        for label, target in nav_items:
            if st.button(label, key=f"sb_{target}", use_container_width=True):
                navigate_to(target)

        st.markdown("---")
        if st.button("🚪 Logout", key="sb_logout", use_container_width=True):
            for k in list(st.session_state.keys()):
                del st.session_state[k]
            st.session_state["current_page"] = "home"
            st.rerun()


@st.cache_data(ttl=60, show_spinner=False)
def _cached_health_check() -> tuple[bool, str]:
    return health_check()


def main() -> None:
    load_css()

    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "home"

    user = st.session_state.get("user")
    # Check DB availability (cached 60s; contains no private user data)
    db_ok, db_msg = _cached_health_check()
    if not db_ok:
        _cached_health_check.clear()
        db_ok, db_msg = _cached_health_check()
    _render_role_sidebar(user)
    with st.sidebar:
        mode = get_active_backend_mode()
        if mode == "sqlite":
            st.caption("🗄️ DB: Local Embedded SQLite (Zero-XAMPP Mode)")
        elif mode == "mysql":
            st.caption("🗄️ DB: MySQL Connected")
    render_top_navbar()

    if not db_ok:
        st.error(
            f"⚠️ Database connection is currently unavailable: {db_msg}\n\n"
            "If running locally with XAMPP, start MySQL and run `python scripts/initialize_db.py`. "
            "If deployed on Streamlit Cloud, verify `[database]` secrets and TLS settings."
        )
        return

    page = st.session_state.get("current_page", "home")

    # If user is already authenticated and still on login/register, route directly to role dashboard
    if user and page in ("login", "register"):
        page = default_page_for_role(user["role"])
        st.session_state["current_page"] = page

    # Public routes
    if page == "home":
        render_home_page()
        return
    if page == "login":
        render_login_page()
        return
    if page == "register":
        render_register_page()
        return

    # Protected routes: require active authenticated session
    if not user:
        st.warning("Please sign in to access your BuildConnect portal.")
        render_login_page()
        return

    role = user["role"]
    route_table = {
        # Customer routes
        "customer_dashboard": ("customer", render_customer_dashboard),
        "customer_suppliers": ("customer", render_customer_suppliers),
        "customer_products": ("customer", render_customer_products),
        "customer_cart": ("customer", render_customer_cart),
        "customer_quotations": ("customer", render_customer_quotations),
        "customer_orders": ("customer", render_customer_orders),
        "customer_budget": ("customer", render_customer_budget),
        "customer_profile": ("customer", render_customer_profile),
        # Supplier routes
        "supplier_dashboard": ("supplier", render_supplier_dashboard),
        "supplier_products": ("supplier", render_supplier_products),
        "supplier_inventory": ("supplier", render_supplier_inventory),
        "supplier_quotations": ("supplier", render_supplier_quotations),
        "supplier_orders": ("supplier", render_supplier_orders),
        "supplier_analytics": ("supplier", render_supplier_analytics),
        # Delivery routes
        "delivery_dashboard": ("delivery_staff", render_delivery_dashboard),
        "delivery_assigned": ("delivery_staff", render_assigned_deliveries),
        # Admin routes
        "admin_dashboard": ("admin", render_admin_dashboard),
        "admin_users": ("admin", render_admin_users),
        "admin_suppliers": ("admin", render_admin_suppliers),
        "admin_categories": ("admin", render_admin_categories),
        "admin_orders": ("admin", render_admin_orders),
        "admin_subscriptions": ("admin", render_admin_subscriptions),
        "admin_reports": ("admin", render_admin_reports),
    }

    route = route_table.get(page)
    if not route:
        navigate_to(default_page_for_role(role))
        return

    required_role, handler = route
    if role != required_role:
        st.error(f"Access denied: your account role ({role}) cannot open this page.")
        navigate_to(default_page_for_role(role))
        return

    try:
        handler(user)
    except PermissionError as exc:
        st.error(f"Authorization Error: {exc}")
    except Exception as exc:
        st.error(f"An error occurred: {exc}")


if __name__ == "__main__":
    main()

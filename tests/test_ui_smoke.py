"""Frontend UI render smoke tests executing all 26 public and role-protected views against test_db."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date
import pandas as pd

from backend.admin_service import create_delivery_staff_account, review_supplier_verification
from backend.auth_service import login_user, register_customer, register_supplier
from backend.customer_service import add_address, add_to_cart
from backend.product_service import create_product


class _DummyCtx:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def __getattr__(self, name):
        return _noop_widget


def _noop_widget(*args, **kwargs):
    if "value" in kwargs:
        return kwargs["value"]
    if args and isinstance(args[0], str) and len(args) > 1 and isinstance(args[1], (list, tuple)) and args[1]:
        return args[1][0]
    return ""


def _install_st_stub(monkeypatch, st_mod, session_state: dict):
    monkeypatch.setattr(st_mod, "session_state", session_state, raising=False)
    for fn in (
        "markdown", "write", "caption", "info", "success", "warning", "error",
        "subheader", "header", "title", "divider", "image", "dataframe",
        "plotly_chart", "download_button", "metric", "text",
    ):
        monkeypatch.setattr(st_mod, fn, lambda *a, **kw: None, raising=False)

    monkeypatch.setattr(st_mod, "button", lambda *a, **kw: False, raising=False)
    monkeypatch.setattr(st_mod, "form_submit_button", lambda *a, **kw: False, raising=False)
    monkeypatch.setattr(st_mod, "checkbox", lambda *a, **kw: kwargs_val(kw, False), raising=False)
    monkeypatch.setattr(st_mod, "text_input", lambda *a, **kw: kw.get("value", ""), raising=False)
    monkeypatch.setattr(st_mod, "text_area", lambda *a, **kw: kw.get("value", ""), raising=False)
    monkeypatch.setattr(st_mod, "number_input", lambda *a, **kw: kw.get("value", kw.get("min_value", 1.0)), raising=False)
    monkeypatch.setattr(st_mod, "slider", lambda *a, **kw: kw.get("value", kw.get("min_value", 1)), raising=False)
    monkeypatch.setattr(st_mod, "date_input", lambda *a, **kw: kw.get("value", date.today()), raising=False)
    monkeypatch.setattr(st_mod, "file_uploader", lambda *a, **kw: None, raising=False)
    monkeypatch.setattr(st_mod, "multiselect", lambda label, opts, **kw: kw.get("default", []), raising=False)
    monkeypatch.setattr(st_mod, "pills", lambda label, opts, **kw: kw.get("default", list(opts)[0] if opts else None), raising=False)
    monkeypatch.setattr(st_mod, "segmented_control", lambda label, opts, **kw: kw.get("default", list(opts)[0] if opts else None), raising=False)
    monkeypatch.setattr(st_mod, "radio", lambda label, opts, **kw: list(opts)[0] if opts else None, raising=False)
    monkeypatch.setattr(st_mod, "data_editor", lambda df, **kw: df if isinstance(df, pd.DataFrame) else pd.DataFrame(df), raising=False)

    def _selectbox(label, options, index=0, **kw):
        opts = list(options)
        if not opts:
            return None
        return opts[min(index, len(opts) - 1)]

    monkeypatch.setattr(st_mod, "selectbox", _selectbox, raising=False)
    monkeypatch.setattr(st_mod, "columns", lambda spec, **kw: [_DummyCtx() for _ in range(spec if isinstance(spec, int) else len(spec))], raising=False)
    monkeypatch.setattr(st_mod, "tabs", lambda labels, **kw: [_DummyCtx() for _ in labels], raising=False)
    monkeypatch.setattr(st_mod, "expander", lambda *a, **kw: _DummyCtx(), raising=False)
    monkeypatch.setattr(st_mod, "container", lambda *a, **kw: _DummyCtx(), raising=False)
    monkeypatch.setattr(st_mod, "form", lambda *a, **kw: _DummyCtx(), raising=False)
    monkeypatch.setattr(st_mod, "sidebar", _DummyCtx(), raising=False)
    monkeypatch.setattr(st_mod, "rerun", lambda: None, raising=False)


def kwargs_val(kw, default):
    return kw.get("value", default)


def test_all_frontend_views_execute_cleanly(test_db, monkeypatch):
    import streamlit as st
    from frontend.home import render_home_page
    from frontend.login import render_login_page
    from frontend.register import render_register_page
    from frontend.customer.dashboard import render_customer_dashboard
    from frontend.customer.suppliers import render_customer_suppliers
    from frontend.customer.products import render_customer_products
    from frontend.customer.cart import render_customer_cart
    from frontend.customer.quotations import render_customer_quotations
    from frontend.customer.orders import render_customer_orders
    from frontend.customer.budget import render_customer_budget
    from frontend.customer.profile import render_customer_profile
    from frontend.supplier.dashboard import render_supplier_dashboard
    from frontend.supplier.products import render_supplier_products
    from frontend.supplier.inventory import render_supplier_inventory
    from frontend.supplier.quotations import render_supplier_quotations
    from frontend.supplier.orders import render_supplier_orders
    from frontend.supplier.analytics import render_supplier_analytics
    from frontend.delivery.dashboard import render_delivery_dashboard
    from frontend.delivery.assigned_orders import render_assigned_deliveries
    from frontend.admin.dashboard import render_admin_dashboard
    from frontend.admin.users import render_admin_users
    from frontend.admin.suppliers import render_admin_suppliers
    from frontend.admin.categories import render_admin_categories
    from frontend.admin.orders import render_admin_orders
    from frontend.admin.subscriptions import render_admin_subscriptions
    from frontend.admin.reports import render_admin_reports

    admin = login_user("admin@buildconnect.in", "Admin@1234")
    register_supplier(
        "Sup UI", "uisup@example.com", "9848900001", "Strong@123", "Strong@123",
        "Deccan UI Mart", "Plot 1", "Jeedimetla", "Hyderabad", "Telangana", "500055"
    )
    sup = login_user("uisup@example.com", "Strong@123")
    review_supplier_verification(admin, sup["supplier_id"], "approved")
    sup = login_user("uisup@example.com", "Strong@123")
    pid = create_product(sup, 1, "UltraTech OPC 53", "UltraTech", "OPC 53", "IS", "Desc", "Bag (50 kg)", 395, 28, 10, 50, 5, 100)

    register_customer("Cust UI", "uicust@example.com", "9848900002", "Strong@123", "Strong@123")
    cust = login_user("uicust@example.com", "Strong@123")
    add_address(cust, "Site", "Cust UI", "9848900002", "Plot 5", "", "Kukatpally", "Hyderabad", "Telangana", "500072")
    add_to_cart(cust, pid, 20)

    create_delivery_staff_account(admin, "Driver UI", "uidrv@example.com", "9848900003", "Strong@123", "Tipper", "TS08UI1111", "Hyderabad", sup["supplier_id"])
    drv = login_user("uidrv@example.com", "Strong@123")

    state = {}
    _install_st_stub(monkeypatch, st, state)

    # Public
    render_home_page()
    render_login_page()
    render_register_page()

    # Customer
    state["user"] = cust
    for fn in (
        render_customer_dashboard,
        render_customer_suppliers,
        render_customer_products,
        render_customer_cart,
        render_customer_quotations,
        render_customer_orders,
        render_customer_budget,
        render_customer_profile,
    ):
        fn(cust)

    # Supplier
    state["user"] = sup
    for fn in (
        render_supplier_dashboard,
        render_supplier_products,
        render_supplier_inventory,
        render_supplier_quotations,
        render_supplier_orders,
        render_supplier_analytics,
    ):
        fn(sup)

    # Delivery Staff
    state["user"] = drv
    render_delivery_dashboard(drv)
    render_assigned_deliveries(drv)

    # Admin
    state["user"] = admin
    for fn in (
        render_admin_dashboard,
        render_admin_users,
        render_admin_suppliers,
        render_admin_categories,
        render_admin_orders,
        render_admin_subscriptions,
        render_admin_reports,
    ):
        fn(admin)


def test_login_page_redirects_outside_form(test_db, monkeypatch):
    import streamlit as st
    from frontend.login import render_login_page

    register_customer("Login Redirect", "redir@example.com", "9848912345", "Strong@123", "Strong@123")
    state = {"current_page": "login"}
    reran = {"called": False}
    _install_st_stub(monkeypatch, st, state)

    inputs = iter(["+91 9848912345", "Strong@123", "", "", "", ""])
    monkeypatch.setattr(st, "text_input", lambda *a, **kw: next(inputs, ""))
    monkeypatch.setattr(st, "form_submit_button", lambda label, *a, **kw: label == "Sign In")
    monkeypatch.setattr(st, "rerun", lambda: reran.__setitem__("called", True))

    render_login_page()
    assert state.get("user") is not None
    assert state["user"]["role"] == "customer"
    assert state["current_page"] == "customer_dashboard"
    assert reran["called"] is True


def test_home_category_view_button_persists_selection(test_db, monkeypatch):
    import streamlit as st
    from frontend.home import render_home_page

    state = {"home_quick_pills": "All Materials", "home_selected_cat_id": None}
    _install_st_stub(monkeypatch, st, state)
    # Simulate clicking View on category_id=1 ("Cement")
    monkeypatch.setattr(st, "button", lambda label, key=None, *a, **kw: key == "home_cat_1")

    render_home_page()
    assert state["home_selected_cat_id"] == 1
    assert state["_pending_home_pill"] == "Cement"
    # home_quick_pills must NOT be mutated after st.pills runs in the same pass
    assert state["home_quick_pills"] == "All Materials"

    # On rerun, pending pill syncs BEFORE st.pills runs and selection persists
    monkeypatch.setattr(st, "button", lambda *a, **kw: False)
    render_home_page()
    assert state["home_selected_cat_id"] == 1
    assert state["home_quick_pills"] == "Cement"
    assert "_pending_home_pill" not in state

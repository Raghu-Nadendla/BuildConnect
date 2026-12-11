"""Role-based access control (RBAC) and record-level ownership enforcement tests."""

from __future__ import annotations

import pytest

from backend.admin_service import create_delivery_staff_account, review_supplier_verification
from backend.auth_service import login_user, register_customer, register_supplier
from backend.customer_service import add_address, add_to_cart
from backend.delivery_service import list_assigned_deliveries, update_delivery_status
from backend.order_service import get_order_details, place_orders_from_cart, supplier_assign_delivery
from backend.product_service import create_product, toggle_product_active


def test_rbac_and_record_ownership_enforcement(test_db):
    admin = login_user("admin@buildconnect.in", "Admin@1234")

    register_supplier("S1", "ps1@example.com", "9848666661", "Strong@123", "Strong@123", "S1 Mart", "A1", "Area", "Hyderabad", "Telangana", "500001")
    register_supplier("S2", "ps2@example.com", "9848666662", "Strong@123", "Strong@123", "S2 Mart", "A2", "Area", "Hyderabad", "Telangana", "500002")
    s1 = login_user("ps1@example.com", "Strong@123")
    s2 = login_user("ps2@example.com", "Strong@123")
    review_supplier_verification(admin, s1["supplier_id"], "approved")
    review_supplier_verification(admin, s2["supplier_id"], "approved")
    s1 = login_user("ps1@example.com", "Strong@123")
    s2 = login_user("ps2@example.com", "Strong@123")

    pid1 = create_product(s1, 1, "S1 Cement", "ACC", "OPC 53", "IS", "Desc", "Bag", 380, 28, 5, 50, 5, 100)

    register_customer("C1", "pc1@example.com", "9848777771", "Strong@123", "Strong@123")
    register_customer("C2", "pc2@example.com", "9848777772", "Strong@123", "Strong@123")
    c1 = login_user("pc1@example.com", "Strong@123")
    c2 = login_user("pc2@example.com", "Strong@123")

    # Customer cannot approve suppliers or create delivery staff or create products
    with pytest.raises(PermissionError):
        review_supplier_verification(c1, s1["supplier_id"], "approved")
    with pytest.raises(PermissionError):
        create_delivery_staff_account(c1, "Rogue Driver", "rogue@example.com", "9848999999", "Strong@123", "Truck", "TS01AA1111", "Hyderabad")
    with pytest.raises(PermissionError):
        create_product(c1, 1, "Fake", "B", "G", "S", "D", "Bag", 100, 18, 1, 10, 5, 10)

    # Supplier 2 cannot deactivate Supplier 1's product
    with pytest.raises(PermissionError):
        toggle_product_active(s2, pid1, False)

    # Customer 1 places an order; Customer 2 and Supplier 2 cannot inspect it
    addr1 = add_address(c1, "Site", "C1", "9848777771", "Line 1", "", "Area", "Hyderabad", "Telangana", "500001")
    add_to_cart(c1, pid1, 10)
    oid = place_orders_from_cart(c1, addr1, "2026-12-20", "09:00 AM - 12:00 PM", "Cash on Delivery", idempotency_key="perm-1")[0]

    with pytest.raises(PermissionError):
        get_order_details(c2, oid)
    with pytest.raises(PermissionError):
        get_order_details(s2, oid)

    # Delivery staff isolation: Driver 2 cannot see or update Driver 1's assigned delivery
    ds1_id = create_delivery_staff_account(admin, "Driver 1", "d1@example.com", "9848888881", "Strong@123", "Truck", "TS01D1111", "Hyderabad", s1["supplier_id"])
    create_delivery_staff_account(admin, "Driver 2", "d2@example.com", "9848888882", "Strong@123", "Truck", "TS01D2222", "Hyderabad", s1["supplier_id"])
    d1 = login_user("d1@example.com", "Strong@123")
    d2 = login_user("d2@example.com", "Strong@123")

    supplier_assign_delivery(s1, oid, ds1_id)
    d1_deliveries = list_assigned_deliveries(d1)
    d2_deliveries = list_assigned_deliveries(d2)
    assert len(d1_deliveries) == 1
    assert len(d2_deliveries) == 0

    with pytest.raises(PermissionError):
        update_delivery_status(d2, d1_deliveries[0]["delivery_id"], "Delivered", "Unauthorized attempt")

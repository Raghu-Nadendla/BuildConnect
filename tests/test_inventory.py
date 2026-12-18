"""Inventory reservation, simultaneous competing order prevention, and cancellation restoration tests."""

from __future__ import annotations

import pytest

from backend.admin_service import review_supplier_verification
from backend.auth_service import login_user, register_customer, register_supplier
from backend.inventory_service import adjust_stock, get_supplier_inventory
from backend.order_service import place_orders_from_cart, supplier_update_order_status
from backend.customer_service import add_address, add_to_cart
from backend.product_service import create_product


def test_inventory_reservation_competing_order_and_cancellation_restore(test_db):
    admin = login_user("admin@buildconnect.in", "Admin@1234")
    register_supplier(
        "Steel Hub", "invsup@example.com", "9848444444", "Strong@123", "Strong@123",
        "Krishna Steel", "Yard 1", "Bhavanipuram", "Vijayawada", "Andhra Pradesh", "520012"
    )
    sup = login_user("invsup@example.com", "Strong@123")
    review_supplier_verification(admin, sup["supplier_id"], "approved")
    sup = login_user("invsup@example.com", "Strong@123")

    pid = create_product(sup, 4, "Vizag TMT", "Vizag", "Fe 500D", "IS 1786", "TMT", "Ton", 62000, 18, 1, 5, 4, 10)

    # Cannot adjust stock below zero
    with pytest.raises(ValueError, match="negative"):
        adjust_stock(sup, pid, -15, "manual_adjustment")

    register_customer("Cust A", "ca@example.com", "9848555551", "Strong@123", "Strong@123")
    register_customer("Cust B", "cb@example.com", "9848555552", "Strong@123", "Strong@123")
    ca = login_user("ca@example.com", "Strong@123")
    cb = login_user("cb@example.com", "Strong@123")

    addr_a = add_address(ca, "Site A", "Cust A", "9848555551", "Line 1", "", "Area", "Vijayawada", "Andhra Pradesh", "520012")
    addr_b = add_address(cb, "Site B", "Cust B", "9848555552", "Line 2", "", "Area", "Vijayawada", "Andhra Pradesh", "520012")

    # Both customers add 7 tons while 10 tons are available
    add_to_cart(ca, pid, 7)
    add_to_cart(cb, pid, 7)

    # Customer A places order first -> succeeds, 3 tons left available, 7 reserved
    order_ids_a = place_orders_from_cart(ca, addr_a, "2026-12-18", "09:00 AM - 12:00 PM", "Cash on Delivery", idempotency_key="ord-a")
    inv_mid = get_supplier_inventory(sup)[0]
    assert float(inv_mid["available_qty"]) == 3.0
    assert float(inv_mid["reserved_qty"]) == 7.0

    # Customer B tries to place competing order for 7 tons -> rejected atomically!
    with pytest.raises(ValueError, match="Insufficient stock"):
        place_orders_from_cart(cb, addr_b, "2026-12-18", "09:00 AM - 12:00 PM", "Cash on Delivery", idempotency_key="ord-b")

    # Cancel Customer A's order -> stock restored back to 10 available, 0 reserved
    supplier_update_order_status(sup, order_ids_a[0], "cancelled", "Customer requested cancel")
    inv_after = get_supplier_inventory(sup)[0]
    assert float(inv_after["available_qty"]) == 10.0
    assert float(inv_after["reserved_qty"]) == 0.0

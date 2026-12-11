"""Order placement, bulk cart calculation, delivery updates, reviews, and PDF invoice tests."""

from __future__ import annotations

from backend.admin_service import create_delivery_staff_account, review_supplier_verification
from backend.auth_service import login_user, register_customer, register_supplier
from backend.customer_service import add_address, add_to_cart, get_cart
from backend.delivery_service import list_assigned_deliveries, update_delivery_status
from backend.messaging_service import get_thread, send_message
from backend.order_service import (
    confirm_customer_delivery,
    place_orders_from_cart,
    supplier_assign_delivery,
    supplier_update_order_status,
)
from backend.payment_service import get_invoice_bundle
from backend.product_service import create_product, list_public_products
from backend.review_service import submit_review
from utils.invoice_generator import generate_invoice_pdf
from utils.security import generate_idempotency_key


def _setup_marketplace(test_db):
    admin = login_user("admin@buildconnect.in", "Admin@1234")
    register_supplier(
        "Srinivas",
        "sup1@example.com",
        "9848000010",
        "Strong@123",
        "Strong@123",
        "Deccan Mart",
        "Plot 1",
        "Jeedimetla",
        "Hyderabad",
        "Telangana",
        "500055",
        base_delivery_charge=500.0,
        min_order_amount=1000.0,
    )
    sup = login_user("sup1@example.com", "Strong@123")
    review_supplier_verification(admin, sup["supplier_id"], "approved", "Verified")
    sup = login_user("sup1@example.com", "Strong@123")

    pid = create_product(
        user=sup,
        category_id=1,
        name="UltraTech OPC 53",
        brand="UltraTech",
        grade="OPC 53",
        specifications="IS 269",
        description="50 kg bag",
        unit="Bag (50 kg)",
        unit_price=400.0,
        gst_percent=28.0,
        min_order_qty=10,
        bulk_min_qty=100,
        bulk_discount_percent=10.0,
        initial_stock=250,
    )

    register_customer("Karthik", "cust1@example.com", "9848000020", "Strong@123", "Strong@123")
    cust = login_user("cust1@example.com", "Strong@123")
    addr_id = add_address(
        cust, "Site A", "Karthik", "9848000020", "Plot 42", "", "Kukatpally", "Hyderabad", "Telangana", "500072", is_default=True
    )

    ds_id = create_delivery_staff_account(
        admin, "Ramesh Driver", "driver1@example.com", "9848000030", "Strong@123", "Tipper", "TS08UB1234", "Hyderabad", sup["supplier_id"]
    )
    driver = login_user("driver1@example.com", "Strong@123")
    return admin, sup, cust, driver, pid, addr_id, ds_id


def test_bulk_cart_order_delivery_invoice_review_and_messaging(test_db):
    admin, sup, cust, driver, pid, addr_id, ds_id = _setup_marketplace(test_db)

    # Material search works
    found = list_public_products(search="UltraTech", city="Hyderabad")
    assert len(found) == 1

    # Add 100 bags -> triggers 10% bulk discount
    add_to_cart(cust, pid, 100)
    cart = get_cart(cust)
    # 100 * 400 = 40000; 10% disc = 4000; taxable = 36000; 28% GST = 10080; total = 46080 (free over 25000)
    assert float(cart["summary"]["subtotal"]) == 40000.0
    assert float(cart["summary"]["discount"]) == 4000.0
    assert float(cart["summary"]["gst"]) == 10080.0
    assert float(cart["summary"]["grand_total"]) == 46080.0

    # Place order with idempotency key (repeating same key returns same order without double deduction)
    idem = generate_idempotency_key()
    order_ids_1 = place_orders_from_cart(
        cust, addr_id, "2026-12-15", "09:00 AM - 12:00 PM", "Simulated UPI", "UPI-TEST-01", idempotency_key=idem
    )
    assert len(order_ids_1) == 1
    oid = order_ids_1[0]

    # Supplier confirms and assigns delivery
    supplier_update_order_status(sup, oid, "confirmed", "Confirmed")
    supplier_assign_delivery(sup, oid, ds_id, "Load carefully")

    assigned = list_assigned_deliveries(driver)
    assert len(assigned) == 1
    did = assigned[0]["delivery_id"]

    update_delivery_status(driver, did, "In Transit", "On ORR")
    update_delivery_status(driver, did, "Delivered", "Signed by engineer")
    confirm_customer_delivery(cust, oid)

    # Invoice PDF generation
    bundle = get_invoice_bundle(cust, oid)
    pdf_bytes = generate_invoice_pdf(bundle["invoice"], bundle["order"], bundle["items"], bundle["payment"])
    assert pdf_bytes.startswith(b"%PDF")

    # Verified review updates supplier rating
    submit_review(cust, oid, 5, 5, 4, "Fast delivery and genuine cement.")
    prods_after = list_public_products(supplier_id=sup["supplier_id"])
    assert float(prods_after[0]["rating_avg"]) == 5.0

    # Messaging
    send_message(cust, sup["user_id"], "Thanks for the timely delivery!", subject="Order feedback", context_type="order", context_id=oid)
    thread = get_thread(sup, cust["user_id"])
    assert len(thread) == 1
    assert "timely delivery" in thread[0]["body"]

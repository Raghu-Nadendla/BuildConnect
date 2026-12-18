"""Bulk RFQ creation, supplier quoting, comparison, and conversion to order tests."""

from __future__ import annotations

from backend.admin_service import review_supplier_verification
from backend.auth_service import login_user, register_customer, register_supplier
from backend.order_service import get_order_details
from backend.product_service import create_product
from backend.quotation_service import (
    convert_quotation_to_order,
    create_quotation_request,
    get_rfq_comparison,
    respond_to_quotation,
    submit_supplier_quotation,
)


def test_rfq_comparison_and_conversion_to_order(test_db):
    admin = login_user("admin@buildconnect.in", "Admin@1234")

    register_supplier(
        "Sup One", "qsup1@example.com", "9848111111", "Strong@123", "Strong@123",
        "Guntur Depot", "Lane 1", "Autonagar", "Guntur", "Andhra Pradesh", "522001"
    )
    register_supplier(
        "Sup Two", "qsup2@example.com", "9848222222", "Strong@123", "Strong@123",
        "Vijayawada Depot", "Lane 2", "Bhavanipuram", "Vijayawada", "Andhra Pradesh", "520012"
    )
    s1 = login_user("qsup1@example.com", "Strong@123")
    s2 = login_user("qsup2@example.com", "Strong@123")
    review_supplier_verification(admin, s1["supplier_id"], "approved")
    review_supplier_verification(admin, s2["supplier_id"], "approved")
    s1 = login_user("qsup1@example.com", "Strong@123")
    s2 = login_user("qsup2@example.com", "Strong@123")

    p1 = create_product(s1, 1, "Bharathi Cement", "Bharathi", "OPC 53", "IS", "Bag", "Bag (50 kg)", 390, 28, 10, 50, 5, 500)

    register_customer("Builder", "qcust@example.com", "9848333333", "Strong@123", "Strong@123")
    cust = login_user("qcust@example.com", "Strong@123")

    rfq_id = create_quotation_request(
        user=cust,
        title="Slab Cement Requirement",
        site_address="Plot 10, Brodipet",
        site_city="Guntur",
        site_area="Brodipet",
        site_pincode="522002",
        required_delivery_date="2026-12-20",
        notes="Need fresh bags",
        items=[{
            "category_id": 1,
            "material_name": "OPC 53 Cement",
            "preferred_brand": "Bharathi",
            "required_grade": "OPC 53",
            "unit": "Bag (50 kg)",
            "quantity": 100,
        }],
        supplier_ids=[s1["supplier_id"], s2["supplier_id"]],
    )

    comp_before = get_rfq_comparison(cust, rfq_id)
    rfq_item_id = comp_before["rfq_items"][0]["rfq_item_id"]

    q1_id = submit_supplier_quotation(
        s1, rfq_id,
        [{
            "rfq_item_id": rfq_item_id,
            "product_id": p1,
            "item_name": "Bharathi Cement",
            "brand": "Bharathi",
            "grade": "OPC 53",
            "unit": "Bag (50 kg)",
            "quantity": 100,
            "unit_price": 380,
            "discount_percent": 5,
            "gst_percent": 28,
        }],
        delivery_charge=0,
        valid_until="2026-12-25",
        estimated_delivery_date="2026-12-19",
    )
    q2_id = submit_supplier_quotation(
        s2, rfq_id,
        [{
            "rfq_item_id": rfq_item_id,
            "product_id": None,
            "item_name": "OPC 53 Cement",
            "brand": "UltraTech",
            "grade": "OPC 53",
            "unit": "Bag (50 kg)",
            "quantity": 100,
            "unit_price": 410,
            "discount_percent": 2,
            "gst_percent": 28,
        }],
        delivery_charge=800,
        valid_until="2026-12-25",
        estimated_delivery_date="2026-12-20",
    )

    comp_after = get_rfq_comparison(cust, rfq_id)
    assert len(comp_after["quotations"]) == 2
    # Sorted cheapest first
    assert comp_after["quotations"][0]["quotation_id"] == q1_id

    respond_to_quotation(cust, q1_id, "accept")
    respond_to_quotation(cust, q2_id, "reject")

    oid = convert_quotation_to_order(
        cust, q1_id, "Builder", "9848333333", "Plot 10, Brodipet", "Brodipet", "Guntur", "Andhra Pradesh",
        "522002", "2026-12-19", "09:00 AM - 12:00 PM", "Cash on Delivery", idempotency_key="conv-1"
    )
    details = get_order_details(cust, oid)
    assert details["order"]["quotation_id"] == q1_id
    assert float(details["items"][0]["quantity"]) == 100.0

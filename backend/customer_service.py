"""Customer profile, construction site addresses, cart, and complaints service."""

from __future__ import annotations

from decimal import Decimal
from typing import Dict, List, Optional

from database.connection import db_transaction, execute, fetch_all, fetch_one
from utils.helpers import calculate_line_pricing
from utils.security import check_ownership, require_role
from utils.validators import (
    validate_gstin,
    validate_indian_mobile,
    validate_non_empty,
    validate_pincode,
    validate_positive_decimal,
)


def get_customer_profile(user: dict) -> dict:
    require_role(user, {"customer"})
    row = fetch_one(
        """
        SELECT u.user_id, u.full_name, u.email, u.mobile, u.created_at,
               c.customer_id, c.company_or_project_name, c.default_state, c.default_city,
               c.default_area, c.default_pincode, c.latitude, c.longitude, c.gstin
        FROM users u
        JOIN customers c ON c.user_id = u.user_id
        WHERE u.user_id = %s
        """,
        (user["user_id"],),
    )
    if not row:
        raise ValueError("Customer profile not found.")
    return row


def update_customer_profile(
    user: dict,
    full_name: str,
    mobile: str,
    project_name: str,
    default_state: str,
    default_city: str,
    default_area: str,
    default_pincode: str,
    gstin: Optional[str] = None,
) -> None:
    require_role(user, {"customer"})
    clean_name = validate_non_empty(full_name, "Full name", 120)
    clean_mobile = validate_indian_mobile(mobile)
    clean_pin = validate_pincode(default_pincode) if (default_pincode or "").strip() else None
    clean_gstin = validate_gstin(gstin)

    dup = fetch_one("SELECT user_id FROM users WHERE mobile = %s AND user_id != %s", (clean_mobile, user["user_id"]))
    if dup:
        raise ValueError("Another account already uses this mobile number.")

    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                "UPDATE users SET full_name = %s, mobile = %s WHERE user_id = %s",
                (clean_name, clean_mobile, user["user_id"]),
            )
            cur.execute(
                """
                UPDATE customers
                SET company_or_project_name = %s, default_state = %s, default_city = %s,
                    default_area = %s, default_pincode = %s, gstin = %s
                WHERE user_id = %s
                """,
                (
                    (project_name or "").strip() or None,
                    (default_state or "").strip() or None,
                    (default_city or "").strip() or None,
                    (default_area or "").strip() or None,
                    clean_pin,
                    clean_gstin,
                    user["user_id"],
                ),
            )
        finally:
            cur.close()


def get_customer_dashboard_summary(user: dict) -> dict:
    require_role(user, {"customer"})
    cid = user["customer_id"]
    pending_quotes = fetch_one(
        """
        SELECT COUNT(*) AS cnt
        FROM quotations q
        JOIN quotation_requests r ON r.rfq_id = q.rfq_id
        WHERE r.customer_id = %s AND q.status = 'submitted'
        """,
        (cid,),
    )
    active_orders = fetch_one(
        "SELECT COUNT(*) AS cnt FROM orders WHERE customer_id = %s AND order_status IN ('pending','confirmed','preparing','dispatched','in_transit')",
        (cid,),
    )
    completed_orders = fetch_one(
        "SELECT COUNT(*) AS cnt FROM orders WHERE customer_id = %s AND order_status = 'delivered'",
        (cid,),
    )
    scheduled_deliveries = fetch_one(
        """
        SELECT COUNT(*) AS cnt
        FROM deliveries d
        JOIN orders o ON o.order_id = d.order_id
        WHERE o.customer_id = %s AND d.delivery_status IN ('Assigned','Picked Up','In Transit','Out for Delivery')
        """,
        (cid,),
    )
    total_spend = fetch_one(
        "SELECT COALESCE(SUM(total_amount), 0) AS amt FROM orders WHERE customer_id = %s AND order_status != 'cancelled'",
        (cid,),
    )
    return {
        "pending_quotations": int(pending_quotes["cnt"]) if pending_quotes else 0,
        "active_orders": int(active_orders["cnt"]) if active_orders else 0,
        "completed_orders": int(completed_orders["cnt"]) if completed_orders else 0,
        "scheduled_deliveries": int(scheduled_deliveries["cnt"]) if scheduled_deliveries else 0,
        "total_spend": float(total_spend["amt"]) if total_spend else 0.0,
    }


def list_addresses(user: dict) -> List[dict]:
    require_role(user, {"customer"})
    return fetch_all(
        """
        SELECT * FROM addresses
        WHERE user_id = %s
        ORDER BY is_default DESC, address_id DESC
        """,
        (user["user_id"],),
    )


def add_address(
    user: dict,
    label: str,
    recipient_name: str,
    contact_phone: str,
    address_line1: str,
    address_line2: str,
    area: str,
    city: str,
    state: str,
    pincode: str,
    landmark: str = "",
    is_default: bool = False,
) -> int:
    require_role(user, {"customer"})
    c_label = validate_non_empty(label, "Address label", 80)
    c_recip = validate_non_empty(recipient_name, "Recipient name", 120)
    c_phone = validate_indian_mobile(contact_phone)
    c_addr1 = validate_non_empty(address_line1, "Address line 1", 255)
    c_area = validate_non_empty(area, "Area", 120)
    c_city = validate_non_empty(city, "City", 80)
    c_state = validate_non_empty(state, "State", 80)
    c_pin = validate_pincode(pincode)

    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            if is_default:
                cur.execute("UPDATE addresses SET is_default = 0 WHERE user_id = %s", (user["user_id"],))
            cur.execute(
                """
                INSERT INTO addresses
                (user_id, label, recipient_name, contact_phone, address_line1, address_line2,
                 area, city, state, pincode, landmark, is_default)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    user["user_id"],
                    c_label,
                    c_recip,
                    c_phone,
                    c_addr1,
                    (address_line2 or "").strip() or None,
                    c_area,
                    c_city,
                    c_state,
                    c_pin,
                    (landmark or "").strip() or None,
                    1 if is_default else 0,
                ),
            )
            return cur.lastrowid
        finally:
            cur.close()


def delete_address(user: dict, address_id: int) -> None:
    require_role(user, {"customer"})
    row = fetch_one("SELECT user_id FROM addresses WHERE address_id = %s", (address_id,))
    if not row:
        raise ValueError("Address not found.")
    check_ownership(row["user_id"], user["user_id"], "Cannot delete another user's address.")
    execute("DELETE FROM addresses WHERE address_id = %s", (address_id,))


def _ensure_cart(customer_id: int) -> dict:
    cart = fetch_one("SELECT * FROM carts WHERE customer_id = %s", (customer_id,))
    if cart:
        return cart
    cart_id, _ = execute("INSERT INTO carts (customer_id) VALUES (%s)", (customer_id,))
    return {"cart_id": cart_id, "customer_id": customer_id, "site_address_id": None, "special_instructions": None}


def get_cart(user: dict) -> dict:
    require_role(user, {"customer"})
    cart = _ensure_cart(user["customer_id"])
    rows = fetch_all(
        """
        SELECT ci.cart_item_id, ci.quantity, ci.product_id,
               p.name, p.brand, p.grade, p.unit, p.unit_price, p.gst_percent,
               p.min_order_qty, p.bulk_min_qty, p.bulk_discount_percent,
               p.image_path, p.image_data,
               s.supplier_id, s.business_name AS supplier_name, s.city AS supplier_city,
               s.base_delivery_charge, s.free_delivery_threshold, s.min_order_amount,
               s.delivery_available,
               COALESCE(i.available_qty, 0) AS available_qty
        FROM cart_items ci
        JOIN products p ON p.product_id = ci.product_id
        JOIN suppliers s ON s.supplier_id = p.supplier_id
        LEFT JOIN inventory i ON i.product_id = p.product_id
        WHERE ci.cart_id = %s AND p.is_active = 1
        ORDER BY s.business_name ASC, ci.cart_item_id ASC
        """,
        (cart["cart_id"],),
    )

    items = []
    supplier_groups: Dict[int, dict] = {}
    total_subtotal = Decimal("0.00")
    total_discount = Decimal("0.00")
    total_gst = Decimal("0.00")

    for r in rows:
        calc = calculate_line_pricing(
            r["unit_price"],
            r["quantity"],
            r["bulk_min_qty"],
            r["bulk_discount_percent"],
            r["gst_percent"],
        )
        enriched = {
            **r,
            "line_subtotal": calc["subtotal"],
            "applied_discount_percent": calc["discount_percent"],
            "line_discount": calc["discount"],
            "line_taxable": calc["taxable"],
            "line_gst": calc["gst"],
            "line_total": calc["total"],
        }
        items.append(enriched)
        total_subtotal += calc["subtotal"]
        total_discount += calc["discount"]
        total_gst += calc["gst"]

        sid = int(r["supplier_id"])
        if sid not in supplier_groups:
            supplier_groups[sid] = {
                "supplier_id": sid,
                "supplier_name": r["supplier_name"],
                "taxable_sum": Decimal("0.00"),
                "total_before_delivery": Decimal("0.00"),
                "base_delivery_charge": Decimal(str(r["base_delivery_charge"] or 0)),
                "free_delivery_threshold": Decimal(str(r["free_delivery_threshold"] or 0)),
                "min_order_amount": Decimal(str(r["min_order_amount"] or 0)),
                "delivery_available": bool(r["delivery_available"]),
                "items": [],
            }
        supplier_groups[sid]["taxable_sum"] += calc["taxable"]
        supplier_groups[sid]["total_before_delivery"] += calc["total"]
        supplier_groups[sid]["items"].append(enriched)

    total_delivery = Decimal("0.00")
    for grp in supplier_groups.values():
        if not grp["delivery_available"]:
            grp["delivery_charge"] = Decimal("0.00")
        elif grp["free_delivery_threshold"] > 0 and grp["total_before_delivery"] >= grp["free_delivery_threshold"]:
            grp["delivery_charge"] = Decimal("0.00")
        else:
            grp["delivery_charge"] = grp["base_delivery_charge"]
        total_delivery += grp["delivery_charge"]

    grand_total = total_subtotal - total_discount + total_gst + total_delivery
    return {
        "cart": cart,
        "items": items,
        "supplier_groups": list(supplier_groups.values()),
        "summary": {
            "item_count": len(items),
            "subtotal": total_subtotal,
            "discount": total_discount,
            "gst": total_gst,
            "delivery_charge": total_delivery,
            "grand_total": grand_total,
        },
    }


def add_to_cart(user: dict, product_id: int, quantity) -> None:
    require_role(user, {"customer"})
    qty = validate_positive_decimal(quantity, "Quantity", 0.0)
    prod = fetch_one(
        """
        SELECT p.product_id, p.name, p.min_order_qty, p.is_active,
               s.verification_status, COALESCE(i.available_qty, 0) AS available_qty
        FROM products p
        JOIN suppliers s ON s.supplier_id = p.supplier_id
        LEFT JOIN inventory i ON i.product_id = p.product_id
        WHERE p.product_id = %s
        """,
        (product_id,),
    )
    if not prod or not prod["is_active"] or prod["verification_status"] != "approved":
        raise ValueError("This material is currently unavailable for ordering.")

    cart = _ensure_cart(user["customer_id"])
    existing = fetch_one(
        "SELECT cart_item_id, quantity FROM cart_items WHERE cart_id = %s AND product_id = %s",
        (cart["cart_id"], product_id),
    )
    new_qty = qty + (Decimal(str(existing["quantity"])) if existing else Decimal("0"))
    if new_qty < Decimal(str(prod["min_order_qty"])):
        raise ValueError(f"Minimum order quantity for {prod['name']} is {prod['min_order_qty']}.")
    if new_qty > Decimal(str(prod["available_qty"])):
        raise ValueError(f"Only {prod['available_qty']} units available in stock for {prod['name']}.")

    if existing:
        execute("UPDATE cart_items SET quantity = %s WHERE cart_item_id = %s", (str(new_qty), existing["cart_item_id"]))
    else:
        execute(
            "INSERT INTO cart_items (cart_id, product_id, quantity) VALUES (%s, %s, %s)",
            (cart["cart_id"], product_id, str(new_qty)),
        )


def update_cart_item(user: dict, cart_item_id: int, quantity) -> None:
    require_role(user, {"customer"})
    qty = validate_positive_decimal(quantity, "Quantity", 0.0)
    row = fetch_one(
        """
        SELECT ci.cart_item_id, c.customer_id, p.name, p.min_order_qty, COALESCE(i.available_qty, 0) AS available_qty
        FROM cart_items ci
        JOIN carts c ON c.cart_id = ci.cart_id
        JOIN products p ON p.product_id = ci.product_id
        LEFT JOIN inventory i ON i.product_id = p.product_id
        WHERE ci.cart_item_id = %s
        """,
        (cart_item_id,),
    )
    if not row:
        raise ValueError("Cart item not found.")
    check_ownership(row["customer_id"], user["customer_id"], "Unauthorized cart access.")
    if qty < Decimal(str(row["min_order_qty"])):
        raise ValueError(f"Minimum order quantity for {row['name']} is {row['min_order_qty']}.")
    if qty > Decimal(str(row["available_qty"])):
        raise ValueError(f"Only {row['available_qty']} units available in stock.")
    execute("UPDATE cart_items SET quantity = %s WHERE cart_item_id = %s", (str(qty), cart_item_id))


def remove_cart_item(user: dict, cart_item_id: int) -> None:
    require_role(user, {"customer"})
    row = fetch_one(
        """
        SELECT ci.cart_item_id, c.customer_id
        FROM cart_items ci
        JOIN carts c ON c.cart_id = ci.cart_id
        WHERE ci.cart_item_id = %s
        """,
        (cart_item_id,),
    )
    if not row:
        raise ValueError("Cart item not found.")
    check_ownership(row["customer_id"], user["customer_id"], "Unauthorized cart access.")
    execute("DELETE FROM cart_items WHERE cart_item_id = %s", (cart_item_id,))


def save_cart_metadata(user: dict, site_address_id: Optional[int], special_instructions: str) -> None:
    require_role(user, {"customer"})
    cart = _ensure_cart(user["customer_id"])
    if site_address_id:
        addr = fetch_one("SELECT user_id FROM addresses WHERE address_id = %s", (site_address_id,))
        if not addr:
            raise ValueError("Selected address not found.")
        check_ownership(addr["user_id"], user["user_id"], "Invalid site address selected.")
    execute(
        "UPDATE carts SET site_address_id = %s, special_instructions = %s WHERE cart_id = %s",
        (site_address_id, (special_instructions or "").strip() or None, cart["cart_id"]),
    )


def clear_cart(user: dict) -> None:
    require_role(user, {"customer"})
    cart = _ensure_cart(user["customer_id"])
    execute("DELETE FROM cart_items WHERE cart_id = %s", (cart["cart_id"],))


def create_complaint(
    user: dict,
    subject: str,
    description: str,
    order_id: Optional[int] = None,
    supplier_id: Optional[int] = None,
) -> int:
    require_role(user, {"customer", "supplier"})
    c_subj = validate_non_empty(subject, "Subject", 180)
    c_desc = validate_non_empty(description, "Description", 2000)
    cid, _ = execute(
        """
        INSERT INTO complaints (user_id, order_id, supplier_id, subject, description, status)
        VALUES (%s, %s, %s, %s, %s, 'open')
        """,
        (user["user_id"], order_id, supplier_id, c_subj, c_desc),
    )
    return cid


def list_my_complaints(user: dict) -> List[dict]:
    require_role(user, {"customer", "supplier"})
    return fetch_all(
        """
        SELECT cp.*, o.order_number, s.business_name AS supplier_name
        FROM complaints cp
        LEFT JOIN orders o ON o.order_id = cp.order_id
        LEFT JOIN suppliers s ON s.supplier_id = cp.supplier_id
        WHERE cp.user_id = %s
        ORDER BY cp.created_at DESC
        """,
        (user["user_id"],),
    )

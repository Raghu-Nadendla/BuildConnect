"""Delivery staff assignment lookup and status update service."""

from __future__ import annotations

from typing import List, Optional

from backend.inventory_service import deduct_reserved_stock_tx
from backend.notification_service import create_notification
from database.connection import db_transaction, fetch_all, fetch_one
from utils.security import check_ownership, require_role

ALLOWED_DELIVERY_STATUSES = [
    "Assigned",
    "Picked Up",
    "In Transit",
    "Out for Delivery",
    "Delivered",
    "Delivery Failed",
]


def list_available_delivery_staff(supplier_id: Optional[int] = None) -> List[dict]:
    sql = """
        SELECT ds.delivery_staff_id, ds.user_id, ds.supplier_id, ds.vehicle_type,
               ds.vehicle_number, ds.service_city, ds.is_available,
               u.full_name, u.mobile
        FROM delivery_staff ds
        JOIN users u ON u.user_id = ds.user_id
        WHERE u.is_active = 1 AND ds.is_available = 1
    """
    params: list = []
    if supplier_id is not None:
        sql += " ORDER BY (CASE WHEN ds.supplier_id = %s THEN 0 WHEN ds.supplier_id IS NULL THEN 1 ELSE 2 END), u.full_name ASC"
        params.append(int(supplier_id))
    else:
        sql += " ORDER BY (ds.supplier_id IS NOT NULL) DESC, u.full_name ASC"
    return fetch_all(sql, params)


def list_assigned_deliveries(user: dict, status_filter: Optional[str] = None) -> List[dict]:
    require_role(user, {"delivery_staff"})
    staff_id = user.get("delivery_staff_id")
    if not staff_id:
        return []
    sql = """
        SELECT d.*, o.order_number, o.total_amount, o.order_status, o.payment_status,
               o.site_recipient_name, o.site_contact_phone, o.site_address, o.site_area,
               o.site_city, o.site_state, o.site_pincode, o.special_instructions,
               s.business_name AS supplier_name, s.address_line AS supplier_address, s.city AS supplier_city
        FROM deliveries d
        JOIN orders o ON o.order_id = d.order_id
        JOIN suppliers s ON s.supplier_id = o.supplier_id
        WHERE d.delivery_staff_id = %s
    """
    params: list = [staff_id]
    if status_filter and status_filter != "All":
        sql += " AND d.delivery_status = %s"
        params.append(status_filter)
    sql += " ORDER BY d.scheduled_date ASC, d.delivery_id DESC"
    rows = fetch_all(sql, params)
    if rows:
        order_ids = [int(r["order_id"]) for r in rows]
        placeholders = ",".join(["%s"] * len(order_ids))
        all_items = fetch_all(
            f"SELECT order_id, product_name, brand, grade, unit, quantity FROM order_items WHERE order_id IN ({placeholders})",
            order_ids,
        )
        items_by_order: dict[int, list] = {}
        for it in all_items:
            items_by_order.setdefault(int(it["order_id"]), []).append(
                {k: it[k] for k in ("product_name", "brand", "grade", "unit", "quantity")}
            )
        for r in rows:
            r["items"] = items_by_order.get(int(r["order_id"]), [])
    return rows


def update_delivery_status(
    user: dict,
    delivery_id: int,
    new_status: str,
    remarks: str = "",
    proof_bytes: Optional[bytes] = None,
    proof_mime: Optional[str] = None,
) -> None:
    require_role(user, {"delivery_staff"})
    if new_status not in ALLOWED_DELIVERY_STATUSES:
        raise ValueError(f"Unsupported delivery status '{new_status}'.")

    delivery = fetch_one(
        """
        SELECT d.*, o.order_number, o.supplier_id, o.customer_id, o.payment_status,
               s.user_id AS supplier_user_id, c.user_id AS customer_user_id
        FROM deliveries d
        JOIN orders o ON o.order_id = d.order_id
        JOIN suppliers s ON s.supplier_id = o.supplier_id
        JOIN customers c ON c.customer_id = o.customer_id
        WHERE d.delivery_id = %s
        """,
        (delivery_id,),
    )
    if not delivery:
        raise ValueError("Delivery record not found.")
    check_ownership(
        delivery["delivery_staff_id"],
        user.get("delivery_staff_id"),
        "Access denied: this delivery is not assigned to you.",
    )

    order_status_map = {
        "Assigned": "confirmed",
        "Picked Up": "dispatched",
        "In Transit": "in_transit",
        "Out for Delivery": "in_transit",
        "Delivered": "delivered",
        "Delivery Failed": "in_transit",
    }
    mapped_order_status = order_status_map[new_status]

    with db_transaction() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            if proof_bytes is not None:
                cur.execute(
                    """
                    UPDATE deliveries
                    SET delivery_status = %s, delivery_remarks = %s,
                        proof_image_data = %s, proof_image_mime = %s,
                        delivered_at = CASE WHEN %s = 'Delivered' THEN NOW() ELSE delivered_at END
                    WHERE delivery_id = %s
                    """,
                    (new_status, (remarks or "").strip()[:255], proof_bytes, proof_mime, new_status, delivery_id),
                )
            else:
                cur.execute(
                    """
                    UPDATE deliveries
                    SET delivery_status = %s, delivery_remarks = %s,
                        delivered_at = CASE WHEN %s = 'Delivered' THEN NOW() ELSE delivered_at END
                    WHERE delivery_id = %s
                    """,
                    (new_status, (remarks or "").strip()[:255], new_status, delivery_id),
                )

            cur.execute(
                "UPDATE orders SET order_status = %s WHERE order_id = %s",
                (mapped_order_status, delivery["order_id"]),
            )
            if new_status == "Delivered":
                cur.execute("SELECT product_id, quantity FROM order_items WHERE order_id = %s", (delivery["order_id"],))
                for it in cur.fetchall():
                    if it["product_id"]:
                        deduct_reserved_stock_tx(
                            conn, int(it["product_id"]), it["quantity"], "order", delivery["order_id"], user["user_id"]
                        )
                if delivery["payment_status"] == "cod_pending":
                    cur.execute("UPDATE orders SET payment_status = 'paid' WHERE order_id = %s", (delivery["order_id"],))
                    cur.execute(
                        "UPDATE payments SET payment_status = 'completed', paid_at = NOW() WHERE order_id = %s",
                        (delivery["order_id"],),
                    )

            cur.execute(
                """
                INSERT INTO order_status_history (order_id, status, remarks, changed_by_user_id)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    delivery["order_id"],
                    new_status.lower().replace(" ", "_"),
                    (remarks or f"Delivery status updated to {new_status}")[:255],
                    user["user_id"],
                ),
            )
            create_notification(
                delivery["customer_user_id"],
                f"Delivery Update: {new_status}",
                f"Order {delivery['order_number']} is now '{new_status}'. {remarks}".strip(),
                category="delivery",
                reference_type="order",
                reference_id=delivery["order_id"],
                conn=conn,
            )
            create_notification(
                delivery["supplier_user_id"],
                f"Order {delivery['order_number']} - {new_status}",
                f"Delivery partner updated {delivery['order_number']} to '{new_status}'.",
                category="delivery",
                reference_type="order",
                reference_id=delivery["order_id"],
                conn=conn,
            )
        finally:
            cur.close()

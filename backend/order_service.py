"""Order placement, atomic stock reservation, status updates, and cancellation service."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from backend.inventory_service import deduct_reserved_stock_tx, reserve_stock_tx, restore_stock_tx
from backend.notification_service import create_notification
from database.connection import db_transaction, execute, fetch_all, fetch_one, get_connection
from utils.helpers import calculate_line_pricing, generate_reference_code
from utils.security import check_ownership, require_role

TWO_PLACES = Decimal("0.01")
VALID_PAYMENT_METHODS = {"Cash on Delivery", "Simulated UPI", "Bank Transfer Reference"}
VALID_TIME_SLOTS = {
    "06:00 AM - 09:00 AM",
    "09:00 AM - 12:00 PM",
    "12:00 PM - 03:00 PM",
    "03:00 PM - 06:00 PM",
}


def _get_supplier_commission_pct(conn, supplier_id: int) -> Decimal:
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            """
            SELECT sp.commission_percent
            FROM subscriptions sub
            JOIN subscription_plans sp ON sp.plan_id = sub.plan_id
            WHERE sub.supplier_id = %s AND sub.status = 'active'
            ORDER BY sub.subscription_id DESC LIMIT 1
            """,
            (supplier_id,),
        )
        row = cur.fetchone()
        return Decimal(str(row["commission_percent"])) if row else Decimal("3.00")
    finally:
        cur.close()


def create_order_atomic(
    conn,
    customer_id: int,
    customer_user_id: int,
    supplier_id: int,
    line_items: List[dict],
    site_details: dict,
    scheduled_delivery_date: str,
    scheduled_time_slot: str,
    payment_method: str,
    payment_reference: Optional[str] = None,
    special_instructions: str = "",
    quotation_id: Optional[int] = None,
    idempotency_key: Optional[str] = None,
    delivery_charge_override: Optional[Decimal] = None,
) -> int:
    """Create one supplier order, reserve stock, create payment & invoice atomically."""
    if payment_method not in VALID_PAYMENT_METHODS:
        raise ValueError("Unsupported payment method selected.")

    if idempotency_key:
        cur_chk = conn.cursor(dictionary=True)
        try:
            cur_chk.execute("SELECT order_id FROM orders WHERE idempotency_key = %s", (idempotency_key,))
            existing = cur_chk.fetchone()
            if existing:
                return int(existing["order_id"])
        finally:
            cur_chk.close()

    cur_sup = conn.cursor(dictionary=True)
    try:
        cur_sup.execute(
            """
            SELECT s.supplier_id, s.user_id, s.business_name, s.verification_status,
                   s.base_delivery_charge, s.free_delivery_threshold, s.min_order_amount, s.delivery_available,
                   COALESCE((
                       SELECT sp.commission_percent
                       FROM subscriptions sub
                       JOIN subscription_plans sp ON sp.plan_id = sub.plan_id
                       WHERE sub.supplier_id = s.supplier_id AND sub.status = 'active'
                       ORDER BY sub.subscription_id DESC LIMIT 1
                   ), 3.00) AS commission_percent
            FROM suppliers s WHERE s.supplier_id = %s
            """,
            (supplier_id,),
        )
        sup = cur_sup.fetchone()
    finally:
        cur_sup.close()

    if not sup or sup["verification_status"] != "approved":
        raise ValueError("Selected supplier is not approved for orders.")

    subtotal = Decimal("0.00")
    discount = Decimal("0.00")
    gst = Decimal("0.00")
    computed_lines = []

    for item in line_items:
        calc = calculate_line_pricing(
            item["unit_price"],
            item["quantity"],
            item.get("bulk_min_qty", 0),
            item.get("bulk_discount_percent", 0),
            item.get("gst_percent", 18),
            override_discount_percent=item.get("override_discount_percent"),
        )
        subtotal += calc["subtotal"]
        discount += calc["discount"]
        gst += calc["gst"]
        computed_lines.append({**item, **calc})

    taxable_total = subtotal - discount + gst
    if taxable_total < Decimal(str(sup["min_order_amount"] or 0)):
        raise ValueError(
            f"Minimum order amount for {sup['business_name']} is ₹{sup['min_order_amount']}."
        )

    if delivery_charge_override is not None:
        del_charge = Decimal(str(delivery_charge_override)).quantize(TWO_PLACES)
    elif not sup["delivery_available"]:
        del_charge = Decimal("0.00")
    elif Decimal(str(sup["free_delivery_threshold"] or 0)) > 0 and taxable_total >= Decimal(str(sup["free_delivery_threshold"])):
        del_charge = Decimal("0.00")
    else:
        del_charge = Decimal(str(sup["base_delivery_charge"] or 0)).quantize(TWO_PLACES)

    total_amount = (taxable_total + del_charge).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    comm_pct = Decimal(str(sup.get("commission_percent") or "3.00"))
    commission = ((subtotal - discount) * comm_pct / Decimal("100")).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    order_number = generate_reference_code("ORD")
    pay_status_order = "cod_pending" if payment_method == "Cash on Delivery" else "paid"
    pay_status_rec = "cod_pending" if payment_method == "Cash on Delivery" else "completed"

    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO orders
            (order_number, idempotency_key, customer_id, supplier_id, quotation_id,
             site_recipient_name, site_contact_phone, site_address, site_area, site_city, site_state, site_pincode,
             special_instructions, subtotal_amount, discount_amount, gst_amount, delivery_charge,
             platform_commission, total_amount, order_status, payment_status,
             scheduled_delivery_date, scheduled_time_slot)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'pending',%s,%s,%s)
            """,
            (
                order_number,
                idempotency_key,
                customer_id,
                supplier_id,
                quotation_id,
                site_details["recipient_name"],
                site_details["contact_phone"],
                site_details["address"],
                site_details.get("area") or "",
                site_details["city"],
                site_details["state"],
                site_details["pincode"],
                (special_instructions or "").strip() or None,
                str(subtotal),
                str(discount),
                str(gst),
                str(del_charge),
                str(commission),
                str(total_amount),
                pay_status_order,
                scheduled_delivery_date,
                scheduled_time_slot,
            ),
        )
        order_id = cur.lastrowid

        if computed_lines:
            cur.executemany(
                """
                INSERT INTO order_items
                (order_id, product_id, product_name, brand, grade, unit, quantity,
                 unit_price, discount_percent, gst_percent, line_subtotal, line_discount, line_gst, line_total)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """,
                [
                    (
                        order_id,
                        line.get("product_id"),
                        line["product_name"],
                        line.get("brand"),
                        line.get("grade"),
                        line["unit"],
                        str(line["quantity"]),
                        str(line["unit_price"]),
                        str(line["discount_percent"]),
                        str(line["gst_percent"]),
                        str(line["subtotal"]),
                        str(line["discount"]),
                        str(line["gst"]),
                        str(line["total"]),
                    )
                    for line in computed_lines
                ],
            )
            for line in computed_lines:
                if line.get("product_id"):
                    reserve_stock_tx(conn, int(line["product_id"]), line["quantity"], "order", order_id, customer_user_id)

        cur.execute(
            """
            INSERT INTO order_status_history (order_id, status, remarks, changed_by_user_id)
            VALUES (%s, 'pending', 'Order placed and stock reserved.', %s)
            """,
            (order_id, customer_user_id),
        )

        ref_code = (payment_reference or "").strip() or generate_reference_code("PAY-SIM")
        cur.execute(
            """
            INSERT INTO payments
            (order_id, customer_id, payment_method, transaction_reference, amount, payment_status, is_simulated, paid_at)
            VALUES (%s, %s, %s, %s, %s, %s, 1, %s)
            """,
            (
                order_id,
                customer_id,
                payment_method,
                ref_code,
                str(total_amount),
                pay_status_rec,
                None if pay_status_rec == "cod_pending" else generate_now_mysql(),
            ),
        )

        inv_number = generate_reference_code("INV-BC")
        cur.execute(
            """
            INSERT INTO invoices
            (invoice_number, order_id, supplier_id, customer_id, subtotal_amount, discount_amount,
             tax_amount, delivery_charge, total_amount)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                inv_number,
                order_id,
                supplier_id,
                customer_id,
                str(subtotal),
                str(discount),
                str(gst),
                str(del_charge),
                str(total_amount),
            ),
        )

        cur.executemany(
            """
            INSERT INTO notifications (user_id, title, message, category, reference_type, reference_id, is_read)
            VALUES (%s, %s, %s, %s, %s, %s, 0)
            """,
            [
                (
                    sup["user_id"],
                    "New Material Order Received",
                    f"Order {order_number} (₹{total_amount}) received. Please confirm and schedule dispatch.",
                    "order",
                    "order",
                    order_id,
                ),
                (
                    customer_user_id,
                    "Order Placed Successfully",
                    f"Your order {order_number} with {sup['business_name']} has been placed.",
                    "order",
                    "order",
                    order_id,
                ),
            ],
        )
        return order_id
    finally:
        cur.close()


def generate_now_mysql() -> str:
    from utils.helpers import now_ist

    return now_ist().replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")


def place_orders_from_cart(
    user: dict,
    site_address_id: int,
    scheduled_delivery_date: str,
    scheduled_time_slot: str,
    payment_method: str,
    payment_reference: Optional[str] = None,
    special_instructions: str = "",
    idempotency_key: Optional[str] = None,
) -> List[int]:
    require_role(user, {"customer"})

    order_ids: List[int] = []
    with db_transaction() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute("SELECT * FROM addresses WHERE address_id = %s", (site_address_id,))
            addr = cur.fetchone()
            if not addr:
                raise ValueError("Selected construction site address not found.")
            check_ownership(addr["user_id"], user["user_id"], "Unauthorized site address.")

            cur.execute("SELECT * FROM carts WHERE customer_id = %s", (user["customer_id"],))
            cart = cur.fetchone()
            if not cart:
                raise ValueError("Your cart is empty.")

            cur.execute(
                """
                SELECT ci.quantity, p.product_id, p.supplier_id, p.name AS product_name,
                       p.brand, p.grade, p.unit, p.unit_price, p.gst_percent,
                       p.min_order_qty, p.bulk_min_qty, p.bulk_discount_percent
                FROM cart_items ci
                JOIN products p ON p.product_id = ci.product_id
                WHERE ci.cart_id = %s AND p.is_active = 1
                """,
                (cart["cart_id"],),
            )
            cart_items = cur.fetchall()
            if not cart_items:
                raise ValueError("Your cart has no active items.")
        finally:
            cur.close()

        grouped: dict[int, list] = {}
        for row in cart_items:
            grouped.setdefault(int(row["supplier_id"]), []).append(row)

        site_details = {
            "recipient_name": addr["recipient_name"],
            "contact_phone": addr["contact_phone"],
            "address": f"{addr['address_line1']}" + (f", {addr['address_line2']}" if addr.get("address_line2") else ""),
            "area": addr["area"],
            "city": addr["city"],
            "state": addr["state"],
            "pincode": addr["pincode"],
        }

        for sid, s_items in grouped.items():
            sub_idem = f"{idempotency_key}-{sid}" if idempotency_key else None
            oid = create_order_atomic(
                conn=conn,
                customer_id=user["customer_id"],
                customer_user_id=user["user_id"],
                supplier_id=sid,
                line_items=s_items,
                site_details=site_details,
                scheduled_delivery_date=scheduled_delivery_date,
                scheduled_time_slot=scheduled_time_slot,
                payment_method=payment_method,
                payment_reference=payment_reference,
                special_instructions=special_instructions,
                idempotency_key=sub_idem,
            )
            order_ids.append(oid)

        cur_del = conn.cursor()
        try:
            cur_del.execute("DELETE FROM cart_items WHERE cart_id = %s", (cart["cart_id"],))
        finally:
            cur_del.close()

    return order_ids


def list_customer_orders(user: dict) -> List[dict]:
    require_role(user, {"customer"})
    return fetch_all(
        """
        SELECT o.*, s.business_name AS supplier_name, s.city AS supplier_city,
               d.delivery_status, ds_u.full_name AS driver_name, ds.vehicle_number
        FROM orders o
        JOIN suppliers s ON s.supplier_id = o.supplier_id
        LEFT JOIN deliveries d ON d.order_id = o.order_id
        LEFT JOIN delivery_staff ds ON ds.delivery_staff_id = d.delivery_staff_id
        LEFT JOIN users ds_u ON ds_u.user_id = ds.user_id
        WHERE o.customer_id = %s
        ORDER BY o.created_at DESC, o.order_id DESC
        """,
        (user["customer_id"],),
    )


def list_supplier_orders(user: dict) -> List[dict]:
    require_role(user, {"supplier"})
    return fetch_all(
        """
        SELECT o.*, u.full_name AS customer_name, u.mobile AS customer_mobile,
               d.delivery_status, d.delivery_staff_id, ds_u.full_name AS driver_name, ds.vehicle_number
        FROM orders o
        JOIN customers c ON c.customer_id = o.customer_id
        JOIN users u ON u.user_id = c.user_id
        LEFT JOIN deliveries d ON d.order_id = o.order_id
        LEFT JOIN delivery_staff ds ON ds.delivery_staff_id = d.delivery_staff_id
        LEFT JOIN users ds_u ON ds_u.user_id = ds.user_id
        WHERE o.supplier_id = %s
        ORDER BY o.created_at DESC, o.order_id DESC
        """,
        (user["supplier_id"],),
    )


def get_order_details(user: dict, order_id: int) -> dict:
    require_role(user, {"customer", "supplier", "delivery_staff", "admin"})
    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                SELECT o.*, s.business_name AS supplier_name, s.gstin AS supplier_gstin,
                       s.address_line AS supplier_address, s.city AS supplier_city, s.pincode AS supplier_pincode,
                       s.user_id AS supplier_user_id,
                       cu.full_name AS customer_name, cu.user_id AS customer_user_id,
                       d.delivery_id, d.delivery_staff_id, d.delivery_status, d.dispatch_notes, d.delivery_remarks,
                       d.delivered_at, d.proof_image_data, d.proof_image_mime
                FROM orders o
                JOIN suppliers s ON s.supplier_id = o.supplier_id
                JOIN customers c ON c.customer_id = o.customer_id
                JOIN users cu ON cu.user_id = c.user_id
                LEFT JOIN deliveries d ON d.order_id = o.order_id
                WHERE o.order_id = %s
                """,
                (order_id,),
            )
            order = cur.fetchone()
            if not order:
                raise ValueError("Order not found.")

            role = user["role"]
            if role == "customer":
                check_ownership(order["customer_id"], user["customer_id"], "Access denied to this order.")
            elif role == "supplier":
                check_ownership(order["supplier_id"], user["supplier_id"], "Access denied to this order.")
            elif role == "delivery_staff":
                check_ownership(order.get("delivery_staff_id"), user.get("delivery_staff_id"), "Delivery not assigned to you.")

            cur.execute("SELECT * FROM order_items WHERE order_id = %s ORDER BY order_item_id ASC", (order_id,))
            items = cur.fetchall()
            cur.execute(
                "SELECT * FROM order_status_history WHERE order_id = %s ORDER BY created_at ASC, history_id ASC",
                (order_id,),
            )
            history = cur.fetchall()
            cur.execute("SELECT * FROM payments WHERE order_id = %s ORDER BY payment_id DESC LIMIT 1", (order_id,))
            payment = cur.fetchone()
            cur.execute("SELECT * FROM invoices WHERE order_id = %s", (order_id,))
            invoice = cur.fetchone()
        finally:
            cur.close()
    return {
        "order": order,
        "items": items,
        "history": history,
        "payment": payment,
        "invoice": invoice,
    }


def request_delivery_reschedule(user: dict, order_id: int, new_date: str, new_slot: str, reason: str) -> None:
    require_role(user, {"customer"})
    order = fetch_one(
        """
        SELECT o.customer_id, o.order_number, o.order_status, s.user_id AS supplier_user_id
        FROM orders o JOIN suppliers s ON s.supplier_id = o.supplier_id
        WHERE o.order_id = %s
        """,
        (order_id,),
    )
    if not order:
        raise ValueError("Order not found.")
    check_ownership(order["customer_id"], user["customer_id"], "Unauthorized order access.")
    if order["order_status"] in ("delivered", "cancelled"):
        raise ValueError("Cannot reschedule a delivered or cancelled order.")

    execute(
        """
        UPDATE orders
        SET reschedule_requested_date = %s, reschedule_requested_slot = %s, reschedule_reason = %s
        WHERE order_id = %s
        """,
        (new_date, new_slot, (reason or "").strip()[:255], order_id),
    )
    create_notification(
        order["supplier_user_id"],
        "Delivery Reschedule Requested",
        f"Customer requested reschedule for {order['order_number']} to {new_date} ({new_slot}).",
        category="delivery",
        reference_type="order",
        reference_id=order_id,
    )


def confirm_customer_delivery(user: dict, order_id: int) -> None:
    require_role(user, {"customer"})
    order = fetch_one("SELECT customer_id, order_status FROM orders WHERE order_id = %s", (order_id,))
    if not order:
        raise ValueError("Order not found.")
    check_ownership(order["customer_id"], user["customer_id"], "Unauthorized order access.")
    if order["order_status"] != "delivered":
        raise ValueError("Order can only be confirmed after delivery.")
    execute("UPDATE orders SET customer_confirmed_delivery = 1 WHERE order_id = %s", (order_id,))


def supplier_update_order_status(user: dict, order_id: int, new_status: str, remarks: str = "") -> None:
    require_role(user, {"supplier"})
    allowed = {"confirmed", "preparing", "dispatched", "cancelled"}
    if new_status not in allowed:
        raise ValueError("Invalid supplier order status.")

    order = fetch_one(
        """
        SELECT o.*, c.user_id AS customer_user_id
        FROM orders o JOIN customers c ON c.customer_id = o.customer_id
        WHERE o.order_id = %s
        """,
        (order_id,),
    )
    if not order:
        raise ValueError("Order not found.")
    check_ownership(order["supplier_id"], user["supplier_id"], "Unauthorized order access.")
    if order["order_status"] in ("delivered", "cancelled"):
        raise ValueError("Cannot update an order that is already delivered or cancelled.")

    with db_transaction() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            if new_status == "cancelled":
                cur.execute("SELECT product_id, quantity FROM order_items WHERE order_id = %s", (order_id,))
                items = cur.fetchall()
                for it in items:
                    if it["product_id"]:
                        restore_stock_tx(conn, int(it["product_id"]), it["quantity"], "order", order_id, user["user_id"])
                cur.execute(
                    "UPDATE orders SET order_status = 'cancelled', cancellation_reason = %s WHERE order_id = %s",
                    ((remarks or "Cancelled by supplier")[:255], order_id),
                )
            else:
                if new_status == "dispatched":
                    cur.execute("SELECT product_id, quantity FROM order_items WHERE order_id = %s", (order_id,))
                    for it in cur.fetchall():
                        if it["product_id"]:
                            deduct_reserved_stock_tx(conn, int(it["product_id"]), it["quantity"], "order", order_id, user["user_id"])
                cur.execute("UPDATE orders SET order_status = %s WHERE order_id = %s", (new_status, order_id))

            cur.execute(
                """
                INSERT INTO order_status_history (order_id, status, remarks, changed_by_user_id)
                VALUES (%s, %s, %s, %s)
                """,
                (order_id, new_status, (remarks or f"Order marked {new_status}")[:255], user["user_id"]),
            )
            create_notification(
                order["customer_user_id"],
                f"Order {order['order_number']} {new_status.title()}",
                remarks or f"Your order {order['order_number']} status is now '{new_status}'.",
                category="order",
                reference_type="order",
                reference_id=order_id,
                conn=conn,
            )
        finally:
            cur.close()


def supplier_assign_delivery(user: dict, order_id: int, delivery_staff_id: int, dispatch_notes: str = "") -> None:
    require_role(user, {"supplier"})

    with db_transaction() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                SELECT o.*, c.user_id AS customer_user_id, d.delivery_id AS existing_delivery_id
                FROM orders o
                JOIN customers c ON c.customer_id = o.customer_id
                LEFT JOIN deliveries d ON d.order_id = o.order_id
                WHERE o.order_id = %s
                """,
                (order_id,),
            )
            order = cur.fetchone()
            if not order:
                raise ValueError("Order not found.")
            check_ownership(order["supplier_id"], user["supplier_id"], "Unauthorized order access.")
            if order["order_status"] == "cancelled":
                raise ValueError("Cannot assign delivery to a cancelled order.")

            cur.execute(
                """
                SELECT ds.delivery_staff_id, ds.user_id, u.full_name, ds.vehicle_number
                FROM delivery_staff ds JOIN users u ON u.user_id = ds.user_id
                WHERE ds.delivery_staff_id = %s AND u.is_active = 1
                """,
                (delivery_staff_id,),
            )
            staff = cur.fetchone()
            if not staff:
                raise ValueError("Selected delivery staff member is unavailable.")

            if order.get("existing_delivery_id"):
                cur.execute(
                    """
                    UPDATE deliveries
                    SET delivery_staff_id = %s, dispatch_notes = %s, delivery_status = 'Assigned'
                    WHERE order_id = %s
                    """,
                    (delivery_staff_id, (dispatch_notes or "").strip()[:255], order_id),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO deliveries
                    (order_id, delivery_staff_id, delivery_status, scheduled_date, scheduled_time_slot, dispatch_notes)
                    VALUES (%s, %s, 'Assigned', %s, %s, %s)
                    """,
                    (
                        order_id,
                        delivery_staff_id,
                        order["scheduled_delivery_date"],
                        order["scheduled_time_slot"],
                        (dispatch_notes or "").strip()[:255],
                    ),
                )
            if order["order_status"] == "pending":
                cur.execute("UPDATE orders SET order_status = 'confirmed' WHERE order_id = %s", (order_id,))
            cur.execute(
                """
                INSERT INTO order_status_history (order_id, status, remarks, changed_by_user_id)
                VALUES (%s, 'assigned_delivery', %s, %s)
                """,
                (order_id, f"Assigned to {staff['full_name']} ({staff['vehicle_number']}).", user["user_id"]),
            )
            cur.executemany(
                """
                INSERT INTO notifications (user_id, title, message, category, reference_type, reference_id, is_read)
                VALUES (%s, %s, %s, 'delivery', 'order', %s, 0)
                """,
                [
                    (
                        staff["user_id"],
                        "New Delivery Assigned",
                        f"Order {order['order_number']} in {order['site_city']} has been assigned to you.",
                        order_id,
                    ),
                    (
                        order["customer_user_id"],
                        "Delivery Partner Assigned",
                        f"{staff['full_name']} ({staff['vehicle_number']}) assigned for {order['order_number']}.",
                        order_id,
                    ),
                ],
            )
        finally:
            cur.close()

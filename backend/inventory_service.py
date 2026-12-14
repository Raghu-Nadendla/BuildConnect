"""Transactional inventory management and stock reservation service."""

from __future__ import annotations

from decimal import Decimal
from typing import List, Optional

from database.connection import db_transaction, fetch_all, fetch_one
from utils.security import check_ownership, require_role
from utils.validators import validate_positive_decimal


def get_supplier_inventory(user: dict) -> List[dict]:
    require_role(user, {"supplier"})
    return fetch_all(
        """
        SELECT p.product_id, p.sku, p.name, p.brand, p.grade, p.unit, p.unit_price, p.is_active,
               c.name AS category_name,
               i.inventory_id, i.available_qty, i.reserved_qty, i.reorder_level, i.warehouse_location,
               i.updated_at,
               CASE
                 WHEN i.available_qty <= 0 THEN 'Out of Stock'
                 WHEN i.available_qty <= i.reorder_level THEN 'Low Stock'
                 ELSE 'In Stock'
               END AS stock_status
        FROM products p
        JOIN categories c ON c.category_id = p.category_id
        JOIN inventory i ON i.product_id = p.product_id
        WHERE p.supplier_id = %s
        ORDER BY (i.available_qty <= i.reorder_level) DESC, p.name ASC
        """,
        (user["supplier_id"],),
    )


def get_inventory_transactions(user: dict, product_id: Optional[int] = None, limit: int = 100) -> List[dict]:
    require_role(user, {"supplier"})
    sql = """
        SELECT t.transaction_id, t.product_id, p.name AS product_name, p.unit,
               t.transaction_type, t.quantity_change, t.available_after, t.reserved_after,
               t.reference_type, t.reference_id, t.notes, t.created_at
        FROM inventory_transactions t
        JOIN products p ON p.product_id = t.product_id
        WHERE p.supplier_id = %s
    """
    params: list = [user["supplier_id"]]
    if product_id is not None:
        sql += " AND t.product_id = %s"
        params.append(int(product_id))
    sql += " ORDER BY t.created_at DESC, t.transaction_id DESC LIMIT %s"
    params.append(int(limit))
    return fetch_all(sql, params)


def adjust_stock(
    user: dict,
    product_id: int,
    delta_qty,
    transaction_type: str = "restock",
    notes: str = "",
    reorder_level=None,
    warehouse_location: Optional[str] = None,
) -> dict:
    require_role(user, {"supplier"})
    if transaction_type not in {"restock", "manual_adjustment"}:
        raise ValueError("Invalid manual inventory transaction type.")

    prod = fetch_one("SELECT supplier_id FROM products WHERE product_id = %s", (product_id,))
    if not prod:
        raise ValueError("Product not found.")
    check_ownership(prod["supplier_id"], user["supplier_id"], "You can only manage your own inventory.")

    delta = Decimal(str(delta_qty))
    if transaction_type == "restock" and delta <= 0:
        raise ValueError("Restock quantity must be positive.")

    with db_transaction() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                "SELECT available_qty, reserved_qty, reorder_level, warehouse_location FROM inventory WHERE product_id = %s FOR UPDATE",
                (product_id,),
            )
            inv = cur.fetchone()
            if not inv:
                raise ValueError("Inventory record not found for product.")

            new_avail = Decimal(str(inv["available_qty"])) + delta
            if new_avail < 0:
                raise ValueError("Adjustment would make available stock negative.")

            new_reorder = (
                validate_positive_decimal(reorder_level, "Reorder level", 0.0, allow_zero=True)
                if reorder_level is not None
                else Decimal(str(inv["reorder_level"]))
            )
            new_loc = (warehouse_location or "").strip() or inv["warehouse_location"]

            cur.execute(
                """
                UPDATE inventory
                SET available_qty = %s, reorder_level = %s, warehouse_location = %s
                WHERE product_id = %s
                """,
                (str(new_avail), str(new_reorder), new_loc, product_id),
            )
            cur.execute(
                """
                INSERT INTO inventory_transactions
                (product_id, transaction_type, quantity_change, available_after, reserved_after,
                 reference_type, reference_id, notes, created_by_user_id)
                VALUES (%s, %s, %s, %s, %s, 'manual', %s, %s, %s)
                """,
                (
                    product_id,
                    transaction_type,
                    str(delta),
                    str(new_avail),
                    str(inv["reserved_qty"]),
                    product_id,
                    notes[:255] if notes else f"Supplier {transaction_type}",
                    user["user_id"],
                ),
            )
            return {
                "product_id": product_id,
                "available_qty": float(new_avail),
                "reserved_qty": float(inv["reserved_qty"]),
            }
        finally:
            cur.close()


def reserve_stock_tx(
    conn,
    product_id: int,
    quantity,
    reference_type: str,
    reference_id: int,
    actor_user_id: Optional[int],
) -> None:
    """Atomically reserve stock inside an open DB transaction."""
    qty = Decimal(str(quantity))
    if qty <= 0:
        raise ValueError("Reservation quantity must be positive.")

    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            "SELECT available_qty, reserved_qty FROM inventory WHERE product_id = %s FOR UPDATE",
            (product_id,),
        )
        inv = cur.fetchone()
        if not inv:
            raise ValueError(f"Inventory record missing for product #{product_id}.")

        avail = Decimal(str(inv["available_qty"]))
        reserved = Decimal(str(inv["reserved_qty"]))
        if avail < qty:
            raise ValueError(f"Insufficient stock for product #{product_id}. Available: {avail}, Requested: {qty}.")

        new_avail = avail - qty
        new_reserved = reserved + qty
        cur.execute(
            "UPDATE inventory SET available_qty = %s, reserved_qty = %s WHERE product_id = %s",
            (str(new_avail), str(new_reserved), product_id),
        )
        cur.execute(
            """
            INSERT INTO inventory_transactions
            (product_id, transaction_type, quantity_change, available_after, reserved_after,
             reference_type, reference_id, notes, created_by_user_id)
            VALUES (%s, 'reserve', %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                product_id,
                str(-qty),
                str(new_avail),
                str(new_reserved),
                reference_type,
                reference_id,
                f"Reserved for {reference_type} #{reference_id}",
                actor_user_id,
            ),
        )
    finally:
        cur.close()


def deduct_reserved_stock_tx(
    conn,
    product_id: int,
    quantity,
    reference_type: str,
    reference_id: int,
    actor_user_id: Optional[int],
) -> None:
    """Convert reserved stock into final deduction when dispatched/delivered."""
    qty = Decimal(str(quantity))
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            "SELECT available_qty, reserved_qty FROM inventory WHERE product_id = %s FOR UPDATE",
            (product_id,),
        )
        inv = cur.fetchone()
        if not inv:
            return
        avail = Decimal(str(inv["available_qty"]))
        reserved = Decimal(str(inv["reserved_qty"]))
        deduct_from_reserved = min(reserved, qty)
        if deduct_from_reserved <= 0:
            return
        new_reserved = reserved - deduct_from_reserved
        cur.execute(
            "UPDATE inventory SET reserved_qty = %s WHERE product_id = %s",
            (str(new_reserved), product_id),
        )
        cur.execute(
            """
            INSERT INTO inventory_transactions
            (product_id, transaction_type, quantity_change, available_after, reserved_after,
             reference_type, reference_id, notes, created_by_user_id)
            VALUES (%s, 'deduct', %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                product_id,
                str(-deduct_from_reserved),
                str(avail),
                str(new_reserved),
                reference_type,
                reference_id,
                f"Fulfilled from reserved stock for {reference_type} #{reference_id}",
                actor_user_id,
            ),
        )
    finally:
        cur.close()


def restore_stock_tx(
    conn,
    product_id: int,
    quantity,
    reference_type: str,
    reference_id: int,
    actor_user_id: Optional[int],
) -> None:
    """Restore stock to available_qty upon order cancellation."""
    qty = Decimal(str(quantity))
    cur = conn.cursor(dictionary=True)
    try:
        cur.execute(
            "SELECT available_qty, reserved_qty FROM inventory WHERE product_id = %s FOR UPDATE",
            (product_id,),
        )
        inv = cur.fetchone()
        if not inv:
            return
        avail = Decimal(str(inv["available_qty"]))
        reserved = Decimal(str(inv["reserved_qty"]))
        release_reserved = min(reserved, qty)
        new_avail = avail + qty
        new_reserved = reserved - release_reserved
        cur.execute(
            "UPDATE inventory SET available_qty = %s, reserved_qty = %s WHERE product_id = %s",
            (str(new_avail), str(new_reserved), product_id),
        )
        cur.execute(
            """
            INSERT INTO inventory_transactions
            (product_id, transaction_type, quantity_change, available_after, reserved_after,
             reference_type, reference_id, notes, created_by_user_id)
            VALUES (%s, 'restore', %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                product_id,
                str(qty),
                str(new_avail),
                str(new_reserved),
                reference_type,
                reference_id,
                f"Stock restored due to {reference_type} #{reference_id} cancellation",
                actor_user_id,
            ),
        )
    finally:
        cur.close()

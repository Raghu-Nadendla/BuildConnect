"""Ratings and reviews service with supplier aggregate recalculation."""

from __future__ import annotations

from typing import List

from database.connection import db_transaction, fetch_all, fetch_one
from utils.security import check_ownership, require_role


def list_supplier_reviews(supplier_id: int, approved_only: bool = True) -> List[dict]:
    sql = """
        SELECT r.*, u.full_name AS customer_name, o.order_number
        FROM reviews r
        JOIN customers c ON c.customer_id = r.customer_id
        JOIN users u ON u.user_id = c.user_id
        JOIN orders o ON o.order_id = r.order_id
        WHERE r.supplier_id = %s
    """
    if approved_only:
        sql += " AND r.is_approved = 1"
    sql += " ORDER BY r.created_at DESC"
    return fetch_all(sql, (supplier_id,))


def submit_review(
    user: dict,
    order_id: int,
    overall_rating: int,
    quality_rating: int,
    delivery_rating: int,
    comment: str,
) -> int:
    require_role(user, {"customer"})
    for label, val in [("Overall rating", overall_rating), ("Quality rating", quality_rating), ("Delivery rating", delivery_rating)]:
        if int(val) < 1 or int(val) > 5:
            raise ValueError(f"{label} must be between 1 and 5.")

    order = fetch_one("SELECT customer_id, supplier_id, order_status FROM orders WHERE order_id = %s", (order_id,))
    if not order:
        raise ValueError("Order not found.")
    check_ownership(order["customer_id"], user["customer_id"], "You can only review your own orders.")
    if order["order_status"] != "delivered":
        raise ValueError("Reviews can only be submitted after an order is delivered.")

    dup = fetch_one(
        "SELECT review_id FROM reviews WHERE order_id = %s AND customer_id = %s",
        (order_id, user["customer_id"]),
    )
    if dup:
        raise ValueError("You have already reviewed this order.")

    with db_transaction() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                INSERT INTO reviews
                (order_id, customer_id, supplier_id, overall_rating, quality_rating, delivery_rating, comment, is_approved)
                VALUES (%s,%s,%s,%s,%s,%s,%s,1)
                """,
                (
                    order_id,
                    user["customer_id"],
                    order["supplier_id"],
                    int(overall_rating),
                    int(quality_rating),
                    int(delivery_rating),
                    (comment or "").strip() or None,
                ),
            )
            review_id = cur.lastrowid
            cur.execute(
                """
                SELECT COALESCE(AVG(overall_rating), 0) AS avg_r, COUNT(*) AS cnt
                FROM reviews WHERE supplier_id = %s AND is_approved = 1
                """,
                (order["supplier_id"],),
            )
            agg = cur.fetchone()
            cur.execute(
                "UPDATE suppliers SET rating_avg = %s, rating_count = %s WHERE supplier_id = %s",
                (round(float(agg["avg_r"]), 2), int(agg["cnt"]), order["supplier_id"]),
            )
            return review_id
        finally:
            cur.close()

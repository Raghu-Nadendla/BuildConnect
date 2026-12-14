"""In-app notification service for BuildConnect."""

from __future__ import annotations

from typing import List, Optional

from database.connection import execute, fetch_all, fetch_one
from utils.security import check_ownership, require_role


def create_notification(
    user_id: int,
    title: str,
    message: str,
    category: str = "system",
    reference_type: Optional[str] = None,
    reference_id: Optional[int] = None,
    conn=None,
) -> int:
    sql = """
        INSERT INTO notifications (user_id, title, message, category, reference_type, reference_id, is_read)
        VALUES (%s, %s, %s, %s, %s, %s, 0)
    """
    params = (user_id, title[:150], message, category[:50], reference_type, reference_id)
    if conn is not None:
        cur = conn.cursor()
        try:
            cur.execute(sql, params)
            return cur.lastrowid
        finally:
            cur.close()
    lastrowid, _ = execute(sql, params, commit=True)
    return lastrowid


def get_user_notifications(user: dict, unread_only: bool = False, limit: int = 50) -> List[dict]:
    require_role(user, {"customer", "supplier", "delivery_staff", "admin"})
    sql = """
        SELECT notification_id, title, message, category, reference_type, reference_id, is_read, created_at
        FROM notifications
        WHERE user_id = %s
    """
    if unread_only:
        sql += " AND is_read = 0"
    sql += " ORDER BY created_at DESC, notification_id DESC LIMIT %s"
    return fetch_all(sql, (user["user_id"], int(limit)))


def get_unread_count(user: dict) -> int:
    require_role(user, {"customer", "supplier", "delivery_staff", "admin"})
    row = fetch_one(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = %s AND is_read = 0",
        (user["user_id"],),
    )
    return int(row["cnt"]) if row else 0


def mark_notification_read(user: dict, notification_id: int) -> None:
    require_role(user, {"customer", "supplier", "delivery_staff", "admin"})
    row = fetch_one(
        "SELECT user_id FROM notifications WHERE notification_id = %s",
        (notification_id,),
    )
    if not row:
        raise ValueError("Notification not found.")
    check_ownership(row["user_id"], user["user_id"], "Cannot modify another user's notification.")
    execute("UPDATE notifications SET is_read = 1 WHERE notification_id = %s", (notification_id,))


def mark_all_read(user: dict) -> None:
    require_role(user, {"customer", "supplier", "delivery_staff", "admin"})
    execute("UPDATE notifications SET is_read = 1 WHERE user_id = %s AND is_read = 0", (user["user_id"],))

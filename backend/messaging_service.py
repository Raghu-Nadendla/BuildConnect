"""Direct customer-supplier in-app messaging service."""

from __future__ import annotations

from typing import List, Optional

from backend.notification_service import create_notification
from database.connection import execute, fetch_all, fetch_one
from utils.security import require_role
from utils.validators import validate_non_empty


def list_messageable_contacts(user: dict) -> List[dict]:
    require_role(user, {"customer", "supplier", "admin"})
    uid = user["user_id"]
    if user["role"] == "customer":
        return fetch_all(
            """
            SELECT u.user_id, u.full_name, s.business_name AS display_name, u.role, s.city
            FROM suppliers s
            JOIN users u ON u.user_id = s.user_id
            WHERE u.is_active = 1 AND s.verification_status = 'approved'
            ORDER BY s.business_name ASC
            """
        )
    elif user["role"] == "supplier":
        return fetch_all(
            """
            SELECT DISTINCT u.user_id, u.full_name,
                   COALESCE(c.company_or_project_name, u.full_name) AS display_name,
                   u.role, COALESCE(c.default_city, '') AS city
            FROM users u
            LEFT JOIN customers c ON c.user_id = u.user_id
            WHERE u.is_active = 1 AND u.user_id != %s AND u.role IN ('customer', 'admin')
            ORDER BY u.full_name ASC
            """,
            (uid,),
        )
    return fetch_all(
        "SELECT user_id, full_name, full_name AS display_name, role, '' AS city FROM users WHERE is_active = 1 AND user_id != %s",
        (uid,),
    )


def list_conversations(user: dict) -> List[dict]:
    require_role(user, {"customer", "supplier", "delivery_staff", "admin"})
    uid = user["user_id"]
    return fetch_all(
        """
        SELECT partner.user_id, partner.full_name, partner.role,
               COALESCE(s.business_name, c.company_or_project_name, partner.full_name) AS display_name,
               MAX(m.created_at) AS last_message_at,
               SUM(CASE WHEN m.recipient_user_id = %s AND m.is_read = 0 THEN 1 ELSE 0 END) AS unread_count
        FROM messages m
        JOIN users partner ON partner.user_id = CASE WHEN m.sender_user_id = %s THEN m.recipient_user_id ELSE m.sender_user_id END
        LEFT JOIN suppliers s ON s.user_id = partner.user_id
        LEFT JOIN customers c ON c.user_id = partner.user_id
        WHERE m.sender_user_id = %s OR m.recipient_user_id = %s
        GROUP BY partner.user_id, partner.full_name, partner.role, display_name
        ORDER BY last_message_at DESC
        """,
        (uid, uid, uid, uid),
    )


def get_thread(user: dict, other_user_id: int) -> List[dict]:
    require_role(user, {"customer", "supplier", "delivery_staff", "admin"})
    uid = user["user_id"]
    rows = fetch_all(
        """
        SELECT m.*, su.full_name AS sender_name, ru.full_name AS recipient_name
        FROM messages m
        JOIN users su ON su.user_id = m.sender_user_id
        JOIN users ru ON ru.user_id = m.recipient_user_id
        WHERE (m.sender_user_id = %s AND m.recipient_user_id = %s)
           OR (m.sender_user_id = %s AND m.recipient_user_id = %s)
        ORDER BY m.created_at ASC, m.message_id ASC
        """,
        (uid, other_user_id, other_user_id, uid),
    )
    execute(
        "UPDATE messages SET is_read = 1 WHERE sender_user_id = %s AND recipient_user_id = %s AND is_read = 0",
        (other_user_id, uid),
    )
    return rows


def send_message(
    user: dict,
    recipient_user_id: int,
    body: str,
    subject: str = "",
    context_type: str = "general",
    context_id: Optional[int] = None,
) -> int:
    require_role(user, {"customer", "supplier", "delivery_staff", "admin"})
    if int(recipient_user_id) == int(user["user_id"]):
        raise ValueError("Cannot send a message to yourself.")
    if context_type not in {"general", "product", "rfq", "order"}:
        context_type = "general"

    recipient = fetch_one("SELECT user_id, is_active FROM users WHERE user_id = %s", (recipient_user_id,))
    if not recipient or not recipient["is_active"]:
        raise ValueError("Recipient user does not exist or is inactive.")

    c_body = validate_non_empty(body, "Message", 2000)
    mid, _ = execute(
        """
        INSERT INTO messages (sender_user_id, recipient_user_id, context_type, context_id, subject, body, is_read)
        VALUES (%s, %s, %s, %s, %s, %s, 0)
        """,
        (
            user["user_id"],
            int(recipient_user_id),
            context_type,
            context_id,
            (subject or "").strip()[:160] or None,
            c_body,
        ),
    )
    create_notification(
        int(recipient_user_id),
        f"New Message from {user['full_name']}",
        c_body[:140],
        category="message",
        reference_type="message",
        reference_id=mid,
    )
    return mid

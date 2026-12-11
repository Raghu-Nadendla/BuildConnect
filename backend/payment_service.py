"""Payment history and invoice retrieval service."""

from __future__ import annotations

from typing import List

from backend.order_service import get_order_details
from database.connection import fetch_all
from utils.security import require_role


def list_customer_payments(user: dict) -> List[dict]:
    require_role(user, {"customer"})
    return fetch_all(
        """
        SELECT p.*, o.order_number, o.order_status, s.business_name AS supplier_name,
               inv.invoice_number
        FROM payments p
        JOIN orders o ON o.order_id = p.order_id
        JOIN suppliers s ON s.supplier_id = o.supplier_id
        LEFT JOIN invoices inv ON inv.order_id = o.order_id
        WHERE p.customer_id = %s
        ORDER BY p.created_at DESC, p.payment_id DESC
        """,
        (user["customer_id"],),
    )


def get_invoice_bundle(user: dict, order_id: int) -> dict:
    """Return authorized invoice, order, items, and payment data for PDF generation."""
    details = get_order_details(user, order_id)
    if not details.get("invoice"):
        raise ValueError("Invoice has not been generated for this order.")
    return details

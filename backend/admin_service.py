"""Administrator platform management, approvals, moderation, audit logging, and reporting service."""

from __future__ import annotations

from typing import List, Optional

from backend.notification_service import create_notification
from database.connection import db_transaction, execute, fetch_all, fetch_one
from utils.security import hash_password, require_role
from utils.validators import (
    validate_email,
    validate_indian_mobile,
    validate_non_empty,
    validate_password_strength,
    validate_positive_decimal,
)


def _log_audit(actor_user_id: int, action: str, entity_type: str, entity_id: Optional[int], details: str, conn=None) -> None:
    sql = """
        INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details)
        VALUES (%s, %s, %s, %s, %s)
    """
    params = (actor_user_id, action[:100], entity_type[:60], entity_id, details)
    if conn is not None:
        cur = conn.cursor()
        try:
            cur.execute(sql, params)
        finally:
            cur.close()
    else:
        execute(sql, params)


def get_platform_kpis(user: dict) -> dict:
    require_role(user, {"admin"})
    row = fetch_one(
        """
        SELECT
          (SELECT COUNT(*) FROM customers) AS total_customers,
          (SELECT COUNT(*) FROM suppliers) AS total_suppliers,
          (SELECT COUNT(*) FROM suppliers WHERE verification_status = 'approved') AS verified_suppliers,
          (SELECT COUNT(*) FROM suppliers WHERE verification_status = 'pending') AS pending_suppliers,
          (SELECT COUNT(*) FROM products WHERE is_active = 1) AS total_products,
          (SELECT COUNT(*) FROM orders) AS total_orders,
          (SELECT COUNT(*) FROM quotation_requests) AS total_quotations,
          (SELECT COUNT(*) FROM deliveries WHERE delivery_status = 'Delivered') AS completed_deliveries,
          (SELECT COALESCE(SUM(platform_commission), 0) FROM orders WHERE order_status != 'cancelled') AS platform_commission_revenue,
          (SELECT COALESCE(SUM(total_amount), 0) FROM orders WHERE order_status != 'cancelled') AS gmv_total,
          (SELECT COUNT(*) FROM complaints WHERE status IN ('open', 'in_review')) AS open_complaints
        """
    )
    return row or {}


def list_all_users(user: dict, role_filter: Optional[str] = None) -> List[dict]:
    require_role(user, {"admin"})
    sql = "SELECT user_id, full_name, email, mobile, role, is_active, last_login_at, created_at FROM users"
    params: list = []
    if role_filter and role_filter != "All":
        sql += " WHERE role = %s"
        params.append(role_filter)
    sql += " ORDER BY created_at DESC, user_id DESC"
    return fetch_all(sql, params)


def toggle_user_active(user: dict, target_user_id: int, is_active: bool) -> None:
    require_role(user, {"admin"})
    if int(target_user_id) == int(user["user_id"]) and not is_active:
        raise ValueError("You cannot deactivate your own active administrator account.")
    target = fetch_one("SELECT user_id, email, role FROM users WHERE user_id = %s", (target_user_id,))
    if not target:
        raise ValueError("User not found.")

    execute("UPDATE users SET is_active = %s WHERE user_id = %s", (1 if is_active else 0, target_user_id))
    _log_audit(
        user["user_id"],
        "USER_ACTIVATED" if is_active else "USER_DEACTIVATED",
        "user",
        target_user_id,
        f"Changed active status of {target['email']} ({target['role']}) to {is_active}.",
    )


def create_delivery_staff_account(
    user: dict,
    full_name: str,
    email: str,
    mobile: str,
    password: str,
    vehicle_type: str,
    vehicle_number: str,
    service_city: str,
    supplier_id: Optional[int] = None,
    license_number: Optional[str] = None,
) -> int:
    """Admin-only creation of delivery staff accounts."""
    require_role(user, {"admin"})
    c_name = validate_non_empty(full_name, "Full name", 120)
    c_email = validate_email(email)
    c_mobile = validate_indian_mobile(mobile)
    validate_password_strength(password, password)
    c_vtype = validate_non_empty(vehicle_type, "Vehicle type", 80)
    c_vnum = validate_non_empty(vehicle_number, "Vehicle number", 30).upper()
    c_city = validate_non_empty(service_city, "Service city", 80)

    dup = fetch_one("SELECT user_id FROM users WHERE email = %s OR mobile = %s", (c_email, c_mobile))
    if dup:
        raise ValueError("A user with this email or mobile already exists.")

    pw_hash = hash_password(password)
    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO users (full_name, email, mobile, password_hash, role, is_active, email_verified)
                VALUES (%s, %s, %s, %s, 'delivery_staff', 1, 1)
                """,
                (c_name, c_email, c_mobile, pw_hash),
            )
            uid = cur.lastrowid
            cur.execute(
                """
                INSERT INTO delivery_staff (user_id, supplier_id, vehicle_type, vehicle_number, license_number, service_city, is_available)
                VALUES (%s, %s, %s, %s, %s, %s, 1)
                """,
                (uid, supplier_id, c_vtype, c_vnum, (license_number or "").strip() or None, c_city),
            )
            ds_id = cur.lastrowid
            _log_audit(
                user["user_id"],
                "DELIVERY_STAFF_CREATED",
                "delivery_staff",
                ds_id,
                f"Created delivery staff {c_name} ({c_vnum}, {c_city}).",
                conn=conn,
            )
            return ds_id
        finally:
            cur.close()


def list_suppliers_admin(user: dict, status_filter: Optional[str] = None) -> List[dict]:
    require_role(user, {"admin"})
    sql = """
        SELECT s.*, u.full_name AS owner_name, u.email, u.mobile, u.is_active,
               sp.plan_name
        FROM suppliers s
        JOIN users u ON u.user_id = s.user_id
        LEFT JOIN subscriptions sub ON sub.supplier_id = s.supplier_id AND sub.status = 'active'
        LEFT JOIN subscription_plans sp ON sp.plan_id = sub.plan_id
    """
    params: list = []
    if status_filter and status_filter != "All":
        sql += " WHERE s.verification_status = %s"
        params.append(status_filter)
    sql += " ORDER BY (s.verification_status = 'pending') DESC, s.created_at DESC"
    return fetch_all(sql, params)


def review_supplier_verification(user: dict, supplier_id: int, decision: str, reason: str = "") -> None:
    require_role(user, {"admin"})
    if decision not in ("approved", "rejected"):
        raise ValueError("Decision must be 'approved' or 'rejected'.")
    sup = fetch_one("SELECT supplier_id, user_id, business_name FROM suppliers WHERE supplier_id = %s", (supplier_id,))
    if not sup:
        raise ValueError("Supplier not found.")

    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                UPDATE suppliers
                SET verification_status = %s, verified_by_admin_id = %s, verified_at = NOW(), rejection_reason = %s
                WHERE supplier_id = %s
                """,
                (decision, user["user_id"], (reason or "").strip()[:255] or None, supplier_id),
            )
            create_notification(
                sup["user_id"],
                f"Supplier Verification {decision.title()}",
                f"Your business '{sup['business_name']}' was {decision}. {reason}".strip(),
                category="verification",
                reference_type="supplier",
                reference_id=supplier_id,
                conn=conn,
            )
            _log_audit(
                user["user_id"],
                f"SUPPLIER_{decision.upper()}",
                "supplier",
                supplier_id,
                f"Supplier '{sup['business_name']}' marked {decision}. {reason}".strip(),
                conn=conn,
            )
        finally:
            cur.close()


def toggle_supplier_featured(user: dict, supplier_id: int, is_featured: bool) -> None:
    require_role(user, {"admin"})
    execute("UPDATE suppliers SET is_featured = %s WHERE supplier_id = %s", (1 if is_featured else 0, supplier_id))
    _log_audit(user["user_id"], "SUPPLIER_FEATURED_TOGGLE", "supplier", supplier_id, f"Featured={is_featured}")


def create_or_update_category(
    user: dict,
    name: str,
    description: str,
    default_unit: str,
    default_gst_percent,
    is_active: bool = True,
    category_id: Optional[int] = None,
) -> int:
    require_role(user, {"admin"})
    c_name = validate_non_empty(name, "Category name", 100)
    c_unit = validate_non_empty(default_unit, "Default unit", 40)
    gst = validate_positive_decimal(default_gst_percent, "Default GST %", 0.0, allow_zero=True)
    slug = c_name.lower().replace("&", "and").replace(" ", "-")

    if category_id:
        execute(
            """
            UPDATE categories
            SET name=%s, description=%s, default_unit=%s, default_gst_percent=%s, is_active=%s
            WHERE category_id=%s
            """,
            (c_name, (description or "").strip(), c_unit, str(gst), 1 if is_active else 0, category_id),
        )
        _log_audit(user["user_id"], "CATEGORY_UPDATED", "category", category_id, f"Updated category {c_name}")
        return category_id

    cid, _ = execute(
        """
        INSERT INTO categories (name, slug, description, image_path, default_unit, default_gst_percent, is_active)
        VALUES (%s, %s, %s, 'assets/images/default_product.png', %s, %s, %s)
        """,
        (c_name, slug, (description or "").strip(), c_unit, str(gst), 1 if is_active else 0),
    )
    _log_audit(user["user_id"], "CATEGORY_CREATED", "category", cid, f"Created category {c_name}")
    return cid


def list_all_orders_admin(user: dict, status_filter: Optional[str] = None) -> List[dict]:
    require_role(user, {"admin"})
    sql = """
        SELECT o.*, cu.full_name AS customer_name, s.business_name AS supplier_name,
               d.delivery_status, p.payment_method
        FROM orders o
        JOIN customers c ON c.customer_id = o.customer_id
        JOIN users cu ON cu.user_id = c.user_id
        JOIN suppliers s ON s.supplier_id = o.supplier_id
        LEFT JOIN deliveries d ON d.order_id = o.order_id
        LEFT JOIN payments p ON p.order_id = o.order_id
    """
    params: list = []
    if status_filter and status_filter != "All":
        sql += " WHERE o.order_status = %s"
        params.append(status_filter)
    sql += " ORDER BY o.created_at DESC, o.order_id DESC"
    return fetch_all(sql, params)


def list_all_complaints(user: dict) -> List[dict]:
    require_role(user, {"admin"})
    return fetch_all(
        """
        SELECT cp.*, u.full_name AS raised_by, u.role AS raised_role,
               o.order_number, s.business_name AS supplier_name
        FROM complaints cp
        JOIN users u ON u.user_id = cp.user_id
        LEFT JOIN orders o ON o.order_id = cp.order_id
        LEFT JOIN suppliers s ON s.supplier_id = cp.supplier_id
        ORDER BY (cp.status IN ('open', 'in_review')) DESC, cp.created_at DESC
        """
    )


def resolve_complaint(user: dict, complaint_id: int, status: str, admin_response: str) -> None:
    require_role(user, {"admin"})
    if status not in ("open", "in_review", "resolved", "closed"):
        raise ValueError("Invalid complaint status.")
    execute(
        """
        UPDATE complaints
        SET status = %s, admin_response = %s, resolved_by_admin_id = %s
        WHERE complaint_id = %s
        """,
        (status, (admin_response or "").strip(), user["user_id"], complaint_id),
    )
    _log_audit(user["user_id"], "COMPLAINT_UPDATED", "complaint", complaint_id, f"Status={status}")


def list_all_reviews_admin(user: dict) -> List[dict]:
    require_role(user, {"admin"})
    return fetch_all(
        """
        SELECT r.*, u.full_name AS customer_name, s.business_name AS supplier_name, o.order_number
        FROM reviews r
        JOIN customers c ON c.customer_id = r.customer_id
        JOIN users u ON u.user_id = c.user_id
        JOIN suppliers s ON s.supplier_id = r.supplier_id
        JOIN orders o ON o.order_id = r.order_id
        ORDER BY r.created_at DESC
        """
    )


def moderate_review(user: dict, review_id: int, is_approved: bool) -> None:
    require_role(user, {"admin"})
    rev = fetch_one("SELECT supplier_id FROM reviews WHERE review_id = %s", (review_id,))
    if not rev:
        raise ValueError("Review not found.")
    with db_transaction() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                "UPDATE reviews SET is_approved = %s, moderated_by_admin_id = %s WHERE review_id = %s",
                (1 if is_approved else 0, user["user_id"], review_id),
            )
            cur.execute(
                "SELECT COALESCE(AVG(overall_rating), 0) AS avg_r, COUNT(*) AS cnt FROM reviews WHERE supplier_id = %s AND is_approved = 1",
                (rev["supplier_id"],),
            )
            agg = cur.fetchone()
            cur.execute(
                "UPDATE suppliers SET rating_avg = %s, rating_count = %s WHERE supplier_id = %s",
                (round(float(agg["avg_r"]), 2), int(agg["cnt"]), rev["supplier_id"]),
            )
            _log_audit(user["user_id"], "REVIEW_MODERATED", "review", review_id, f"Approved={is_approved}", conn=conn)
        finally:
            cur.close()


def list_subscription_plans_admin(user: dict) -> List[dict]:
    require_role(user, {"admin"})
    return fetch_all("SELECT * FROM subscription_plans ORDER BY monthly_price ASC")


def update_subscription_plan(
    user: dict,
    plan_id: int,
    monthly_price,
    commission_percent,
    max_products: int,
    featured_listing: bool,
    is_active: bool,
) -> None:
    require_role(user, {"admin"})
    price = validate_positive_decimal(monthly_price, "Monthly price", 0.0, allow_zero=True)
    comm = validate_positive_decimal(commission_percent, "Commission %", 0.0, allow_zero=True)
    execute(
        """
        UPDATE subscription_plans
        SET monthly_price=%s, commission_percent=%s, max_products=%s, featured_listing=%s, is_active=%s
        WHERE plan_id=%s
        """,
        (str(price), str(comm), int(max_products), 1 if featured_listing else 0, 1 if is_active else 0, plan_id),
    )
    _log_audit(user["user_id"], "PLAN_UPDATED", "subscription_plan", plan_id, f"Price=₹{price}, Comm={comm}%")


def list_audit_logs(user: dict, limit: int = 150) -> List[dict]:
    require_role(user, {"admin"})
    return fetch_all(
        """
        SELECT a.*, u.full_name AS actor_name, u.email AS actor_email
        FROM audit_logs a
        LEFT JOIN users u ON u.user_id = a.actor_user_id
        ORDER BY a.created_at DESC, a.audit_id DESC
        LIMIT %s
        """,
        (int(limit),),
    )


def get_admin_reports(user: dict) -> dict:
    require_role(user, {"admin"})
    by_city = fetch_all(
        """
        SELECT site_city AS city, COUNT(*) AS orders_count, COALESCE(SUM(total_amount), 0) AS total_gmv
        FROM orders
        WHERE order_status != 'cancelled'
        GROUP BY site_city
        ORDER BY total_gmv DESC
        """
    )
    by_category = fetch_all(
        """
        SELECT c.name AS category_name, COALESCE(SUM(oi.line_total), 0) AS sales_amount,
               COALESCE(SUM(oi.quantity), 0) AS total_units
        FROM order_items oi
        JOIN orders o ON o.order_id = oi.order_id
        LEFT JOIN products p ON p.product_id = oi.product_id
        LEFT JOIN categories c ON c.category_id = p.category_id
        WHERE o.order_status != 'cancelled'
        GROUP BY c.name
        ORDER BY sales_amount DESC
        """
    )
    supplier_perf = fetch_all(
        """
        SELECT s.business_name, s.city, s.verification_status, s.rating_avg,
               COUNT(o.order_id) AS order_count,
               COALESCE(SUM(CASE WHEN o.order_status != 'cancelled' THEN o.total_amount ELSE 0 END), 0) AS gmv,
               COALESCE(SUM(CASE WHEN o.order_status != 'cancelled' THEN o.platform_commission ELSE 0 END), 0) AS commission
        FROM suppliers s
        LEFT JOIN orders o ON o.supplier_id = s.supplier_id
        GROUP BY s.supplier_id, s.business_name, s.city, s.verification_status, s.rating_avg
        ORDER BY gmv DESC
        """
    )
    return {
        "by_city": by_city,
        "by_category": by_category,
        "supplier_performance": supplier_perf,
    }

"""Supplier discovery, profile management, subscriptions, and analytics service."""

from __future__ import annotations

from typing import List, Optional

from database.connection import db_transaction, execute, fetch_all, fetch_one
from utils.helpers import haversine_km
from utils.security import require_role
from utils.validators import validate_gstin, validate_non_empty, validate_pincode, validate_positive_decimal


def list_public_suppliers(
    state: Optional[str] = None,
    city: Optional[str] = None,
    area: Optional[str] = None,
    pincode: Optional[str] = None,
    search: Optional[str] = None,
    min_rating: float = 0.0,
    delivery_only: bool = False,
    verified_only: bool = True,
    featured_only: bool = False,
    customer_lat: Optional[float] = None,
    customer_lon: Optional[float] = None,
    max_distance_km: Optional[float] = None,
) -> List[dict]:
    sql = """
        SELECT s.supplier_id, s.user_id, s.business_name, s.description, s.gstin,
               s.logo_path, s.logo_data, s.logo_mime,
               s.address_line, s.area, s.city, s.state, s.pincode,
               s.latitude, s.longitude, s.service_locations, s.working_hours,
               s.delivery_available, s.base_delivery_charge, s.free_delivery_threshold,
               s.min_order_amount, s.verification_status, s.is_featured,
               s.rating_avg, s.rating_count,
               u.full_name AS owner_name, u.mobile AS owner_mobile,
               (SELECT COUNT(*) FROM products p WHERE p.supplier_id = s.supplier_id AND p.is_active = 1) AS active_products_count
        FROM suppliers s
        JOIN users u ON u.user_id = s.user_id
        WHERE u.is_active = 1
    """
    params: list = []
    if verified_only:
        sql += " AND s.verification_status = 'approved'"
    if featured_only:
        sql += " AND s.is_featured = 1"
    if delivery_only:
        sql += " AND s.delivery_available = 1"
    if min_rating and min_rating > 0:
        sql += " AND s.rating_avg >= %s"
        params.append(float(min_rating))
    if state and state.strip() and state != "All":
        sql += " AND LOWER(s.state) = LOWER(%s)"
        params.append(state.strip())
    if city and city.strip() and city != "All":
        sql += " AND (LOWER(s.city) = LOWER(%s) OR LOWER(COALESCE(s.service_locations,'')) LIKE LOWER(%s))"
        params.extend([city.strip(), f"%{city.strip()}%"])
    if area and area.strip():
        sql += " AND (LOWER(s.area) LIKE LOWER(%s) OR LOWER(COALESCE(s.service_locations,'')) LIKE LOWER(%s))"
        params.extend([f"%{area.strip()}%", f"%{area.strip()}%"])
    if pincode and pincode.strip():
        sql += " AND s.pincode = %s"
        params.append(pincode.strip())
    if search and search.strip():
        like = f"%{search.strip()}%"
        sql += " AND (s.business_name LIKE %s OR s.description LIKE %s OR s.service_locations LIKE %s OR s.city LIKE %s)"
        params.extend([like, like, like, like])

    sql += " ORDER BY s.is_featured DESC, s.rating_avg DESC, s.rating_count DESC, s.business_name ASC"
    rows = fetch_all(sql, params)

    results = []
    for r in rows:
        dist = haversine_km(customer_lat, customer_lon, r.get("latitude"), r.get("longitude"))
        r["distance_km"] = dist
        if max_distance_km is not None and max_distance_km > 0 and dist is not None and dist > max_distance_km:
            continue
        results.append(r)

    if customer_lat is not None and customer_lon is not None:
        results.sort(key=lambda x: (x["distance_km"] is None, x["distance_km"] or 99999, -float(x["rating_avg"] or 0)))
    return results


def get_supplier_public_details(supplier_id: int) -> Optional[dict]:
    return fetch_one(
        """
        SELECT s.*, u.full_name AS owner_name, u.mobile AS owner_mobile, u.email AS owner_email
        FROM suppliers s
        JOIN users u ON u.user_id = s.user_id
        WHERE s.supplier_id = %s AND u.is_active = 1
        """,
        (supplier_id,),
    )


def get_supplier_profile(user: dict) -> dict:
    require_role(user, {"supplier"})
    row = fetch_one(
        """
        SELECT s.*, u.full_name, u.email, u.mobile
        FROM suppliers s
        JOIN users u ON u.user_id = s.user_id
        WHERE s.supplier_id = %s
        """,
        (user["supplier_id"],),
    )
    if not row:
        raise ValueError("Supplier profile not found.")
    return row


def update_supplier_profile(
    user: dict,
    business_name: str,
    description: str,
    gstin: Optional[str],
    address_line: str,
    area: str,
    city: str,
    state: str,
    pincode: str,
    service_locations: str,
    working_hours: str,
    delivery_available: bool,
    base_delivery_charge,
    free_delivery_threshold,
    min_order_amount,
    logo_data: Optional[bytes] = None,
    logo_mime: Optional[str] = None,
) -> None:
    require_role(user, {"supplier"})
    c_biz = validate_non_empty(business_name, "Business name", 180)
    c_addr = validate_non_empty(address_line, "Business address", 255)
    c_area = validate_non_empty(area, "Area", 120)
    c_city = validate_non_empty(city, "City", 80)
    c_state = validate_non_empty(state, "State", 80)
    c_pin = validate_pincode(pincode)
    c_gstin = validate_gstin(gstin)
    del_ch = validate_positive_decimal(base_delivery_charge, "Base delivery charge", 0.0, allow_zero=True)
    free_th = validate_positive_decimal(free_delivery_threshold, "Free delivery threshold", 0.0, allow_zero=True)
    min_ord = validate_positive_decimal(min_order_amount, "Minimum order amount", 0.0, allow_zero=True)

    if c_gstin:
        dup = fetch_one(
            "SELECT supplier_id FROM suppliers WHERE gstin = %s AND supplier_id != %s",
            (c_gstin, user["supplier_id"]),
        )
        if dup:
            raise ValueError("Another supplier is already registered with this GSTIN.")

    if logo_data is not None:
        execute(
            """
            UPDATE suppliers
            SET business_name=%s, description=%s, gstin=%s, address_line=%s, area=%s, city=%s, state=%s,
                pincode=%s, service_locations=%s, working_hours=%s, delivery_available=%s,
                base_delivery_charge=%s, free_delivery_threshold=%s, min_order_amount=%s,
                logo_data=%s, logo_mime=%s
            WHERE supplier_id=%s
            """,
            (
                c_biz,
                (description or "").strip() or None,
                c_gstin,
                c_addr,
                c_area,
                c_city,
                c_state,
                c_pin,
                (service_locations or "").strip() or c_city,
                (working_hours or "Mon-Sat: 08:00 AM - 07:00 PM").strip(),
                1 if delivery_available else 0,
                str(del_ch),
                str(free_th),
                str(min_ord),
                logo_data,
                logo_mime,
                user["supplier_id"],
            ),
        )
    else:
        execute(
            """
            UPDATE suppliers
            SET business_name=%s, description=%s, gstin=%s, address_line=%s, area=%s, city=%s, state=%s,
                pincode=%s, service_locations=%s, working_hours=%s, delivery_available=%s,
                base_delivery_charge=%s, free_delivery_threshold=%s, min_order_amount=%s
            WHERE supplier_id=%s
            """,
            (
                c_biz,
                (description or "").strip() or None,
                c_gstin,
                c_addr,
                c_area,
                c_city,
                c_state,
                c_pin,
                (service_locations or "").strip() or c_city,
                (working_hours or "Mon-Sat: 08:00 AM - 07:00 PM").strip(),
                1 if delivery_available else 0,
                str(del_ch),
                str(free_th),
                str(min_ord),
                user["supplier_id"],
            ),
        )


def list_subscription_plans() -> List[dict]:
    return fetch_all("SELECT * FROM subscription_plans WHERE is_active = 1 ORDER BY monthly_price ASC")


def get_supplier_subscription(user: dict) -> Optional[dict]:
    require_role(user, {"supplier"})
    return fetch_one(
        """
        SELECT sub.*, sp.plan_name, sp.monthly_price, sp.commission_percent, sp.max_products,
               sp.featured_listing, sp.description
        FROM subscriptions sub
        JOIN subscription_plans sp ON sp.plan_id = sub.plan_id
        WHERE sub.supplier_id = %s
        ORDER BY sub.subscription_id DESC LIMIT 1
        """,
        (user["supplier_id"],),
    )


def switch_simulated_subscription(user: dict, plan_id: int) -> None:
    """Demonstration subscription switch without collecting live payment."""
    require_role(user, {"supplier"})
    plan = fetch_one("SELECT * FROM subscription_plans WHERE plan_id = %s AND is_active = 1", (plan_id,))
    if not plan:
        raise ValueError("Subscription plan not found.")

    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                "UPDATE subscriptions SET status = 'cancelled' WHERE supplier_id = %s AND status = 'active'",
                (user["supplier_id"],),
            )
            cur.execute(
                """
                INSERT INTO subscriptions (supplier_id, plan_id, status, start_date, end_date, is_simulated)
                VALUES (%s, %s, 'active', CURDATE(), DATE_ADD(CURDATE(), INTERVAL 30 DAY), 1)
                """,
                (user["supplier_id"], plan_id),
            )
            cur.execute(
                "UPDATE suppliers SET is_featured = %s WHERE supplier_id = %s",
                (1 if plan["featured_listing"] else 0, user["supplier_id"]),
            )
        finally:
            cur.close()


def get_supplier_sales_analytics(user: dict) -> dict:
    require_role(user, {"supplier"})
    sid = user["supplier_id"]

    totals = fetch_one(
        """
        SELECT COUNT(*) AS total_orders,
               COALESCE(SUM(CASE WHEN order_status != 'cancelled' THEN total_amount ELSE 0 END), 0) AS total_revenue,
               COALESCE(SUM(CASE WHEN order_status = 'delivered' THEN total_amount ELSE 0 END), 0) AS delivered_revenue,
               SUM(CASE WHEN order_status IN ('pending','confirmed','preparing','dispatched','in_transit') THEN 1 ELSE 0 END) AS active_orders
        FROM orders
        WHERE supplier_id = %s
        """,
        (sid,),
    )
    daily_sales = fetch_all(
        """
        SELECT DATE(created_at) AS sale_date,
               COUNT(*) AS order_count,
               COALESCE(SUM(total_amount), 0) AS revenue
        FROM orders
        WHERE supplier_id = %s AND order_status != 'cancelled'
        GROUP BY DATE(created_at)
        ORDER BY sale_date ASC
        """,
        (sid,),
    )
    monthly_sales = fetch_all(
        """
        SELECT DATE_FORMAT(created_at, '%Y-%m') AS sale_month,
               COUNT(*) AS order_count,
               COALESCE(SUM(total_amount), 0) AS revenue
        FROM orders
        WHERE supplier_id = %s AND order_status != 'cancelled'
        GROUP BY DATE_FORMAT(created_at, '%Y-%m')
        ORDER BY sale_month ASC
        """,
        (sid,),
    )
    best_selling = fetch_all(
        """
        SELECT oi.product_name, oi.unit,
               SUM(oi.quantity) AS total_qty,
               SUM(oi.line_total) AS total_sales
        FROM order_items oi
        JOIN orders o ON o.order_id = oi.order_id
        WHERE o.supplier_id = %s AND o.order_status != 'cancelled'
        GROUP BY oi.product_name, oi.unit
        ORDER BY total_sales DESC
        LIMIT 10
        """,
        (sid,),
    )
    quote_stats = fetch_one(
        """
        SELECT COUNT(*) AS total_quotes,
               SUM(CASE WHEN status IN ('accepted','converted') THEN 1 ELSE 0 END) AS won_quotes
        FROM quotations
        WHERE supplier_id = %s
        """,
        (sid,),
    )
    rating_info = fetch_one(
        "SELECT rating_avg, rating_count FROM suppliers WHERE supplier_id = %s",
        (sid,),
    )
    total_q = int(quote_stats["total_quotes"]) if quote_stats and quote_stats["total_quotes"] else 0
    won_q = int(quote_stats["won_quotes"]) if quote_stats and quote_stats["won_quotes"] else 0
    conv_rate = round((won_q / total_q) * 100, 1) if total_q > 0 else 0.0

    return {
        "totals": totals or {"total_orders": 0, "total_revenue": 0, "delivered_revenue": 0, "active_orders": 0},
        "daily_sales": daily_sales,
        "monthly_sales": monthly_sales,
        "best_selling": best_selling,
        "quotation_stats": {"total": total_q, "won": won_q, "conversion_rate": conv_rate},
        "rating_avg": float(rating_info["rating_avg"]) if rating_info else 0.0,
        "rating_count": int(rating_info["rating_count"]) if rating_info else 0,
    }

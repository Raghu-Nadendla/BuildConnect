"""Product catalog and supplier product CRUD service."""

from __future__ import annotations

from typing import List, Optional

from database.connection import db_transaction, execute, fetch_all, fetch_one
from utils.security import check_ownership, require_role
from utils.validators import validate_non_empty, validate_positive_decimal


def list_categories(active_only: bool = True) -> List[dict]:
    sql = """
        SELECT category_id, name, slug, description, image_path, default_unit, default_gst_percent, display_order, is_active
        FROM categories
    """
    if active_only:
        sql += " WHERE is_active = 1"
    sql += " ORDER BY display_order ASC, name ASC"
    return fetch_all(sql)


def list_public_products(
    category_id: Optional[int] = None,
    supplier_id: Optional[int] = None,
    search: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    area: Optional[str] = None,
    pincode: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    in_stock_only: bool = False,
    delivery_only: bool = False,
    popular_only: bool = False,
    verified_only: bool = True,
) -> List[dict]:
    sql = """
        SELECT p.product_id, p.supplier_id, p.category_id, p.sku, p.name, p.brand, p.grade,
               p.specifications, p.description, p.unit, p.unit_price, p.gst_percent,
               p.min_order_qty, p.bulk_min_qty, p.bulk_discount_percent,
               p.image_path, p.image_data, p.image_mime, p.is_popular, p.is_active,
               c.name AS category_name, c.image_path AS category_image_path,
               s.business_name AS supplier_name, s.city AS supplier_city, s.state AS supplier_state,
               s.area AS supplier_area, s.pincode AS supplier_pincode,
               s.verification_status, s.delivery_available, s.base_delivery_charge,
               s.free_delivery_threshold, s.rating_avg, s.rating_count, s.is_featured,
               COALESCE(i.available_qty, 0) AS available_qty,
               COALESCE(i.reorder_level, 0) AS reorder_level
        FROM products p
        JOIN categories c ON c.category_id = p.category_id
        JOIN suppliers s ON s.supplier_id = p.supplier_id
        JOIN users u ON u.user_id = s.user_id
        LEFT JOIN inventory i ON i.product_id = p.product_id
        WHERE p.is_active = 1 AND c.is_active = 1 AND u.is_active = 1
    """
    params: list = []
    if verified_only:
        sql += " AND s.verification_status = 'approved'"
    if category_id:
        sql += " AND p.category_id = %s"
        params.append(int(category_id))
    if supplier_id:
        sql += " AND p.supplier_id = %s"
        params.append(int(supplier_id))
    if search and search.strip():
        like = f"%{search.strip()}%"
        sql += " AND (p.name LIKE %s OR p.brand LIKE %s OR p.grade LIKE %s OR p.description LIKE %s OR c.name LIKE %s OR s.business_name LIKE %s)"
        params.extend([like, like, like, like, like, like])
    if state and state.strip() and state != "All":
        sql += " AND LOWER(s.state) = LOWER(%s)"
        params.append(state.strip())
    if city and city.strip() and city != "All":
        sql += " AND (LOWER(s.city) = LOWER(%s) OR LOWER(COALESCE(s.service_locations, '')) LIKE LOWER(%s))"
        params.extend([city.strip(), f"%{city.strip()}%"])
    if area and area.strip():
        sql += " AND (LOWER(s.area) LIKE LOWER(%s) OR LOWER(COALESCE(s.service_locations, '')) LIKE LOWER(%s))"
        params.extend([f"%{area.strip()}%", f"%{area.strip()}%"])
    if pincode and pincode.strip():
        sql += " AND s.pincode = %s"
        params.append(pincode.strip())
    if min_price is not None and min_price > 0:
        sql += " AND p.unit_price >= %s"
        params.append(float(min_price))
    if max_price is not None and max_price > 0:
        sql += " AND p.unit_price <= %s"
        params.append(float(max_price))
    if in_stock_only:
        sql += " AND COALESCE(i.available_qty, 0) > 0"
    if delivery_only:
        sql += " AND s.delivery_available = 1"
    if popular_only:
        sql += " AND p.is_popular = 1"

    sql += " ORDER BY s.is_featured DESC, p.is_popular DESC, s.rating_avg DESC, p.unit_price ASC"
    return fetch_all(sql, params)


def get_product_details(product_id: int) -> Optional[dict]:
    return fetch_one(
        """
        SELECT p.*, c.name AS category_name, c.image_path AS category_image_path,
               s.business_name AS supplier_name, s.user_id AS supplier_user_id,
               s.city AS supplier_city, s.state AS supplier_state, s.area AS supplier_area,
               s.pincode AS supplier_pincode, s.verification_status, s.delivery_available,
               s.base_delivery_charge, s.free_delivery_threshold, s.min_order_amount,
               s.rating_avg, s.rating_count,
               COALESCE(i.available_qty, 0) AS available_qty, COALESCE(i.reserved_qty, 0) AS reserved_qty
        FROM products p
        JOIN categories c ON c.category_id = p.category_id
        JOIN suppliers s ON s.supplier_id = p.supplier_id
        LEFT JOIN inventory i ON i.product_id = p.product_id
        WHERE p.product_id = %s
        """,
        (product_id,),
    )


def list_supplier_products(user: dict, include_inactive: bool = True) -> List[dict]:
    require_role(user, {"supplier"})
    sql = """
        SELECT p.*, c.name AS category_name, c.image_path AS category_image_path,
               COALESCE(i.available_qty, 0) AS available_qty,
               COALESCE(i.reserved_qty, 0) AS reserved_qty,
               COALESCE(i.reorder_level, 0) AS reorder_level
        FROM products p
        JOIN categories c ON c.category_id = p.category_id
        LEFT JOIN inventory i ON i.product_id = p.product_id
        WHERE p.supplier_id = %s
    """
    if not include_inactive:
        sql += " AND p.is_active = 1"
    sql += " ORDER BY p.is_active DESC, p.created_at DESC"
    return fetch_all(sql, (user["supplier_id"],))


def create_product(
    user: dict,
    category_id: int,
    name: str,
    brand: str,
    grade: str,
    specifications: str,
    description: str,
    unit: str,
    unit_price,
    gst_percent,
    min_order_qty,
    bulk_min_qty,
    bulk_discount_percent,
    initial_stock,
    reorder_level=25,
    warehouse_location: str = "",
    sku: Optional[str] = None,
    image_data: Optional[bytes] = None,
    image_mime: Optional[str] = None,
) -> int:
    require_role(user, {"supplier"})
    supplier_id = user["supplier_id"]

    # Check subscription product cap
    plan = fetch_one(
        """
        SELECT sp.max_products, sp.plan_name
        FROM subscriptions sub
        JOIN subscription_plans sp ON sp.plan_id = sub.plan_id
        WHERE sub.supplier_id = %s AND sub.status = 'active'
        ORDER BY sub.subscription_id DESC LIMIT 1
        """,
        (supplier_id,),
    )
    if plan:
        cnt = fetch_one("SELECT COUNT(*) AS cnt FROM products WHERE supplier_id = %s", (supplier_id,))
        if cnt and int(cnt["cnt"]) >= int(plan["max_products"]):
            raise ValueError(
                f"You have reached the product limit ({plan['max_products']}) for your {plan['plan_name']}."
            )

    clean_name = validate_non_empty(name, "Product name", 180)
    clean_brand = validate_non_empty(brand, "Brand", 100)
    clean_unit = validate_non_empty(unit, "Unit", 40)
    price = validate_positive_decimal(unit_price, "Unit price", 0.0)
    gst = validate_positive_decimal(gst_percent, "GST %", 0.0, allow_zero=True)
    moq = validate_positive_decimal(min_order_qty, "Minimum order quantity", 0.0)
    bulk_qty = validate_positive_decimal(bulk_min_qty, "Bulk discount minimum qty", 0.0, allow_zero=True)
    bulk_disc = validate_positive_decimal(bulk_discount_percent, "Bulk discount %", 0.0, allow_zero=True)
    stock = validate_positive_decimal(initial_stock, "Initial stock", 0.0, allow_zero=True)
    reorder = validate_positive_decimal(reorder_level, "Reorder level", 0.0, allow_zero=True)

    cat = fetch_one("SELECT image_path FROM categories WHERE category_id = %s", (category_id,))
    default_img = cat["image_path"] if cat and cat.get("image_path") else "assets/images/default_product.png"

    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO products
                (supplier_id, category_id, sku, name, brand, grade, specifications, description,
                 unit, unit_price, gst_percent, min_order_qty, bulk_min_qty, bulk_discount_percent,
                 image_path, image_data, image_mime, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 1)
                """,
                (
                    supplier_id,
                    int(category_id),
                    (sku or "").strip() or None,
                    clean_name,
                    clean_brand,
                    (grade or "").strip() or None,
                    (specifications or "").strip() or None,
                    (description or "").strip() or None,
                    clean_unit,
                    str(price),
                    str(gst),
                    str(moq),
                    str(bulk_qty),
                    str(bulk_disc),
                    default_img,
                    image_data,
                    image_mime,
                ),
            )
            product_id = cur.lastrowid
            cur.execute(
                """
                INSERT INTO inventory (product_id, available_qty, reserved_qty, reorder_level, warehouse_location)
                VALUES (%s, %s, 0.000, %s, %s)
                """,
                (product_id, str(stock), str(reorder), (warehouse_location or "").strip() or None),
            )
            cur.execute(
                """
                INSERT INTO inventory_transactions
                (product_id, transaction_type, quantity_change, available_after, reserved_after,
                 reference_type, reference_id, notes, created_by_user_id)
                VALUES (%s, 'initial_stock', %s, %s, 0.000, 'product', %s, 'Initial product creation stock', %s)
                """,
                (product_id, str(stock), str(stock), product_id, user["user_id"]),
            )
            return product_id
        finally:
            cur.close()


def update_product(
    user: dict,
    product_id: int,
    category_id: int,
    name: str,
    brand: str,
    grade: str,
    specifications: str,
    description: str,
    unit: str,
    unit_price,
    gst_percent,
    min_order_qty,
    bulk_min_qty,
    bulk_discount_percent,
    image_data: Optional[bytes] = None,
    image_mime: Optional[str] = None,
) -> None:
    require_role(user, {"supplier"})
    existing = fetch_one("SELECT supplier_id FROM products WHERE product_id = %s", (product_id,))
    if not existing:
        raise ValueError("Product not found.")
    check_ownership(existing["supplier_id"], user["supplier_id"], "You can only edit your own products.")

    clean_name = validate_non_empty(name, "Product name", 180)
    clean_brand = validate_non_empty(brand, "Brand", 100)
    clean_unit = validate_non_empty(unit, "Unit", 40)
    price = validate_positive_decimal(unit_price, "Unit price", 0.0)
    gst = validate_positive_decimal(gst_percent, "GST %", 0.0, allow_zero=True)
    moq = validate_positive_decimal(min_order_qty, "Minimum order quantity", 0.0)
    bulk_qty = validate_positive_decimal(bulk_min_qty, "Bulk discount minimum qty", 0.0, allow_zero=True)
    bulk_disc = validate_positive_decimal(bulk_discount_percent, "Bulk discount %", 0.0, allow_zero=True)

    if image_data is not None:
        execute(
            """
            UPDATE products
            SET category_id=%s, name=%s, brand=%s, grade=%s, specifications=%s, description=%s,
                unit=%s, unit_price=%s, gst_percent=%s, min_order_qty=%s, bulk_min_qty=%s,
                bulk_discount_percent=%s, image_data=%s, image_mime=%s
            WHERE product_id=%s
            """,
            (
                int(category_id),
                clean_name,
                clean_brand,
                (grade or "").strip() or None,
                (specifications or "").strip() or None,
                (description or "").strip() or None,
                clean_unit,
                str(price),
                str(gst),
                str(moq),
                str(bulk_qty),
                str(bulk_disc),
                image_data,
                image_mime,
                product_id,
            ),
        )
    else:
        execute(
            """
            UPDATE products
            SET category_id=%s, name=%s, brand=%s, grade=%s, specifications=%s, description=%s,
                unit=%s, unit_price=%s, gst_percent=%s, min_order_qty=%s, bulk_min_qty=%s,
                bulk_discount_percent=%s
            WHERE product_id=%s
            """,
            (
                int(category_id),
                clean_name,
                clean_brand,
                (grade or "").strip() or None,
                (specifications or "").strip() or None,
                (description or "").strip() or None,
                clean_unit,
                str(price),
                str(gst),
                str(moq),
                str(bulk_qty),
                str(bulk_disc),
                product_id,
            ),
        )


def toggle_product_active(user: dict, product_id: int, is_active: bool) -> None:
    require_role(user, {"supplier"})
    existing = fetch_one("SELECT supplier_id FROM products WHERE product_id = %s", (product_id,))
    if not existing:
        raise ValueError("Product not found.")
    check_ownership(existing["supplier_id"], user["supplier_id"], "You can only modify your own products.")
    execute("UPDATE products SET is_active = %s WHERE product_id = %s", (1 if is_active else 0, product_id))

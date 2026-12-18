"""Request for Quotation (RFQ), supplier quoting, comparison, and order conversion service."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from backend.notification_service import create_notification
from backend.order_service import create_order_atomic
from database.connection import db_transaction, fetch_all, fetch_one
from utils.helpers import generate_reference_code
from utils.security import check_ownership, require_role
from utils.validators import validate_non_empty, validate_pincode, validate_positive_decimal

TWO_PLACES = Decimal("0.01")


def create_quotation_request(
    user: dict,
    title: str,
    site_address: str,
    site_city: str,
    site_area: str,
    site_pincode: str,
    required_delivery_date: str,
    notes: str,
    items: List[dict],
    supplier_ids: List[int],
) -> int:
    require_role(user, {"customer"})
    c_title = validate_non_empty(title, "RFQ title", 180)
    c_addr = validate_non_empty(site_address, "Site address", 255)
    c_city = validate_non_empty(site_city, "Site city", 80)
    c_pin = validate_pincode(site_pincode)

    if not items:
        raise ValueError("Please add at least one material requirement to your RFQ.")
    if not supplier_ids:
        raise ValueError("Please select at least one verified supplier.")

    rfq_number = generate_reference_code("RFQ")

    with db_transaction() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                INSERT INTO quotation_requests
                (rfq_number, customer_id, title, site_city, site_area, site_pincode, site_address,
                 required_delivery_date, notes, status)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,'open')
                """,
                (
                    rfq_number,
                    user["customer_id"],
                    c_title,
                    c_city,
                    (site_area or "").strip() or None,
                    c_pin,
                    c_addr,
                    required_delivery_date,
                    (notes or "").strip() or None,
                ),
            )
            rfq_id = cur.lastrowid

            for it in items:
                qty = validate_positive_decimal(it["quantity"], "Quantity", 0.0)
                cur.execute(
                    """
                    INSERT INTO quotation_request_items
                    (rfq_id, category_id, material_name, preferred_brand, required_grade, unit, quantity, specifications)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        rfq_id,
                        int(it["category_id"]),
                        validate_non_empty(it["material_name"], "Material name", 180),
                        (it.get("preferred_brand") or "").strip() or None,
                        (it.get("required_grade") or "").strip() or None,
                        validate_non_empty(it["unit"], "Unit", 40),
                        str(qty),
                        (it.get("specifications") or "").strip() or None,
                    ),
                )

            for sid in set(int(s) for s in supplier_ids):
                cur.execute(
                    "SELECT supplier_id, user_id FROM suppliers WHERE supplier_id = %s AND verification_status = 'approved'",
                    (sid,),
                )
                sup = cur.fetchone()
                if not sup:
                    continue
                cur.execute(
                    "INSERT INTO quotation_recipients (rfq_id, supplier_id, recipient_status) VALUES (%s,%s,'sent')",
                    (rfq_id, sid),
                )
                create_notification(
                    sup["user_id"],
                    "New Bulk Quotation Request",
                    f"Customer requested quotation {rfq_number}: {c_title} ({c_city}).",
                    category="quotation",
                    reference_type="rfq",
                    reference_id=rfq_id,
                    conn=conn,
                )
            return rfq_id
        finally:
            cur.close()


def list_customer_rfqs(user: dict) -> List[dict]:
    require_role(user, {"customer"})
    return fetch_all(
        """
        SELECT r.*,
               (SELECT COUNT(*) FROM quotation_recipients qr WHERE qr.rfq_id = r.rfq_id) AS suppliers_invited,
               (SELECT COUNT(*) FROM quotations q WHERE q.rfq_id = r.rfq_id) AS quotes_received
        FROM quotation_requests r
        WHERE r.customer_id = %s
        ORDER BY r.created_at DESC, r.rfq_id DESC
        """,
        (user["customer_id"],),
    )


def get_rfq_comparison(user: dict, rfq_id: int) -> dict:
    require_role(user, {"customer", "supplier", "admin"})
    rfq = fetch_one("SELECT * FROM quotation_requests WHERE rfq_id = %s", (rfq_id,))
    if not rfq:
        raise ValueError("Quotation request not found.")
    if user["role"] == "customer":
        check_ownership(rfq["customer_id"], user["customer_id"], "Unauthorized access to RFQ.")
    elif user["role"] == "supplier":
        rec = fetch_one(
            "SELECT recipient_id FROM quotation_recipients WHERE rfq_id = %s AND supplier_id = %s",
            (rfq_id, user["supplier_id"]),
        )
        if not rec:
            raise PermissionError("This RFQ was not sent to your supplier account.")

    rfq_items = fetch_all(
        """
        SELECT qri.*, c.name AS category_name
        FROM quotation_request_items qri
        JOIN categories c ON c.category_id = qri.category_id
        WHERE qri.rfq_id = %s
        ORDER BY qri.rfq_item_id ASC
        """,
        (rfq_id,),
    )
    quotations = fetch_all(
        """
        SELECT q.*, s.business_name AS supplier_name, s.city AS supplier_city,
               s.rating_avg, s.rating_count, s.verification_status
        FROM quotations q
        JOIN suppliers s ON s.supplier_id = q.supplier_id
        WHERE q.rfq_id = %s
        ORDER BY q.total_amount ASC
        """,
        (rfq_id,),
    )
    if quotations:
        q_ids = [int(qt["quotation_id"]) for qt in quotations]
        placeholders = ",".join(["%s"] * len(q_ids))
        all_qitems = fetch_all(
            f"SELECT * FROM quotation_items WHERE quotation_id IN ({placeholders}) ORDER BY quotation_item_id ASC",
            q_ids,
        )
        by_qid: dict[int, list] = {}
        for qi in all_qitems:
            by_qid.setdefault(int(qi["quotation_id"]), []).append(qi)
        for qt in quotations:
            qt["items"] = by_qid.get(int(qt["quotation_id"]), [])
    return {"rfq": rfq, "rfq_items": rfq_items, "quotations": quotations}


def list_supplier_rfqs(user: dict) -> List[dict]:
    require_role(user, {"supplier"})
    return fetch_all(
        """
        SELECT r.*, qr.recipient_status, u.full_name AS customer_name,
               q.quotation_id, q.quote_number, q.total_amount AS my_quote_total, q.status AS my_quote_status
        FROM quotation_recipients qr
        JOIN quotation_requests r ON r.rfq_id = qr.rfq_id
        JOIN customers c ON c.customer_id = r.customer_id
        JOIN users u ON u.user_id = c.user_id
        LEFT JOIN quotations q ON q.rfq_id = r.rfq_id AND q.supplier_id = qr.supplier_id
        WHERE qr.supplier_id = %s
        ORDER BY r.created_at DESC
        """,
        (user["supplier_id"],),
    )


def submit_supplier_quotation(
    user: dict,
    rfq_id: int,
    quote_items: List[dict],
    delivery_charge,
    valid_until: str,
    estimated_delivery_date: str,
    terms_and_notes: str = "",
) -> int:
    require_role(user, {"supplier"})
    sid = user["supplier_id"]

    rec = fetch_one(
        "SELECT recipient_id FROM quotation_recipients WHERE rfq_id = %s AND supplier_id = %s",
        (rfq_id, sid),
    )
    if not rec:
        raise PermissionError("You were not invited to quote on this RFQ.")

    rfq = fetch_one(
        """
        SELECT r.*, c.user_id AS customer_user_id
        FROM quotation_requests r JOIN customers c ON c.customer_id = r.customer_id
        WHERE r.rfq_id = %s
        """,
        (rfq_id,),
    )
    if not rfq or rfq["status"] in ("accepted", "closed", "cancelled"):
        raise ValueError("This RFQ is no longer accepting quotations.")

    dup = fetch_one("SELECT quotation_id FROM quotations WHERE rfq_id = %s AND supplier_id = %s", (rfq_id, sid))
    if dup:
        raise ValueError("You have already submitted a quotation for this RFQ.")

    del_charge = validate_positive_decimal(delivery_charge, "Delivery charge", 0.0, allow_zero=True).quantize(TWO_PLACES)
    subtotal = Decimal("0.00")
    discount = Decimal("0.00")
    tax = Decimal("0.00")
    computed = []

    for it in quote_items:
        qty = validate_positive_decimal(it["quantity"], "Quantity", 0.0)
        price = validate_positive_decimal(it["unit_price"], "Unit price", 0.0)
        disc_pct = validate_positive_decimal(it.get("discount_percent", 0), "Discount %", 0.0, allow_zero=True)
        gst_pct = validate_positive_decimal(it.get("gst_percent", 18), "GST %", 0.0, allow_zero=True)

        line_sub = (qty * price).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        line_disc = (line_sub * disc_pct / Decimal("100")).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        line_tax = ((line_sub - line_disc) * gst_pct / Decimal("100")).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        line_tot = (line_sub - line_disc + line_tax).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

        subtotal += line_sub
        discount += line_disc
        tax += line_tax
        computed.append({**it, "quantity": qty, "unit_price": price, "discount_percent": disc_pct, "gst_percent": gst_pct, "line_total": line_tot})

    total_amount = (subtotal - discount + tax + del_charge).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    quote_number = generate_reference_code("QT")

    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO quotations
                (quote_number, rfq_id, supplier_id, subtotal_amount, discount_amount, tax_amount,
                 delivery_charge, total_amount, valid_until, estimated_delivery_date, terms_and_notes, status)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'submitted')
                """,
                (
                    quote_number,
                    rfq_id,
                    sid,
                    str(subtotal),
                    str(discount),
                    str(tax),
                    str(del_charge),
                    str(total_amount),
                    valid_until,
                    estimated_delivery_date,
                    (terms_and_notes or "").strip() or None,
                ),
            )
            quotation_id = cur.lastrowid
            for c_it in computed:
                cur.execute(
                    """
                    INSERT INTO quotation_items
                    (quotation_id, rfq_item_id, product_id, item_name, brand, grade, unit,
                     quantity, unit_price, discount_percent, gst_percent, line_total)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    """,
                    (
                        quotation_id,
                        c_it.get("rfq_item_id"),
                        c_it.get("product_id"),
                        c_it["item_name"],
                        (c_it.get("brand") or "").strip() or None,
                        (c_it.get("grade") or "").strip() or None,
                        c_it["unit"],
                        str(c_it["quantity"]),
                        str(c_it["unit_price"]),
                        str(c_it["discount_percent"]),
                        str(c_it["gst_percent"]),
                        str(c_it["line_total"]),
                    ),
                )
            cur.execute(
                "UPDATE quotation_recipients SET recipient_status = 'quoted' WHERE rfq_id = %s AND supplier_id = %s",
                (rfq_id, sid),
            )
            cur.execute("UPDATE quotation_requests SET status = 'quoted' WHERE rfq_id = %s AND status = 'open'", (rfq_id,))
            create_notification(
                rfq["customer_user_id"],
                "New Quotation Submitted",
                f"{user.get('business_name', 'Supplier')} sent quote {quote_number} (₹{total_amount}) for {rfq['rfq_number']}.",
                category="quotation",
                reference_type="quotation",
                reference_id=quotation_id,
                conn=conn,
            )
            return quotation_id
        finally:
            cur.close()


def respond_to_quotation(user: dict, quotation_id: int, action: str) -> None:
    require_role(user, {"customer"})
    if action not in ("accept", "reject"):
        raise ValueError("Invalid quotation action.")

    qt = fetch_one(
        """
        SELECT q.*, r.customer_id, r.rfq_number, s.user_id AS supplier_user_id
        FROM quotations q
        JOIN quotation_requests r ON r.rfq_id = q.rfq_id
        JOIN suppliers s ON s.supplier_id = q.supplier_id
        WHERE q.quotation_id = %s
        """,
        (quotation_id,),
    )
    if not qt:
        raise ValueError("Quotation not found.")
    check_ownership(qt["customer_id"], user["customer_id"], "Unauthorized quotation access.")
    if qt["status"] != "submitted":
        raise ValueError("Only submitted quotations can be accepted or rejected.")

    new_status = "accepted" if action == "accept" else "rejected"
    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute("UPDATE quotations SET status = %s WHERE quotation_id = %s", (new_status, quotation_id))
            if action == "accept":
                cur.execute("UPDATE quotation_requests SET status = 'accepted' WHERE rfq_id = %s", (qt["rfq_id"],))
            create_notification(
                qt["supplier_user_id"],
                f"Quotation {new_status.title()}",
                f"Your quotation {qt['quote_number']} for {qt['rfq_number']} was {new_status} by the customer.",
                category="quotation",
                reference_type="quotation",
                reference_id=quotation_id,
                conn=conn,
            )
        finally:
            cur.close()


def convert_quotation_to_order(
    user: dict,
    quotation_id: int,
    site_recipient_name: str,
    site_contact_phone: str,
    site_address: str,
    site_area: str,
    site_city: str,
    site_state: str,
    site_pincode: str,
    scheduled_delivery_date: str,
    scheduled_time_slot: str,
    payment_method: str,
    payment_reference: Optional[str] = None,
    special_instructions: str = "",
    idempotency_key: Optional[str] = None,
) -> int:
    require_role(user, {"customer"})
    qt = fetch_one(
        """
        SELECT q.*, r.customer_id
        FROM quotations q
        JOIN quotation_requests r ON r.rfq_id = q.rfq_id
        WHERE q.quotation_id = %s
        """,
        (quotation_id,),
    )
    if not qt:
        raise ValueError("Quotation not found.")
    check_ownership(qt["customer_id"], user["customer_id"], "Unauthorized quotation access.")
    if qt["status"] not in ("accepted", "submitted"):
        raise ValueError("This quotation cannot be converted into an order.")

    q_items = fetch_all("SELECT * FROM quotation_items WHERE quotation_id = %s", (quotation_id,))
    if not q_items:
        raise ValueError("Quotation has no items.")

    line_items = [
        {
            "product_id": it.get("product_id"),
            "product_name": it["item_name"],
            "brand": it.get("brand"),
            "grade": it.get("grade"),
            "unit": it["unit"],
            "quantity": it["quantity"],
            "unit_price": it["unit_price"],
            "gst_percent": it["gst_percent"],
            "override_discount_percent": it["discount_percent"],
        }
        for it in q_items
    ]
    site_details = {
        "recipient_name": validate_non_empty(site_recipient_name, "Recipient name", 120),
        "contact_phone": site_contact_phone,
        "address": validate_non_empty(site_address, "Site address", 255),
        "area": site_area,
        "city": validate_non_empty(site_city, "City", 80),
        "state": validate_non_empty(site_state, "State", 80),
        "pincode": validate_pincode(site_pincode),
    }

    with db_transaction() as conn:
        order_id = create_order_atomic(
            conn=conn,
            customer_id=user["customer_id"],
            customer_user_id=user["user_id"],
            supplier_id=int(qt["supplier_id"]),
            line_items=line_items,
            site_details=site_details,
            scheduled_delivery_date=scheduled_delivery_date,
            scheduled_time_slot=scheduled_time_slot,
            payment_method=payment_method,
            payment_reference=payment_reference,
            special_instructions=special_instructions,
            quotation_id=quotation_id,
            idempotency_key=idempotency_key,
            delivery_charge_override=Decimal(str(qt["delivery_charge"] or 0)),
        )
        cur = conn.cursor()
        try:
            cur.execute("UPDATE quotations SET status = 'converted' WHERE quotation_id = %s", (quotation_id,))
            cur.execute("UPDATE quotation_requests SET status = 'accepted' WHERE rfq_id = %s", (qt["rfq_id"],))
        finally:
            cur.close()
        return order_id

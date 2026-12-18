"""Authentication, registration, rate limiting, and password reset service."""

from __future__ import annotations

import os
import smtplib
from datetime import timedelta
from email.message import EmailMessage
from typing import Optional

from database.connection import db_transaction, execute, fetch_one, get_app_setting, get_connection
from utils.helpers import now_ist
from utils.security import generate_secure_token, hash_password, hash_token, require_role, verify_password
from utils.validators import (
    validate_email,
    validate_gstin,
    validate_indian_mobile,
    validate_non_empty,
    validate_password_strength,
    validate_pincode,
    validate_positive_decimal,
)


def _get_security_settings() -> tuple[int, int]:
    max_attempts = 5
    lockout_minutes = 15
    try:
        import streamlit as st

        if hasattr(st, "secrets") and "security" in st.secrets:
            sec = st.secrets["security"]
            max_attempts = int(sec.get("max_login_attempts", max_attempts))
            lockout_minutes = int(sec.get("lockout_minutes", lockout_minutes))
    except Exception:
        pass
    max_attempts = int(os.environ.get("BC_MAX_LOGIN_ATTEMPTS", max_attempts))
    lockout_minutes = int(os.environ.get("BC_LOCKOUT_MINUTES", lockout_minutes))
    return max_attempts, lockout_minutes


def _get_smtp_config() -> dict:
    cfg = {"enabled": False}
    try:
        import streamlit as st

        if hasattr(st, "secrets") and "smtp" in st.secrets:
            cfg = dict(st.secrets["smtp"])
    except Exception:
        pass
    if os.environ.get("BC_SMTP_ENABLED"):
        cfg["enabled"] = os.environ["BC_SMTP_ENABLED"].lower() in ("1", "true", "yes")
        cfg["host"] = os.environ.get("BC_SMTP_HOST", cfg.get("host", ""))
        cfg["port"] = int(os.environ.get("BC_SMTP_PORT", cfg.get("port", 587)))
        cfg["username"] = os.environ.get("BC_SMTP_USERNAME", cfg.get("username", ""))
        cfg["password"] = os.environ.get("BC_SMTP_PASSWORD", cfg.get("password", ""))
        cfg["from_email"] = os.environ.get("BC_SMTP_FROM_EMAIL", cfg.get("from_email", ""))
        cfg["use_tls"] = os.environ.get("BC_SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")
    return cfg


def _check_duplicate_account(email: str, mobile: str) -> None:
    existing = fetch_one(
        "SELECT user_id, email, mobile FROM users WHERE email = %s OR mobile = %s",
        (email, mobile),
    )
    if existing:
        if existing["email"] == email:
            raise ValueError("An account with this email address already exists.")
        raise ValueError("An account with this mobile number already exists.")


def register_customer(
    full_name: str,
    email: str,
    mobile: str,
    password: str,
    confirm_password: str,
    project_name: Optional[str] = None,
    state: Optional[str] = None,
    city: Optional[str] = None,
    area: Optional[str] = None,
    pincode: Optional[str] = None,
    gstin: Optional[str] = None,
) -> int:
    """Public registration for customers only."""
    clean_name = validate_non_empty(full_name, "Full name", 120)
    clean_email = validate_email(email)
    clean_mobile = validate_indian_mobile(mobile)
    validate_password_strength(password, confirm_password)
    clean_pin = validate_pincode(pincode) if (pincode or "").strip() else None
    clean_gstin = validate_gstin(gstin)

    _check_duplicate_account(clean_email, clean_mobile)
    pw_hash = hash_password(password)

    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO users (full_name, email, mobile, password_hash, role, is_active, email_verified)
                VALUES (%s, %s, %s, %s, 'customer', 1, 1)
                """,
                (clean_name, clean_email, clean_mobile, pw_hash),
            )
            user_id = cur.lastrowid
            cur.execute(
                """
                INSERT INTO customers
                (user_id, company_or_project_name, default_state, default_city, default_area, default_pincode, gstin)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    user_id,
                    (project_name or "").strip() or None,
                    (state or "").strip() or None,
                    (city or "").strip() or None,
                    (area or "").strip() or None,
                    clean_pin,
                    clean_gstin,
                ),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, category)
                VALUES (%s, %s, %s, 'system')
                """,
                (
                    user_id,
                    "Welcome to BuildConnect!",
                    "Your customer account is active. Search verified suppliers, compare quotes, and schedule deliveries.",
                ),
            )
            return user_id
        finally:
            cur.close()


def register_supplier(
    full_name: str,
    email: str,
    mobile: str,
    password: str,
    confirm_password: str,
    business_name: str,
    address_line: str,
    area: str,
    city: str,
    state: str,
    pincode: str,
    gstin: Optional[str] = None,
    pan_number: Optional[str] = None,
    service_locations: Optional[str] = None,
    description: Optional[str] = None,
    delivery_available: bool = True,
    base_delivery_charge: float = 500.0,
    min_order_amount: float = 1000.0,
) -> int:
    """Public registration for suppliers (starts as 'pending' admin approval)."""
    clean_name = validate_non_empty(full_name, "Contact person name", 120)
    clean_email = validate_email(email)
    clean_mobile = validate_indian_mobile(mobile)
    validate_password_strength(password, confirm_password)
    clean_biz = validate_non_empty(business_name, "Business name", 180)
    clean_addr = validate_non_empty(address_line, "Business address", 255)
    clean_area = validate_non_empty(area, "Area / Locality", 120)
    clean_city = validate_non_empty(city, "City", 80)
    clean_state = validate_non_empty(state, "State", 80)
    clean_pin = validate_pincode(pincode)
    clean_gstin = validate_gstin(gstin)
    del_charge = validate_positive_decimal(base_delivery_charge, "Base delivery charge", 0.0, allow_zero=True)
    min_order = validate_positive_decimal(min_order_amount, "Minimum order amount", 0.0, allow_zero=True)

    _check_duplicate_account(clean_email, clean_mobile)
    if clean_gstin:
        dup_gst = fetch_one("SELECT supplier_id FROM suppliers WHERE gstin = %s", (clean_gstin,))
        if dup_gst:
            raise ValueError("A supplier with this GSTIN is already registered.")

    pw_hash = hash_password(password)

    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                INSERT INTO users (full_name, email, mobile, password_hash, role, is_active, email_verified)
                VALUES (%s, %s, %s, %s, 'supplier', 1, 1)
                """,
                (clean_name, clean_email, clean_mobile, pw_hash),
            )
            user_id = cur.lastrowid
            cur.execute(
                """
                INSERT INTO suppliers
                (user_id, business_name, description, gstin, pan_number, logo_path, address_line, area, city, state,
                 pincode, service_locations, delivery_available, base_delivery_charge, min_order_amount, verification_status)
                VALUES (%s, %s, %s, %s, %s, 'assets/images/default_supplier.png', %s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
                """,
                (
                    user_id,
                    clean_biz,
                    (description or "").strip() or None,
                    clean_gstin,
                    (pan_number or "").strip().upper() or None,
                    clean_addr,
                    clean_area,
                    clean_city,
                    clean_state,
                    clean_pin,
                    (service_locations or clean_city).strip(),
                    1 if delivery_available else 0,
                    str(del_charge),
                    str(min_order),
                ),
            )
            supplier_id = cur.lastrowid
            # Assign Free Plan by default
            cur.execute(
                """
                INSERT INTO subscriptions (supplier_id, plan_id, status, start_date, end_date, is_simulated)
                VALUES (%s, 1, 'active', CURDATE(), DATE_ADD(CURDATE(), INTERVAL 365 DAY), 1)
                """,
                (supplier_id,),
            )
            cur.execute(
                """
                INSERT INTO notifications (user_id, title, message, category, reference_type, reference_id)
                VALUES (%s, %s, %s, 'verification', 'supplier', %s)
                """,
                (
                    user_id,
                    "Supplier Registration Submitted",
                    "Your supplier account is pending verification by a BuildConnect administrator.",
                    supplier_id,
                ),
            )
            return user_id
        finally:
            cur.close()


def _is_rate_limited(identifier: str) -> bool:
    max_attempts, lockout_minutes = _get_security_settings()
    cutoff = now_ist().replace(tzinfo=None) - timedelta(minutes=lockout_minutes)
    row = fetch_one(
        """
        SELECT COUNT(*) AS fail_count
        FROM login_attempts
        WHERE identifier = %s AND succeeded = 0 AND attempted_at >= %s
        """,
        (identifier, cutoff.strftime("%Y-%m-%d %H:%M:%S")),
    )
    return bool(row and int(row["fail_count"]) >= max_attempts)


def _record_login_attempt(identifier: str, succeeded: bool) -> None:
    ts = now_ist().replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
    execute(
        "INSERT INTO login_attempts (identifier, succeeded, attempted_at) VALUES (%s, %s, %s)",
        (identifier, 1 if succeeded else 0, ts),
    )


def login_user(identifier: str, password: str) -> dict:
    """Authenticate user by email or mobile with persistent rate limiting (single connection)."""
    raw_id = (identifier or "").strip().lower()
    if not raw_id or not password:
        raise ValueError("Please enter both email/mobile and password.")

    normalized_mobile = raw_id
    if "@" not in raw_id:
        digits = "".join(ch for ch in raw_id if ch.isdigit())
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]
        elif len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if digits:
            normalized_mobile = digits

    rate_key = normalized_mobile if "@" not in raw_id else raw_id
    max_attempts, lockout_minutes = _get_security_settings()
    now_str = now_ist().replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
    cutoff_str = (now_ist().replace(tzinfo=None) - timedelta(minutes=lockout_minutes)).strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as conn:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(
                """
                SELECT COUNT(*) AS fail_count
                FROM login_attempts
                WHERE identifier = %s AND succeeded = 0 AND attempted_at >= %s
                """,
                (rate_key, cutoff_str),
            )
            rl_row = cur.fetchone()
            if rl_row and int(rl_row["fail_count"]) >= max_attempts:
                raise PermissionError(
                    f"Too many failed login attempts. Please wait {lockout_minutes} minutes before trying again."
                )

            cur.execute(
                """
                SELECT u.user_id, u.full_name, u.email, u.mobile, u.password_hash, u.role, u.is_active,
                       c.customer_id,
                       s.supplier_id, s.business_name, s.verification_status,
                       ds.delivery_staff_id, ds.supplier_id AS ds_supplier_id
                FROM users u
                LEFT JOIN customers c ON c.user_id = u.user_id
                LEFT JOIN suppliers s ON s.user_id = u.user_id
                LEFT JOIN delivery_staff ds ON ds.user_id = u.user_id
                WHERE LOWER(u.email) = %s OR u.mobile = %s
                LIMIT 1
                """,
                (raw_id, normalized_mobile),
            )
            user = cur.fetchone()
            if not user or not verify_password(password, user["password_hash"]):
                cur.execute(
                    "INSERT INTO login_attempts (identifier, succeeded, attempted_at) VALUES (%s, 0, %s)",
                    (rate_key, now_str),
                )
                if not getattr(conn, "autocommit", False):
                    conn.commit()
                raise ValueError("Invalid email/mobile or password.")

            if not user["is_active"]:
                raise PermissionError("Your account has been deactivated. Contact BuildConnect support.")

            cur.execute("UPDATE users SET last_login_at = NOW() WHERE user_id = %s", (user["user_id"],))
            if not getattr(conn, "autocommit", False):
                conn.commit()
        finally:
            cur.close()

    session_user = {
        "user_id": int(user["user_id"]),
        "full_name": user["full_name"],
        "email": user["email"],
        "mobile": user["mobile"],
        "role": user["role"],
        "is_active": bool(user["is_active"]),
    }

    if user["role"] == "customer":
        session_user["customer_id"] = int(user["customer_id"]) if user.get("customer_id") else None
    elif user["role"] == "supplier":
        session_user["supplier_id"] = int(user["supplier_id"]) if user.get("supplier_id") else None
        session_user["business_name"] = user.get("business_name") or ""
        session_user["verification_status"] = user.get("verification_status") or "pending"
    elif user["role"] == "delivery_staff":
        session_user["delivery_staff_id"] = int(user["delivery_staff_id"]) if user.get("delivery_staff_id") else None
        session_user["supplier_id"] = int(user["ds_supplier_id"]) if user.get("ds_supplier_id") else None

    return session_user


def request_password_reset(email: str) -> str:
    """Create a password reset token and deliver via configured SMTP verification email."""
    clean_email = validate_email(email)
    smtp_cfg = _get_smtp_config()
    if not smtp_cfg.get("enabled"):
        raise RuntimeError(
            "Password reset email service (SMTP) is not configured in application secrets. "
            "Contact the administrator or configure [smtp] in Streamlit secrets."
        )

    user = fetch_one("SELECT user_id, full_name, email, is_active FROM users WHERE email = %s", (clean_email,))
    # Always return generic message to avoid account enumeration
    generic_msg = "If an active account matches this email, a verification reset token has been sent."
    if not user or not user["is_active"]:
        return generic_msg

    raw_token, token_hash = generate_secure_token(24)
    expires_at = (now_ist().replace(tzinfo=None) + timedelta(minutes=30)).strftime("%Y-%m-%d %H:%M:%S")
    execute(
        "INSERT INTO password_reset_tokens (user_id, token_hash, expires_at) VALUES (%s, %s, %s)",
        (user["user_id"], token_hash, expires_at),
    )

    base_url = get_app_setting("public_base_url", "http://localhost:8501")
    msg = EmailMessage()
    msg["Subject"] = "BuildConnect Password Reset Verification"
    msg["From"] = smtp_cfg.get("from_email") or smtp_cfg.get("username")
    msg["To"] = user["email"]
    msg.set_content(
        f"Hello {user['full_name']},\n\n"
        f"Use the following verification token on the BuildConnect Reset Password screen within 30 minutes:\n\n"
        f"{raw_token}\n\n"
        f"Application URL: {base_url}\n"
        f"If you did not request this reset, please ignore this email.\n"
    )

    with smtplib.SMTP(smtp_cfg["host"], int(smtp_cfg.get("port", 587)), timeout=15) as server:
        if smtp_cfg.get("use_tls", True):
            server.starttls()
        if smtp_cfg.get("username") and smtp_cfg.get("password"):
            server.login(smtp_cfg["username"], smtp_cfg["password"])
        server.send_message(msg)

    return generic_msg


def reset_password_with_token(raw_token: str, new_password: str, confirm_password: str) -> None:
    token_clean = (raw_token or "").strip()
    if not token_clean:
        raise ValueError("Reset verification token is required.")
    validate_password_strength(new_password, confirm_password)
    t_hash = hash_token(token_clean)

    row = fetch_one(
        """
        SELECT token_id, user_id, expires_at, used_at
        FROM password_reset_tokens
        WHERE token_hash = %s
        LIMIT 1
        """,
        (t_hash,),
    )
    if not row:
        raise ValueError("Invalid password reset token.")
    if row["used_at"] is not None:
        raise ValueError("This password reset token has already been used.")
    if str(row["expires_at"]) < now_ist().replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S"):
        raise ValueError("Password reset token has expired.")

    pw_hash = hash_password(new_password)
    with db_transaction() as conn:
        cur = conn.cursor()
        try:
            cur.execute("UPDATE users SET password_hash = %s WHERE user_id = %s", (pw_hash, row["user_id"]))
            cur.execute("UPDATE password_reset_tokens SET used_at = NOW() WHERE token_id = %s", (row["token_id"],))
        finally:
            cur.close()


def change_password(user: dict, current_password: str, new_password: str, confirm_password: str) -> None:
    require_role(user, {"customer", "supplier", "delivery_staff", "admin"})
    validate_password_strength(new_password, confirm_password)
    row = fetch_one("SELECT password_hash FROM users WHERE user_id = %s", (user["user_id"],))
    if not row or not verify_password(current_password, row["password_hash"]):
        raise ValueError("Current password is incorrect.")
    execute("UPDATE users SET password_hash = %s WHERE user_id = %s", (hash_password(new_password), user["user_id"]))

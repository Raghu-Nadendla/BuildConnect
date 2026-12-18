"""Input validation helpers for BuildConnect."""

from __future__ import annotations

import io
import re
from decimal import Decimal, InvalidOperation
from typing import Optional, Tuple

from PIL import Image

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
INDIAN_MOBILE_RE = re.compile(r"^[6-9][0-9]{9}$")
PINCODE_RE = re.compile(r"^[1-9][0-9]{5}$")
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")
ALLOWED_IMAGE_EXTS = {"png", "jpg", "jpeg", "webp"}


def validate_email(email: str) -> str:
    cleaned = (email or "").strip().lower()
    if not cleaned or len(cleaned) > 190 or not EMAIL_RE.match(cleaned):
        raise ValueError("Please enter a valid email address.")
    return cleaned


def validate_indian_mobile(mobile: str) -> str:
    digits = re.sub(r"[\s\-+]", "", (mobile or "").strip())
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if not INDIAN_MOBILE_RE.match(digits):
        raise ValueError("Please enter a valid 10-digit Indian mobile number (starting with 6-9).")
    return digits


def validate_pincode(pincode: str) -> str:
    cleaned = (pincode or "").strip()
    if not PINCODE_RE.match(cleaned):
        raise ValueError("Please enter a valid 6-digit Indian PIN code.")
    return cleaned


def validate_gstin(gstin: Optional[str]) -> Optional[str]:
    cleaned = (gstin or "").strip().upper()
    if not cleaned:
        return None
    if not GSTIN_RE.match(cleaned):
        raise ValueError("Invalid GSTIN format (expected 15-character alphanumeric GSTIN).")
    return cleaned


def validate_password_strength(password: str, confirm_password: Optional[str] = None) -> str:
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must include at least one uppercase letter.")
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must include at least one lowercase letter.")
    if not re.search(r"[0-9]", password):
        raise ValueError("Password must include at least one digit.")
    if not re.search(r"[^A-Za-z0-9]", password):
        raise ValueError("Password must include at least one special character.")
    if confirm_password is not None and password != confirm_password:
        raise ValueError("Password and confirmation password do not match.")
    return password


def validate_non_empty(value: str, field_name: str, max_len: int = 255) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValueError(f"{field_name} is required.")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_name} must be {max_len} characters or fewer.")
    return cleaned


def validate_positive_decimal(
    value, field_name: str, min_value: float = 0.0, allow_zero: bool = False
) -> Decimal:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid number.") from exc
    min_dec = Decimal(str(min_value))
    if allow_zero:
        if dec < min_dec:
            raise ValueError(f"{field_name} must be at least {min_value}.")
    else:
        if dec <= min_dec:
            raise ValueError(f"{field_name} must be greater than {min_value}.")
    return dec


def validate_image_upload(uploaded_file, max_mb: int = 4) -> Tuple[bytes, str]:
    """Validate uploaded image file size, extension, and PIL integrity."""
    if uploaded_file is None:
        raise ValueError("No file provided.")
    filename = getattr(uploaded_file, "name", "") or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_IMAGE_EXTS:
        raise ValueError("Unsupported image format. Allowed: PNG, JPG, JPEG, WEBP.")

    raw_bytes = uploaded_file.getvalue() if hasattr(uploaded_file, "getvalue") else uploaded_file.read()
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > max_mb * 1024 * 1024:
        raise ValueError(f"Image exceeds maximum size of {max_mb} MB.")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw_bytes)) as img2:
            fmt = (img2.format or ext).upper()
    except Exception as exc:
        raise ValueError("Uploaded file is not a valid image.") from exc

    mime_map = {
        "PNG": "image/png",
        "JPEG": "image/jpeg",
        "JPG": "image/jpeg",
        "WEBP": "image/webp",
    }
    return raw_bytes, mime_map.get(fmt, "image/png")

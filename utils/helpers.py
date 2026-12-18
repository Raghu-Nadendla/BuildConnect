"""Formatting, pricing, timezone, and geospatial helpers for BuildConnect."""

from __future__ import annotations

import math
import random
import string
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")
TWO_PLACES = Decimal("0.01")


def now_ist() -> datetime:
    return datetime.now(IST)


def format_inr(amount) -> str:
    """Format numeric value in Indian Rupee grouping (e.g., ₹1,23,456.00)."""
    try:
        val = Decimal(str(amount or 0)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    except Exception:
        val = Decimal("0.00")
    sign = "-" if val < 0 else ""
    val = abs(val)
    int_part, dec_part = f"{val:.2f}".split(".")
    if len(int_part) <= 3:
        grouped = int_part
    else:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        parts = []
        while len(rest) > 2:
            parts.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.append(rest)
        grouped = ",".join(reversed(parts)) + "," + last3
    return f"{sign}₹{grouped}.{dec_part}"


def haversine_km(
    lat1: Optional[float], lon1: Optional[float], lat2: Optional[float], lon2: Optional[float]
) -> Optional[float]:
    """Calculate great-circle distance in km between two WGS84 coordinates."""
    if None in (lat1, lon1, lat2, lon2):
        return None
    try:
        phi1, lam1, phi2, lam2 = map(lambda v: math.radians(float(v)), (lat1, lon1, lat2, lon2))
    except (TypeError, ValueError):
        return None
    dphi = phi2 - phi1
    dlam = lam2 - lam1
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return round(6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def render_stars(rating: float) -> str:
    val = max(0.0, min(5.0, float(rating or 0.0)))
    full = int(round(val))
    return "★" * full + "☆" * (5 - full) + f" ({val:.1f})"


def calculate_line_pricing(
    unit_price,
    quantity,
    bulk_min_qty=0,
    bulk_discount_percent=0,
    gst_percent=18,
    override_discount_percent=None,
) -> dict:
    """Calculate deterministic subtotal, bulk discount, GST, and total."""
    price = Decimal(str(unit_price))
    qty = Decimal(str(quantity))
    subtotal = (price * qty).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)

    if override_discount_percent is not None:
        disc_pct = Decimal(str(override_discount_percent))
    elif Decimal(str(bulk_min_qty or 0)) > 0 and qty >= Decimal(str(bulk_min_qty)):
        disc_pct = Decimal(str(bulk_discount_percent or 0))
    else:
        disc_pct = Decimal("0.00")

    discount = (subtotal * disc_pct / Decimal("100")).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    taxable = subtotal - discount
    gst_pct = Decimal(str(gst_percent or 0))
    gst = (taxable * gst_pct / Decimal("100")).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    total = (taxable + gst).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return {
        "subtotal": subtotal,
        "discount_percent": disc_pct,
        "discount": discount,
        "taxable": taxable,
        "gst_percent": gst_pct,
        "gst": gst,
        "total": total,
    }


def generate_reference_code(prefix: str) -> str:
    stamp = now_ist().strftime("%Y%m%d%H%M")
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"{prefix}-{stamp}-{suffix}"


def get_project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resolve_image(image_path: Optional[str], image_data: Optional[bytes], fallback_rel: str):
    """Return image bytes (if DB BLOB exists) or an existing local asset path."""
    if image_data:
        return bytes(image_data)
    root = get_project_root()
    if image_path:
        candidate = root / image_path
        if candidate.exists():
            return str(candidate)
    fallback = root / fallback_rel
    return str(fallback) if fallback.exists() else None

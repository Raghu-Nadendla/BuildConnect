"""Security, password hashing, token, and RBAC helpers for BuildConnect."""

from __future__ import annotations

import hashlib
import secrets
import uuid
from typing import Iterable, Optional

import bcrypt


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def generate_secure_token(nbytes: int = 32) -> tuple[str, str]:
    """Return (raw_url_safe_token, sha256_hex_digest)."""
    raw = secrets.token_urlsafe(nbytes)
    return raw, hash_token(raw)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256((raw_token or "").encode("utf-8")).hexdigest()


def generate_idempotency_key() -> str:
    return uuid.uuid4().hex


def require_role(user: Optional[dict], allowed_roles: Iterable[str]) -> dict:
    """Enforce backend role-based access control on authenticated users."""
    if not user or not isinstance(user, dict):
        raise PermissionError("Authentication required to perform this action.")
    if not user.get("is_active", False):
        raise PermissionError("Your account is deactivated. Please contact an administrator.")
    role = user.get("role")
    if role not in set(allowed_roles):
        raise PermissionError(f"Access denied for role '{role}'.")
    return user


def check_ownership(actual_id, expected_id, message: str = "Unauthorized access to this record.") -> None:
    """Enforce record-level ownership in backend service calls."""
    if actual_id is None or expected_id is None or int(actual_id) != int(expected_id):
        raise PermissionError(message)

"""CLI utility to create a BuildConnect Administrator user securely."""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.connection import execute, fetch_one  # noqa: E402
from utils.security import hash_password  # noqa: E402
from utils.validators import (  # noqa: E402
    validate_email,
    validate_indian_mobile,
    validate_non_empty,
    validate_password_strength,
)


def create_admin(full_name: str, email: str, mobile: str, password: str) -> int:
    c_name = validate_non_empty(full_name, "Full name", 120)
    c_email = validate_email(email)
    c_mobile = validate_indian_mobile(mobile)
    validate_password_strength(password, password)

    dup = fetch_one("SELECT user_id FROM users WHERE email = %s OR mobile = %s", (c_email, c_mobile))
    if dup:
        raise ValueError("A user with this email or mobile already exists.")

    pw_hash = hash_password(password)
    uid, _ = execute(
        """
        INSERT INTO users (full_name, email, mobile, password_hash, role, is_active, email_verified)
        VALUES (%s, %s, %s, %s, 'admin', 1, 1)
        """,
        (c_name, c_email, c_mobile, pw_hash),
    )
    return uid


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a BuildConnect administrator account.")
    parser.add_argument("--name", help="Administrator full name")
    parser.add_argument("--email", help="Administrator email address")
    parser.add_argument("--mobile", help="10-digit Indian mobile number")
    parser.add_argument("--password", help="Strong password")
    args = parser.parse_args()

    name = args.name or input("Admin Full Name: ")
    email = args.email or input("Admin Email: ")
    mobile = args.mobile or input("Admin 10-digit Mobile: ")
    password = args.password or getpass.getpass("Admin Password: ")

    uid = create_admin(name, email, mobile, password)
    print(f"Administrator account created successfully (user_id={uid}).")


if __name__ == "__main__":
    main()

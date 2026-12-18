"""Authentication, validation, rate limiting, and DB failure tests."""

from __future__ import annotations

import pytest

from backend.auth_service import (
    login_user,
    register_customer,
    register_supplier,
    request_password_reset,
)
from database.connection import health_check, set_test_connection_factory


def test_customer_registration_and_login(test_db):
    uid = register_customer(
        full_name="Ananya Sharma",
        email="ananya@example.com",
        mobile="9876543210",
        password="Strong@123",
        confirm_password="Strong@123",
        project_name="Sharma Villa",
        state="Telangana",
        city="Hyderabad",
        area="Madhapur",
        pincode="500081",
    )
    assert uid > 1

    user = login_user("ananya@example.com", "Strong@123")
    assert user["role"] == "customer"
    assert user["customer_id"] is not None
    assert "password_hash" not in user


def test_duplicate_registration_prevented(test_db):
    register_customer("User One", "dup@example.com", "9876500001", "Strong@123", "Strong@123")
    with pytest.raises(ValueError, match="email"):
        register_customer("User Two", "dup@example.com", "9876500002", "Strong@123", "Strong@123")
    with pytest.raises(ValueError, match="mobile"):
        register_customer("User Three", "other@example.com", "9876500001", "Strong@123", "Strong@123")


def test_supplier_registration_starts_pending(test_db):
    uid = register_supplier(
        full_name="Raju Traders",
        email="raju.sup@example.com",
        mobile="9876511111",
        password="Strong@123",
        confirm_password="Strong@123",
        business_name="Raju Cement Depot",
        address_line="Plot 5",
        area="Autonagar",
        city="Guntur",
        state="Andhra Pradesh",
        pincode="522001",
    )
    assert uid > 1
    sup_user = login_user("raju.sup@example.com", "Strong@123")
    assert sup_user["role"] == "supplier"
    assert sup_user["verification_status"] == "pending"


def test_invalid_login_rate_limiting(test_db):
    register_customer("Rate Limit User", "rate@example.com", "9876522222", "Strong@123", "Strong@123")
    for _ in range(5):
        with pytest.raises(ValueError, match="Invalid"):
            login_user("rate@example.com", "WrongPass@1")

    with pytest.raises(PermissionError, match="Too many failed login attempts"):
        login_user("rate@example.com", "Strong@123")


def test_password_reset_requires_configured_smtp(test_db):
    register_customer("Reset User", "reset@example.com", "9876533333", "Strong@123", "Strong@123")
    with pytest.raises(RuntimeError, match="SMTP"):
        request_password_reset("reset@example.com")


def test_database_connection_failure_handled_gracefully():
    def broken_conn():
        raise ConnectionError("Simulated MySQL outage")

    set_test_connection_factory(broken_conn)
    try:
        ok, msg = health_check()
        assert ok is False
        assert "Simulated MySQL outage" in msg
    finally:
        set_test_connection_factory(None)

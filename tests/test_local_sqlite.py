"""Tests for zero-XAMPP embedded local SQLite initialization and seed.sql loading."""

from __future__ import annotations

from backend.auth_service import login_user
from backend.product_service import list_categories, list_public_products
from backend.supplier_service import list_public_suppliers
from database.connection import set_test_connection_factory
from database.local_sqlite import SQLiteConnWrapper, ensure_local_sqlite_initialized
import sqlite3


def test_local_sqlite_auto_seeds_from_seed_sql(tmp_path):
    db_file = tmp_path / "test_buildconnect_local.db"
    ensure_local_sqlite_initialized(db_file)

    raw = sqlite3.connect(str(db_file), check_same_thread=False)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    wrapper = SQLiteConnWrapper(raw, keep_open=True)
    set_test_connection_factory(lambda: wrapper)
    try:
        cats = list_categories(active_only=True)
        assert len(cats) == 20

        prods = list_public_products(verified_only=True)
        # 29 seeded products across 4 approved suppliers
        assert len(prods) == 29

        sups = list_public_suppliers(verified_only=True)
        assert len(sups) == 4

        cust = login_user("karthik.customer@buildconnect.in", "Demo@1234")
        assert cust["role"] == "customer"
        sup = login_user("deccan.traders@buildconnect.in", "Demo@1234")
        assert sup["role"] == "supplier"
        admin = login_user("admin@buildconnect.in", "Admin@BuildConnect2026")
        assert admin["role"] == "admin"
    finally:
        set_test_connection_factory(None)
        raw.close()

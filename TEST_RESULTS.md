# BuildConnect — Verification & Test Results

## 1. Automated Test Suite (`pytest tests -v -p no:cacheprovider`)

**Result:** `11 passed in 28.12s` (Python 3.15.2, pytest 9.2.0)

> **Test Environment Note:** Automated backend and UI tests ran against the isolated in-memory relational SQLite schema (`tests/conftest.py`) via `database.connection.set_test_connection_factory`, verifying SQL queries, parameterized bindings, transactions, rollbacks, `bcrypt` hashing, ReportLab PDF generation, Plotly chart creation, and Streamlit view rendering. Live MySQL (`buildconnect_db` on XAMPP or Cloud MySQL) was not running in this environment and must be verified once connected.

| Test Module | Test Case | Status | Scope Verified |
|---|---|---|---|
| `tests/test_auth.py` | `test_customer_registration_and_login` | PASSED | Customer registration, bcrypt password hashing, session dict without password hash |
| `tests/test_auth.py` | `test_duplicate_registration_prevented` | PASSED | Duplicate email and mobile rejection |
| `tests/test_auth.py` | `test_supplier_registration_starts_pending` | PASSED | Supplier public registration defaults to `pending` verification |
| `tests/test_auth.py` | `test_invalid_login_rate_limiting` | PASSED | 5 failed logins trigger persistent rate-limit lockout (`PermissionError`) |
| `tests/test_auth.py` | `test_password_reset_requires_configured_smtp` | PASSED | Fails safely without exposing reset tokens when `[smtp]` is disabled |
| `tests/test_auth.py` | `test_database_connection_failure_handled_gracefully` | PASSED | `health_check()` returns `(False, error)` gracefully on DB outage |
| `tests/test_inventory.py` | `test_inventory_reservation_competing_order_and_cancellation_restore` | PASSED | Stock adjustment validation, atomic stock reservation, competing order rejection on insufficient remaining stock, stock restoration on order cancellation |
| `tests/test_orders.py` | `test_bulk_cart_order_delivery_invoice_review_and_messaging` | PASSED | Product search, bulk discount & GST cart calculation, idempotent order creation, delivery staff assignment & status transitions, ReportLab `%PDF` invoice generation, verified review updating supplier rating, direct messaging |
| `tests/test_permissions.py` | `test_rbac_and_record_ownership_enforcement` | PASSED | Cross-role blocking, cross-supplier product edit blocking, cross-customer/supplier order blocking, delivery staff record isolation |
| `tests/test_quotations.py` | `test_rfq_comparison_and_conversion_to_order` | PASSED | Multi-supplier RFQ creation, custom supplier quoting, sorted side-by-side comparison, accept/reject, and conversion to order |
| `tests/test_ui_smoke.py` | `test_all_frontend_views_execute_cleanly` | PASSED | Executed all 26 public, Customer, Supplier, Delivery Staff, and Admin Streamlit page render functions against `test_db` |

## 2. Compilation & Server Startup Verification

- **Python Bytecode Compilation (`python -m compileall -q BuildConnect`):** Exit code `0` (all modules compile cleanly).
- **Live Streamlit HTTP Server Boot (`streamlit run app.py --server.port 8512 --server.headless true`):**
  - `GET http://127.0.0.1:8512/_stcore/health` → `200 ok`
  - `GET http://127.0.0.1:8512/` → `200` (`7863` bytes served)

## 3. Unresolved / Pending External Deployment Steps

The following items require your external account credentials / interactive sign-in and have **not** been executed from this environment:

1. **Local XAMPP MySQL Import:** Run `python scripts/initialize_db.py --with-seed` with local XAMPP MySQL running on `localhost:3306`.
2. **Cloud MySQL Provisioning & Schema Import:** Provision a hosted MySQL database (e.g., Aiven Free MySQL or TiDB Cloud Serverless) and import `database/schema.sql` + `database/seed.sql` over TLS.
3. **GitHub Push & Streamlit Community Cloud Deployment:** Push `BuildConnect/` to your GitHub repository, connect it on https://share.streamlit.io, add your `[database]` TLS secrets, set Sharing to **Public**, and verify the live `https://*.streamlit.app` HTTPS URL in an incognito browser across mobile and desktop.

"""Zero-XAMPP embedded local SQLite adapter for BuildConnect.

Used ONLY in local mode when XAMPP/MySQL is unavailable or when BC_DB_ENGINE=sqlite.
Production deployments on Streamlit Community Cloud always connect to Cloud MySQL over TLS.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Optional

SQLITE_DB_PATH = Path(__file__).resolve().parent / "buildconnect_local.db"
SEED_SQL_PATH = Path(__file__).resolve().parent / "seed.sql"

SQLITE_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  user_id INTEGER PRIMARY KEY AUTOINCREMENT,
  full_name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  mobile TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 1,
  email_verified INTEGER NOT NULL DEFAULT 0,
  last_login_at TEXT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS customers (
  customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
  company_or_project_name TEXT NULL,
  default_state TEXT NULL,
  default_city TEXT NULL,
  default_area TEXT NULL,
  default_pincode TEXT NULL,
  latitude REAL NULL,
  longitude REAL NULL,
  gstin TEXT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS suppliers (
  supplier_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
  business_name TEXT NOT NULL,
  description TEXT NULL,
  gstin TEXT NULL UNIQUE,
  pan_number TEXT NULL,
  logo_path TEXT NULL,
  logo_data BLOB NULL,
  logo_mime TEXT NULL,
  address_line TEXT NOT NULL,
  area TEXT NOT NULL,
  city TEXT NOT NULL,
  state TEXT NOT NULL,
  pincode TEXT NOT NULL,
  latitude REAL NULL,
  longitude REAL NULL,
  service_locations TEXT NULL,
  working_hours TEXT NOT NULL DEFAULT 'Mon-Sat: 08:00 AM - 07:00 PM',
  delivery_available INTEGER NOT NULL DEFAULT 1,
  base_delivery_charge REAL NOT NULL DEFAULT 500.00,
  free_delivery_threshold REAL NOT NULL DEFAULT 25000.00,
  min_order_amount REAL NOT NULL DEFAULT 1000.00,
  verification_status TEXT NOT NULL DEFAULT 'pending',
  verified_by_admin_id INTEGER NULL,
  verified_at TEXT NULL,
  rejection_reason TEXT NULL,
  is_featured INTEGER NOT NULL DEFAULT 0,
  rating_avg REAL NOT NULL DEFAULT 0.00,
  rating_count INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS delivery_staff (
  delivery_staff_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE REFERENCES users(user_id) ON DELETE CASCADE,
  supplier_id INTEGER NULL REFERENCES suppliers(supplier_id) ON DELETE SET NULL,
  vehicle_type TEXT NOT NULL DEFAULT 'Tipper',
  vehicle_number TEXT NOT NULL,
  license_number TEXT NULL,
  service_city TEXT NOT NULL,
  is_available INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS addresses (
  address_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  label TEXT NOT NULL DEFAULT 'Site',
  recipient_name TEXT NOT NULL,
  contact_phone TEXT NOT NULL,
  address_line1 TEXT NOT NULL,
  address_line2 TEXT NULL,
  area TEXT NOT NULL,
  city TEXT NOT NULL,
  state TEXT NOT NULL,
  pincode TEXT NOT NULL,
  landmark TEXT NULL,
  latitude REAL NULL,
  longitude REAL NULL,
  is_default INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS categories (
  category_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  slug TEXT NOT NULL UNIQUE,
  description TEXT NULL,
  image_path TEXT NULL,
  default_unit TEXT NOT NULL DEFAULT 'Unit',
  default_gst_percent REAL NOT NULL DEFAULT 18.00,
  display_order INTEGER NOT NULL DEFAULT 0,
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS products (
  product_id INTEGER PRIMARY KEY AUTOINCREMENT,
  supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id) ON DELETE CASCADE,
  category_id INTEGER NOT NULL REFERENCES categories(category_id),
  sku TEXT NULL,
  name TEXT NOT NULL,
  brand TEXT NOT NULL,
  grade TEXT NULL,
  specifications TEXT NULL,
  description TEXT NULL,
  unit TEXT NOT NULL,
  unit_price REAL NOT NULL,
  gst_percent REAL NOT NULL DEFAULT 18.00,
  min_order_qty REAL NOT NULL DEFAULT 1.0,
  bulk_min_qty REAL NOT NULL DEFAULT 50.0,
  bulk_discount_percent REAL NOT NULL DEFAULT 5.0,
  image_path TEXT NULL,
  image_data BLOB NULL,
  image_mime TEXT NULL,
  is_popular INTEGER NOT NULL DEFAULT 0,
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS inventory (
  inventory_id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL UNIQUE REFERENCES products(product_id) ON DELETE CASCADE,
  available_qty REAL NOT NULL DEFAULT 0.0,
  reserved_qty REAL NOT NULL DEFAULT 0.0,
  reorder_level REAL NOT NULL DEFAULT 25.0,
  warehouse_location TEXT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS inventory_transactions (
  transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
  transaction_type TEXT NOT NULL,
  quantity_change REAL NOT NULL,
  available_after REAL NOT NULL,
  reserved_after REAL NOT NULL,
  reference_type TEXT NULL,
  reference_id INTEGER NULL,
  notes TEXT NULL,
  created_by_user_id INTEGER NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS carts (
  cart_id INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER NOT NULL UNIQUE REFERENCES customers(customer_id) ON DELETE CASCADE,
  site_address_id INTEGER NULL,
  special_instructions TEXT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS cart_items (
  cart_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
  cart_id INTEGER NOT NULL REFERENCES carts(cart_id) ON DELETE CASCADE,
  product_id INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
  quantity REAL NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(cart_id, product_id)
);

CREATE TABLE IF NOT EXISTS quotation_requests (
  rfq_id INTEGER PRIMARY KEY AUTOINCREMENT,
  rfq_number TEXT NOT NULL UNIQUE,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  site_city TEXT NOT NULL,
  site_area TEXT NULL,
  site_pincode TEXT NOT NULL,
  site_address TEXT NOT NULL,
  required_delivery_date TEXT NOT NULL,
  notes TEXT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS quotation_request_items (
  rfq_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
  rfq_id INTEGER NOT NULL REFERENCES quotation_requests(rfq_id) ON DELETE CASCADE,
  category_id INTEGER NOT NULL REFERENCES categories(category_id),
  material_name TEXT NOT NULL,
  preferred_brand TEXT NULL,
  required_grade TEXT NULL,
  unit TEXT NOT NULL,
  quantity REAL NOT NULL,
  specifications TEXT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS quotation_recipients (
  recipient_id INTEGER PRIMARY KEY AUTOINCREMENT,
  rfq_id INTEGER NOT NULL REFERENCES quotation_requests(rfq_id) ON DELETE CASCADE,
  supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id) ON DELETE CASCADE,
  recipient_status TEXT NOT NULL DEFAULT 'sent',
  sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(rfq_id, supplier_id)
);

CREATE TABLE IF NOT EXISTS quotations (
  quotation_id INTEGER PRIMARY KEY AUTOINCREMENT,
  quote_number TEXT NOT NULL UNIQUE,
  rfq_id INTEGER NOT NULL REFERENCES quotation_requests(rfq_id) ON DELETE CASCADE,
  supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id) ON DELETE CASCADE,
  subtotal_amount REAL NOT NULL DEFAULT 0.0,
  discount_amount REAL NOT NULL DEFAULT 0.0,
  tax_amount REAL NOT NULL DEFAULT 0.0,
  delivery_charge REAL NOT NULL DEFAULT 0.0,
  total_amount REAL NOT NULL DEFAULT 0.0,
  valid_until TEXT NOT NULL,
  estimated_delivery_date TEXT NULL,
  terms_and_notes TEXT NULL,
  status TEXT NOT NULL DEFAULT 'submitted',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(rfq_id, supplier_id)
);

CREATE TABLE IF NOT EXISTS quotation_items (
  quotation_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
  quotation_id INTEGER NOT NULL REFERENCES quotations(quotation_id) ON DELETE CASCADE,
  rfq_item_id INTEGER NULL,
  product_id INTEGER NULL,
  item_name TEXT NOT NULL,
  brand TEXT NULL,
  grade TEXT NULL,
  unit TEXT NOT NULL,
  quantity REAL NOT NULL,
  unit_price REAL NOT NULL,
  discount_percent REAL NOT NULL DEFAULT 0.0,
  gst_percent REAL NOT NULL DEFAULT 18.0,
  line_total REAL NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS orders (
  order_id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_number TEXT NOT NULL UNIQUE,
  idempotency_key TEXT NULL UNIQUE,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id),
  quotation_id INTEGER NULL,
  site_recipient_name TEXT NOT NULL,
  site_contact_phone TEXT NOT NULL,
  site_address TEXT NOT NULL,
  site_area TEXT NULL,
  site_city TEXT NOT NULL,
  site_state TEXT NOT NULL,
  site_pincode TEXT NOT NULL,
  special_instructions TEXT NULL,
  subtotal_amount REAL NOT NULL,
  discount_amount REAL NOT NULL DEFAULT 0.0,
  gst_amount REAL NOT NULL DEFAULT 0.0,
  delivery_charge REAL NOT NULL DEFAULT 0.0,
  platform_commission REAL NOT NULL DEFAULT 0.0,
  total_amount REAL NOT NULL,
  order_status TEXT NOT NULL DEFAULT 'pending',
  payment_status TEXT NOT NULL DEFAULT 'pending',
  scheduled_delivery_date TEXT NOT NULL,
  scheduled_time_slot TEXT NOT NULL,
  reschedule_requested_date TEXT NULL,
  reschedule_requested_slot TEXT NULL,
  reschedule_reason TEXT NULL,
  cancellation_reason TEXT NULL,
  customer_confirmed_delivery INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS order_items (
  order_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
  product_id INTEGER NULL,
  product_name TEXT NOT NULL,
  brand TEXT NULL,
  grade TEXT NULL,
  unit TEXT NOT NULL,
  quantity REAL NOT NULL,
  unit_price REAL NOT NULL,
  discount_percent REAL NOT NULL DEFAULT 0.0,
  gst_percent REAL NOT NULL DEFAULT 18.0,
  line_subtotal REAL NOT NULL,
  line_discount REAL NOT NULL DEFAULT 0.0,
  line_gst REAL NOT NULL DEFAULT 0.0,
  line_total REAL NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS order_status_history (
  history_id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
  status TEXT NOT NULL,
  remarks TEXT NULL,
  changed_by_user_id INTEGER NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS deliveries (
  delivery_id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL UNIQUE REFERENCES orders(order_id) ON DELETE CASCADE,
  delivery_staff_id INTEGER NULL REFERENCES delivery_staff(delivery_staff_id),
  delivery_status TEXT NOT NULL DEFAULT 'Assigned',
  scheduled_date TEXT NOT NULL,
  scheduled_time_slot TEXT NOT NULL,
  dispatch_notes TEXT NULL,
  delivery_remarks TEXT NULL,
  proof_image_path TEXT NULL,
  proof_image_data BLOB NULL,
  proof_image_mime TEXT NULL,
  delivered_at TEXT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS payments (
  payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  payment_method TEXT NOT NULL,
  transaction_reference TEXT NULL,
  amount REAL NOT NULL,
  payment_status TEXT NOT NULL DEFAULT 'pending',
  is_simulated INTEGER NOT NULL DEFAULT 1,
  paid_at TEXT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS invoices (
  invoice_id INTEGER PRIMARY KEY AUTOINCREMENT,
  invoice_number TEXT NOT NULL UNIQUE,
  order_id INTEGER NOT NULL UNIQUE REFERENCES orders(order_id) ON DELETE CASCADE,
  supplier_id INTEGER NOT NULL,
  customer_id INTEGER NOT NULL,
  subtotal_amount REAL NOT NULL,
  discount_amount REAL NOT NULL DEFAULT 0.0,
  tax_amount REAL NOT NULL DEFAULT 0.0,
  delivery_charge REAL NOT NULL DEFAULT 0.0,
  total_amount REAL NOT NULL,
  issued_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reviews (
  review_id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
  supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id) ON DELETE CASCADE,
  overall_rating INTEGER NOT NULL,
  quality_rating INTEGER NOT NULL,
  delivery_rating INTEGER NOT NULL,
  comment TEXT NULL,
  is_approved INTEGER NOT NULL DEFAULT 1,
  moderated_by_admin_id INTEGER NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(order_id, customer_id)
);

CREATE TABLE IF NOT EXISTS notifications (
  notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  message TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT 'system',
  reference_type TEXT NULL,
  reference_id INTEGER NULL,
  is_read INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
  message_id INTEGER PRIMARY KEY AUTOINCREMENT,
  sender_user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  recipient_user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  context_type TEXT NOT NULL DEFAULT 'general',
  context_id INTEGER NULL,
  subject TEXT NULL,
  body TEXT NOT NULL,
  is_read INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS subscription_plans (
  plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
  plan_name TEXT NOT NULL UNIQUE,
  monthly_price REAL NOT NULL DEFAULT 0.0,
  commission_percent REAL NOT NULL DEFAULT 3.0,
  max_products INTEGER NOT NULL DEFAULT 15,
  featured_listing INTEGER NOT NULL DEFAULT 0,
  analytics_access INTEGER NOT NULL DEFAULT 1,
  description TEXT NULL,
  is_active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS subscriptions (
  subscription_id INTEGER PRIMARY KEY AUTOINCREMENT,
  supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id) ON DELETE CASCADE,
  plan_id INTEGER NOT NULL REFERENCES subscription_plans(plan_id),
  status TEXT NOT NULL DEFAULT 'active',
  start_date TEXT NOT NULL,
  end_date TEXT NOT NULL,
  is_simulated INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS complaints (
  complaint_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  order_id INTEGER NULL,
  supplier_id INTEGER NULL,
  subject TEXT NOT NULL,
  description TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  admin_response TEXT NULL,
  resolved_by_admin_id INTEGER NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_logs (
  audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_user_id INTEGER NULL,
  action TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id INTEGER NULL,
  details TEXT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS login_attempts (
  attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
  identifier TEXT NOT NULL,
  succeeded INTEGER NOT NULL DEFAULT 0,
  attempted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS password_reset_tokens (
  token_id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  token_hash TEXT NOT NULL UNIQUE,
  expires_at TEXT NOT NULL,
  used_at TEXT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def adapt_mysql_to_sqlite(sql: str) -> str:
    s = sql.replace("%s", "?")
    s = re.sub(r"\bFOR\s+UPDATE\b", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\bNOW\(\)", "CURRENT_TIMESTAMP", s, flags=re.IGNORECASE)
    s = re.sub(r"\bCURDATE\(\)", "DATE('now')", s, flags=re.IGNORECASE)
    s = re.sub(
        r"DATE_ADD\(\s*DATE\('now'\)\s*,\s*INTERVAL\s+(\d+)\s+DAY\s*\)",
        r"DATE('now', '+\1 day')",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(
        r"DATE_SUB\(\s*DATE\('now'\)\s*,\s*INTERVAL\s+(\d+)\s+DAY\s*\)",
        r"DATE('now', '-\1 day')",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(
        r"DATE_ADD\(\s*CURRENT_TIMESTAMP\s*,\s*INTERVAL\s+(\d+)\s+DAY\s*\)",
        r"DATETIME('now', '+\1 day')",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(
        r"DATE_SUB\(\s*CURRENT_TIMESTAMP\s*,\s*INTERVAL\s+(\d+)\s+DAY\s*\)",
        r"DATETIME('now', '-\1 day')",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"DATE_FORMAT\(([^,]+),\s*'%Y-%m'\)", r"strftime('%Y-%m', \1)", s, flags=re.IGNORECASE)
    return s


def _split_sql(sql_text: str) -> list[str]:
    statements: list[str] = []
    buff: list[str] = []
    in_single = False
    in_double = False
    i = 0
    n = len(sql_text)
    while i < n:
        ch = sql_text[i]
        if not in_single and not in_double and ch == "-" and i + 1 < n and sql_text[i + 1] == "-":
            while i < n and sql_text[i] != "\n":
                i += 1
            continue
        if ch == "'" and not in_double:
            if i == 0 or sql_text[i - 1] != "\\":
                in_single = not in_single
        elif ch == '"' and not in_single:
            if i == 0 or sql_text[i - 1] != "\\":
                in_double = not in_double
        if ch == ";" and not in_single and not in_double:
            stmt = "".join(buff).strip()
            if stmt:
                statements.append(stmt)
            buff = []
        else:
            buff.append(ch)
        i += 1
    tail = "".join(buff).strip()
    if tail:
        statements.append(tail)
    return statements


def _seed_sqlite_from_seed_sql(raw_conn: sqlite3.Connection) -> None:
    if not SEED_SQL_PATH.exists():
        return
    sql_text = SEED_SQL_PATH.read_text(encoding="utf-8")
    for stmt in _split_sql(sql_text):
        upper = stmt.upper().lstrip()
        if upper.startswith(("USE ", "SET ")):
            continue
        adapted = adapt_mysql_to_sqlite(stmt)
        # Convert MySQL INSERT ... ON DUPLICATE KEY UPDATE ... into SQLite INSERT OR REPLACE
        adapted = re.sub(r"\bINSERT\s+INTO\b", "INSERT OR REPLACE INTO", adapted, count=1, flags=re.IGNORECASE)
        adapted = re.sub(r"\s+ON\s+DUPLICATE\s+KEY\s+UPDATE\b.*$", "", adapted, flags=re.IGNORECASE | re.DOTALL)
        adapted = adapted.replace("`", '"')
        raw_conn.execute(adapted)
    raw_conn.commit()


def ensure_local_sqlite_initialized(db_path: Optional[Path] = None) -> Path:
    target = db_path or SQLITE_DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False, timeout=15.0)
    try:
        conn.executescript(SQLITE_SCHEMA)
        cat_cnt = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        if cat_cnt < 20:
            _seed_sqlite_from_seed_sql(conn)
    finally:
        conn.close()
    return target


class SQLiteCursorWrapper:
    def __init__(self, raw_cursor, dictionary: bool = False):
        self._cur = raw_cursor
        self._dict = dictionary

    @property
    def lastrowid(self):
        return self._cur.lastrowid

    @property
    def rowcount(self):
        return self._cur.rowcount

    def execute(self, sql: str, params=()):
        adapted = adapt_mysql_to_sqlite(sql)
        return self._cur.execute(adapted, tuple(params) if params else ())

    def executemany(self, sql: str, seq_of_params):
        adapted = adapt_mysql_to_sqlite(sql)
        return self._cur.executemany(adapted, [tuple(p) for p in seq_of_params])

    def fetchone(self):
        row = self._cur.fetchone()
        if row is None:
            return None
        return dict(row) if self._dict else tuple(row)

    def fetchall(self):
        rows = self._cur.fetchall()
        if self._dict:
            return [dict(r) for r in rows]
        return [tuple(r) for r in rows]

    def close(self):
        self._cur.close()


class SQLiteConnWrapper:
    def __init__(self, raw_conn: sqlite3.Connection, keep_open: bool = False):
        self._conn = raw_conn
        self._keep_open = keep_open

    def cursor(self, dictionary: bool = False):
        return SQLiteCursorWrapper(self._conn.cursor(), dictionary=dictionary)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        if not self._keep_open:
            self._conn.close()


def get_local_sqlite_connection(db_path: Optional[Path] = None) -> SQLiteConnWrapper:
    target = ensure_local_sqlite_initialized(db_path)
    raw = sqlite3.connect(str(target), check_same_thread=False, timeout=15.0)
    raw.row_factory = sqlite3.Row
    raw.execute("PRAGMA foreign_keys = ON")
    return SQLiteConnWrapper(raw, keep_open=False)

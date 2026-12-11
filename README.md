# 🏗️ BuildConnect — Construction Material Marketplace

**BuildConnect** is a full-stack Python & Streamlit web marketplace connecting homeowners, builders, and contractors with verified regional construction material suppliers (Cement, Sand, Bricks, Steel & TMT Bars, Aggregates, Concrete Blocks, Tiles, Plumbing, Electrical, Paints, Roofing, and Waterproofing).

- **Currency:** Indian Rupees (`₹` / INR)
- **Time Zone:** `Asia/Kolkata` (IST, `+05:30`)
- **Database:** MySQL / MariaDB (`buildconnect_db`) — supports Local XAMPP and TLS-encrypted Cloud MySQL
- **Regional Sample Coverage:** Hyderabad, Guntur, Vijayawada, and Narasaraopet

---

## 1. Key Features & Role Modules

| Role | Capabilities |
|---|---|
| **Public Visitor** | Browse verified suppliers, 12 material categories, specifications, bulk discounts, ratings, search by State/City/Area/PIN code without logging in. |
| **Customer** | Supplier comparison (including Haversine distance when coordinates exist), Bulk Cart with automatic bulk-tier discounts & GST, multi-supplier Request for Quotation (RFQ) + side-by-side comparison + conversion to order, delivery scheduling & rescheduling, PDF GST Tax Invoices, ratings & reviews, Budget Calculator, in-app messaging, complaints. |
| **Supplier** | Business profile & persistent DB logo upload, Product CRUD with persistent DB image upload, Inventory & stock reservation/restoration ledger, Low-stock alerts, RFQ quoting, Order confirmation & delivery staff assignment, Plotly sales analytics & CSV exports, illustrative subscription plans. |
| **Delivery Staff** | Isolated view of assigned deliveries only, site address & material breakdown, status updates (`Assigned` → `Picked Up` → `In Transit` → `Out for Delivery` → `Delivered` / `Delivery Failed`), persistent proof-of-delivery photo upload. |
| **Administrator** | Platform KPIs, User activation/deactivation, Delivery Staff provisioning, Supplier verification approvals, Category CRUD, Order & Payment monitoring, Complaint resolution, Review moderation, Subscription plan management, Audit logs & CSV exports. |

> **Academic / Demonstration Disclosures:**
> - **Payments:** Online payment methods (`Cash on Delivery`, `Simulated UPI`, `Bank Transfer Reference`) record demonstration transactions only. Real payment gateway charges are disabled unless an authorized gateway is configured.
> - **Subscriptions & Commissions:** Supplier subscription tiers (`Free`, `Basic ₹499/mo`, `Professional ₹999/mo`, `Premium ₹1,999/mo`) and platform commission calculations are illustrative.
> - **Password Reset Email:** Requires configuring `[smtp]` credentials in Streamlit Secrets; without SMTP configured, reset requests fail safely without bypassing email verification.
> - **Budget Calculator:** Estimates material cost based on user-entered quantities and rates only; it does not provide structural engineering recommendations.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    User["Visitors, Customers, Suppliers, Delivery Staff, Admins\n(Desktop & Mobile Browsers over HTTPS)"]
    ST["Streamlit Community Cloud / App Server\n(app.py + frontend/ + assets/)"]
    Auth["Security & RBAC Layer\n(utils/security.py, validators.py, bcrypt)"]
    Services["Backend Business Services\n(backend/*_service.py, invoice_generator.py)"]
    DBPool["Database Pool & TLS Connector\n(database/connection.py - mysql-connector-python)"]
    MySQL[("Cloud MySQL / Local XAMPP MariaDB\nbuildconnect_db (31 tables, BLOB image persistence)")]
    SMTP["Optional SMTP Server\n(Password Reset Verification Emails)"]

    User <-->|"HTTPS / WebSockets"| ST
    ST --> Auth
    Auth --> Services
    Services --> DBPool
    DBPool <-->|"TLS Encrypted TCP (3306)"| MySQL
    Services -.->|"STARTTLS (587)"| SMTP
```

---

## 3. Workflow Diagram (Order & RFQ Lifecycle)

```mermaid
flowchart LR
    V["Visitor Browses Home"] -->|"Login / Register"| C["Customer Portal"]
    C -->|"Option A: Bulk Cart"| Ord["Atomic Order Created\n(Stock Reserved + Invoice Generated)"]
    C -->|"Option B: Multi-Supplier RFQ"| SupQ["Suppliers Submit Quotations"]
    SupQ -->|"Side-by-Side Comparison"| Acc["Customer Accepts Quote & Converts"]
    Acc --> Ord
    Ord -->|"Supplier Confirms & Assigns"| Del["Delivery Staff Updates Status\n(Picked Up -> In Transit -> Delivered)"]
    Del -->|"Delivered"| Fin["Reserved Stock Deducted\nCustomer Confirms & Rates\nPDF Tax Invoice Downloaded"]
    Ord -.->|"Cancelled"| Rest["Stock Restored to Available Qty"]
```

---

## 4. Entity-Relationship (ER) Overview

```mermaid
erDiagram
    USERS ||--o| CUSTOMERS : "has profile"
    USERS ||--o| SUPPLIERS : "owns business"
    USERS ||--o| DELIVERY_STAFF : "operates as"
    USERS ||--o{ ADDRESSES : "saves sites"
    USERS ||--o{ NOTIFICATIONS : "receives"
    USERS ||--o{ MESSAGES : "exchanges"
    SUPPLIERS ||--o{ PRODUCTS : "lists"
    CATEGORIES ||--o{ PRODUCTS : "classifies"
    PRODUCTS ||--|| INVENTORY : "tracks"
    PRODUCTS ||--o{ INVENTORY_TRANSACTIONS : "audits"
    CUSTOMERS ||--|| CARTS : "owns"
    CARTS ||--o{ CART_ITEMS : "contains"
    CUSTOMERS ||--o{ QUOTATION_REQUESTS : "creates"
    QUOTATION_REQUESTS ||--o{ QUOTATION_REQUEST_ITEMS : "specifies"
    QUOTATION_REQUESTS ||--o{ QUOTATION_RECIPIENTS : "invites"
    QUOTATION_REQUESTS ||--o{ QUOTATIONS : "receives"
    QUOTATIONS ||--o{ QUOTATION_ITEMS : "quotes"
    CUSTOMERS ||--o{ ORDERS : "places"
    SUPPLIERS ||--o{ ORDERS : "fulfills"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    ORDERS ||--o{ ORDER_STATUS_HISTORY : "logs"
    ORDERS ||--o| DELIVERIES : "dispatched via"
    ORDERS ||--o{ PAYMENTS : "paid via"
    ORDERS ||--|| INVOICES : "billed by"
    ORDERS ||--o{ REVIEWS : "rated by"
    SUPPLIERS ||--o{ SUBSCRIPTIONS : "subscribes"
    SUBSCRIPTION_PLANS ||--o{ SUBSCRIPTIONS : "defines"
```

---

## 5. Folder Structure

```text
BuildConnect/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml.example
├── database/
│   ├── __init__.py
│   ├── connection.py
│   ├── schema.sql
│   └── seed.sql
├── backend/
│   ├── __init__.py
│   ├── admin_service.py
│   ├── auth_service.py
│   ├── customer_service.py
│   ├── delivery_service.py
│   ├── inventory_service.py
│   ├── messaging_service.py
│   ├── notification_service.py
│   ├── order_service.py
│   ├── payment_service.py
│   ├── product_service.py
│   ├── quotation_service.py
│   ├── review_service.py
│   └── supplier_service.py
├── frontend/
│   ├── __init__.py
│   ├── components.py
│   ├── home.py
│   ├── login.py
│   ├── register.py
│   ├── customer/ (dashboard, suppliers, products, cart, quotations, orders, budget, profile)
│   ├── supplier/ (dashboard, products, inventory, quotations, orders, analytics)
│   ├── delivery/ (dashboard, assigned_orders)
│   └── admin/ (dashboard, users, suppliers, categories, orders, subscriptions, reports)
├── utils/
│   ├── __init__.py
│   ├── helpers.py
│   ├── invoice_generator.py
│   ├── security.py
│   └── validators.py
├── assets/
│   ├── logo.png
│   ├── style.css
│   └── images/ (12 category PNGs + default product/supplier PNGs)
├── scripts/
│   ├── __init__.py
│   ├── initialize_db.py
│   └── create_admin.py
└── tests/
    ├── __init__.py
    ├── conftest.py
    ├── test_auth.py
    ├── test_orders.py
    ├── test_quotations.py
    ├── test_inventory.py
    └── test_permissions.py
```

---

## 6. Local XAMPP Setup Instructions

1. **Install & Start XAMPP:** Open XAMPP Control Panel and start **Apache** (for phpMyAdmin) and **MySQL** (port `3306`).
2. **Create Virtual Environment & Install Dependencies:**
   ```bash
   cd BuildConnect
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. **Configure Local Secrets:**
   Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` (never commit `secrets.toml` to GitHub). Keep `host = "localhost"`, `port = 3306`, `database = "buildconnect_db"`, `user = "root"`, `password = ""`, `use_ssl = false`.
4. **Initialize Schema & Sample Data:**
   ```bash
   python scripts/initialize_db.py --with-seed
   ```
   *(Or import `database/schema.sql` and `database/seed.sql` via `http://localhost/phpmyadmin`.)*
5. **Run Locally:**
   ```bash
   streamlit run app.py
   ```
   Open `http://localhost:8501`.

---

## 7. Cloud Database Setup Instructions (Free-Tier Hosted MySQL)

To deploy publicly without depending on your local laptop or XAMPP, provision a free-tier MySQL-compatible cloud database:

### Recommended Free-Tier Options & Limitations
| Provider | Free Tier Allowance | Notes / Limitations |
|---|---|---|
| **Aiven for MySQL (Free Plan)** | 1 vCPU, 1 GB RAM, 5 GB storage, TLS enabled | Standard MySQL 8.x; ideal for academic projects; single node; sleeps only if unused for prolonged period on free trials. |
| **TiDB Cloud Serverless** | 5 GB row + 5 GB columnar storage, TLS enabled | MySQL 8 compatible wire protocol; requires TLS; great free quota for small-to-medium apps. |
| **Railway / Render / Azure for Students** | Credits or free trial MySQL | Azure for Students offers $100 credit (no card); Railway free trial expires after credit limit. |

### Cloud DB Setup Steps (e.g., Aiven / TiDB Cloud)
1. Create a MySQL database service and create/note the database name `buildconnect_db` (or your provider's default DB name, e.g., `defaultdb`), hostname, port, username, password, and **CA Certificate (`ca.pem`)**.
2. Import the schema & seed data from your machine using environment variables (never expose local XAMPP):
   ```powershell
   $env:BC_DB_HOST="your-cloud-host.aivencloud.com"
   $env:BC_DB_PORT="12345"
   $env:BC_DB_NAME="buildconnect_db"
   $env:BC_DB_USER="avnadmin"
   $env:BC_DB_PASSWORD="YOUR_CLOUD_PASSWORD"
   $env:BC_DB_USE_SSL="true"
   $env:BC_DB_SSL_CA="C:\path\to\ca.pem"
   python scripts/initialize_db.py --with-seed
   ```
   *(If your cloud provider does not allow `CREATE DATABASE` and requires using their pre-created database such as `defaultdb`, set `BC_DB_NAME="defaultdb"` and pass `--cloud-managed-db`.)*
3. Create your own production admin (optional, if not using seed admin):
   ```powershell
   python scripts/create_admin.py
   ```

---

## 8. GitHub & Streamlit Community Cloud Public Deployment

1. **Create a GitHub Repository** (public or private; public makes sharing and Streamlit Cloud setup seamless) and push `BuildConnect/`:
   ```bash
   git init
   git add .
   git commit -m "Initial BuildConnect marketplace release"
   git branch -M main
   git remote add origin https://github.com/<your-username>/BuildConnect.git
   git push -u origin main
   ```
   Verify `.streamlit/secrets.toml` is **not** committed (`.gitignore` already excludes it).
2. **Deploy on Streamlit Community Cloud:**
   - Visit https://share.streamlit.io and sign in with GitHub.
   - Click **New app** → select your repository (`<your-username>/BuildConnect`), branch (`main`), and main file path (`app.py`).
   - Click **Advanced settings** → **Secrets** and paste your cloud `[app]`, `[database]` (including `use_ssl = true`, `ssl_verify_cert = true`, and `ssl_ca_pem = """..."""`), `[security]`, and optional `[smtp]` configuration from `.streamlit/secrets.toml.example`.
   - Click **Deploy**.
3. **Make App Publicly Accessible:**
   - In Streamlit Cloud app **Settings → Sharing**, set access to **This app is public and searchable** so anyone with the HTTPS link can browse without a Streamlit or GitHub account.
4. **Verify in Incognito Browser:**
   - Open your generated `https://<your-app>.streamlit.app` URL in an incognito window.
   - Confirm public catalog browsing works without login, test registering a new customer/supplier, placing an order, and restarting/rebooting the app from Streamlit Cloud to confirm MySQL data persistence.

### Streamlit Community Cloud Limitations
- Free tier hosts public/private apps with ~1 GB RAM and sleeps after prolonged inactivity (automatically wakes up on visit within ~15-30 seconds).
- Container local disk is ephemeral across reboots; therefore BuildConnect stores uploaded product images, supplier logos, and delivery proof images persistently in MySQL `MEDIUMBLOB` columns.

---

## 9. Demo Credentials (Seed Data)

| Role | Email | Password |
|---|---|---|
| **Administrator** | `admin@buildconnect.in` | `Admin@BuildConnect2026` |
| **Customer (Hyderabad)** | `karthik.customer@buildconnect.in` | `Demo@1234` |
| **Customer (Guntur)** | `lakshmi.builder@buildconnect.in` | `Demo@1234` |
| **Supplier (Hyderabad)** | `deccan.traders@buildconnect.in` | `Demo@1234` |
| **Supplier (Guntur)** | `amaravati.infra@buildconnect.in` | `Demo@1234` |
| **Supplier (Vijayawada)** | `krishna.steel@buildconnect.in` | `Demo@1234` |
| **Supplier (Narasaraopet)** | `palnadu.bricks@buildconnect.in` | `Demo@1234` |
| **Delivery Staff (Hyderabad)** | `ramesh.delivery@buildconnect.in` | `Demo@1234` |
| **Delivery Staff (Guntur)** | `suresh.delivery@buildconnect.in` | `Demo@1234` |

---

## 10. Running Automated Tests

```bash
pytest tests -v
```

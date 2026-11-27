# Auspify Inventory Management System

A professional web-based inventory administration system built with **Python, Flask, SQLite, Bootstrap 5 and vanilla JavaScript** for the Auspify Technologies Software Development Internship (Task 03).

The application manages products, categories, suppliers, stock receipts, stock issues, physical-count adjustments, low-stock monitoring and nine inventory reports. Stock balances and immutable movement records are written in the same database transaction, and every financial total uses Python `Decimal` arithmetic in **LKR (Rs.)**.

![Inventory dashboard](docs/screenshots/dashboard.png)

---

## Table of contents

1. [Project overview](#1-project-overview)
2. [Objectives](#2-objectives)
3. [Feature summary](#3-feature-summary)
4. [Technology stack](#4-technology-stack)
5. [Project structure](#5-project-structure)
6. [Database architecture](#6-database-architecture)
7. [Stock operations and integrity](#7-stock-operations-and-integrity)
8. [Financial calculations and valuation](#8-financial-calculations-and-valuation)
9. [Low-stock monitoring](#9-low-stock-monitoring)
10. [Search, filtering and pagination](#10-search-filtering-and-pagination)
11. [Reports and CSV export](#11-reports-and-csv-export)
12. [Validation and business rules](#12-validation-and-business-rules)
13. [Routes](#13-routes)
14. [Installation](#14-installation)
15. [Running the application](#15-running-the-application)
16. [Demo data](#16-demo-data)
17. [Testing](#17-testing)
18. [Screenshots](#18-screenshots)
19. [Browser and responsive QA](#19-browser-and-responsive-qa)
20. [Security](#20-security)
21. [Error handling](#21-error-handling)
22. [Known limitations](#22-known-limitations)
23. [GitHub publication](#23-github-publication)
24. [Technical decisions and learning notes](#24-technical-decisions-and-learning-notes)
25. [Author](#25-author)

---

## 1. Project overview

Auspify Inventory is a local inventory administration application for a single administrator. It provides a complete product catalogue, supplier and category management, a permanent stock-movement ledger, low-stock alerts, search and filtering, inventory valuation and CSV-report export.

The stock model is intentionally strict:

- A product's **current stock** is always the running balance of its **stock movements**.
- A stock operation updates the product balance **and** inserts its movement row inside one `BEGIN IMMEDIATE` transaction.
- Movement history is **append-only**. There are no edit or delete routes, and database triggers reject any attempt to modify or delete an existing movement.
- Corrections are recorded as **new adjustment movements** with a reason.

This makes the application suitable for demonstrating real inventory controls rather than a simple CRUD demonstration.

---

## 2. Objectives

- Manage products, categories and suppliers with validated master data.
- Record Stock In, Stock Out and physical-count adjustments accurately and atomically.
- Prevent negative stock and preserve every historical stock movement.
- Monitor low-stock and out-of-stock products dynamically.
- Provide search, filtering, sorting and pagination across the product catalogue and movement ledger.
- Generate nine accurate inventory reports with date/category filters and CSV export.
- Calculate all financial totals with `Decimal` and two-decimal LKR rounding.
- Deliver a responsive, professional interface consistent with the previous internship projects.
- Provide an automated pytest suite that verifies calculations, constraints, routes and reports.

---

## 3. Feature summary

| Area | Features |
|---|---|
| Dashboard | Six dynamic statistics, stock-status doughnut, seven-day movement chart, recent activities, low-stock alerts, quick actions, top categories |
| Products | Add, view, search, filter, sort, paginate, edit, delete when safe, product detail page, automatic `PRD-0001` codes, unique SKU, stock status |
| Categories | Add, edit, delete when unused, product counts, duplicate-name prevention |
| Suppliers | Add, edit, delete when unused, contact details, product/movement references |
| Stock In | Product, quantity, date, supplier, reference, notes, atomic quantity increase, opening-stock support |
| Stock Out | Product, quantity, date, reason, reference, notes, insufficient-stock rejection |
| Stock Adjustment | Actual physical count, live signed-difference preview, required reason, permanent adjustment history |
| Movement history | Immutable ledger with type, signed change, previous/updated balance, supplier, reference, date filters and pagination |
| Low stock | Dedicated page, dynamic status, low/out counts, units-to-reorder metric, quick restock links |
| Search and filters | Product code/name/SKU/category/supplier search; category, stock status, price range and stock range filters; whitelisted sorting |
| Reports | Nine reports, summaries, date/category/query filters, print layout, CSV export of every filtered row |
| Data integrity | Foreign keys, CHECK constraints, partial unique indexes, immutable-movement triggers, optimistic stock-update guard |

---

## 4. Technology stack

| Layer | Technology |
|---|---|
| Backend | Python 3.13.16 (tested), Flask 3.1.3 |
| Database | SQLite 3.50.4, Python `sqlite3` module |
| Frontend | HTML5, CSS3, Bootstrap 5.3.3, Bootstrap Icons 1.11.3, vanilla JavaScript |
| Charts | Chart.js 4.4.1 (pinned CDN) |
| Fonts | Inter and Plus Jakarta Sans (Google Fonts) |
| Testing | pytest 9.2.0 |
| Tooling | Visual Studio Code, Git, GitHub, Claude Code |

No ORM, no blueprints, no build step and no additional Python packages beyond Flask and pytest. This follows the architecture and design conventions of Task 01 and Task 02.

---

## 5. Project structure

```text
Task-03-Inventory-Management-System/
├── app.py                       # Application factory, routes, filters, error handlers
├── database.py                  # Schema, connections, transactions, all SQL
├── validators.py                # Pure server-side form validation and normalisation
├── money.py                     # Decimal money helpers and LKR formatting
├── seed_demo.py                 # Manual demo seeding, idempotent, --reset option
├── requirements.txt
├── README.md
├── .gitignore
├── instance/
│   └── inventory_management.db  # Generated locally; gitignored
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── products.html
│   ├── product_detail.html
│   ├── _product_form.html
│   ├── add_product.html
│   ├── edit_product.html
│   ├── categories.html
│   ├── suppliers.html
│   ├── stock_in.html
│   ├── stock_out.html
│   ├── stock_adjustment.html
│   ├── stock_movements.html
│   ├── low_stock.html
│   ├── reports.html
│   ├── _pagination.html
│   └── error.html
├── static/
│   ├── css/
│   │   ├── style.css            # Shared admin shell (sidebar, topbar, cards, forms)
│   │   └── inventory.css        # Inventory-specific components and reports
│   ├── js/
│   │   └── script.js            # Sidebar, modal, previews, duplicate-submit guard
│   └── images/
│       └── favicon.svg
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_products.py
│   ├── test_categories_suppliers.py
│   ├── test_stock.py
│   ├── test_search_reports.py
│   ├── test_infrastructure.py
│   ├── test_database_core.py
│   └── test_money.py
└── docs/
    ├── QA-REPORT.md
    └── screenshots/
```

---

## 6. Database architecture

The database file is `instance/inventory_management.db`. It is created automatically on application startup, with an empty schema and **no demo data**.

### 6.1 Entity relationship diagram

```text
┌──────────────┐         ┌────────────────┐         ┌──────────────┐
│  categories  │ 1     * │    products    │ *     1 │  suppliers   │
│──────────────│─────────│────────────────│─────────│──────────────│
│ id (PK)      │         │ id (PK)        │         │ id (PK)      │
│ category_name│         │ product_code   │         │ supplier_name│
│ description  │         │ sku            │         │ email        │
│ created_at   │         │ category_id FK │         │ phone        │
└──────────────┘         │ supplier_id FK │         │ address      │
                         │ current_stock  │         │ created_at   │
                         │ minimum_stock  │         └──────────────┘
                         │ maximum_stock  │                  │
                         │ purchase_price │                  │
                         │ selling_price  │                  │
                         └───────┬────────┘                  │
                                 │ 1                         │
                                 │                           │
                                 *                           │
                         ┌───────▼───────────────────────────▼────┐
                         │            stock_movements             │
                         │────────────────────────────────────────│
                         │ id (PK)                                │
                         │ product_id (FK, RESTRICT)              │
                         │ supplier_id (FK, optional, RESTRICT)   │
                         │ movement_type IN / OUT / ADJUSTMENT    │
                         │ quantity                               │
                         │ previous_stock                         │
                         │ updated_stock                          │
                         │ reference_number, reason, notes        │
                         │ movement_date, created_at              │
                         └────────────────────────────────────────┘
```

### 6.2 Tables

#### `categories`

| Column | Type and constraint |
|---|---|
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT |
| `category_name` | TEXT NOT NULL, unique (case-insensitive), 2–60 characters |
| `description` | TEXT |
| `created_at` | TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |

#### `suppliers`

| Column | Type and constraint |
|---|---|
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT |
| `supplier_name` | TEXT NOT NULL, 2–120 characters |
| `email` | TEXT (validated in the application) |
| `phone` | TEXT (validated in the application) |
| `address` | TEXT |
| `created_at` | TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |

#### `products`

| Column | Type and constraint |
|---|---|
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT |
| `product_code` | TEXT NOT NULL UNIQUE — generated as `PRD-0001` |
| `product_name` | TEXT NOT NULL, 2–120 characters |
| `sku` | TEXT NOT NULL, unique case-insensitively |
| `category_id` | INTEGER NOT NULL → `categories(id)` ON DELETE RESTRICT |
| `supplier_id` | INTEGER NULL → `suppliers(id)` ON DELETE RESTRICT |
| `description` | TEXT |
| `purchase_price` | REAL NOT NULL CHECK ≥ 0 |
| `selling_price` | REAL NOT NULL CHECK ≥ 0 |
| `current_stock` | INTEGER NOT NULL DEFAULT 0 CHECK ≥ 0 |
| `minimum_stock` | INTEGER NOT NULL DEFAULT 0 CHECK ≥ 0 |
| `maximum_stock` | INTEGER CHECK (NULL or ≥ `minimum_stock`) |
| `created_at` | TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |

#### `stock_movements`

| Column | Type and constraint |
|---|---|
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT |
| `product_id` | INTEGER NOT NULL → `products(id)` ON DELETE RESTRICT |
| `supplier_id` | INTEGER NULL → `suppliers(id)` ON DELETE RESTRICT |
| `movement_type` | TEXT NOT NULL CHECK IN (`IN`, `OUT`, `ADJUSTMENT`) |
| `quantity` | INTEGER NOT NULL — positive for IN/OUT, signed difference for ADJUSTMENT |
| `previous_stock` | INTEGER NOT NULL CHECK ≥ 0 |
| `updated_stock` | INTEGER NOT NULL CHECK ≥ 0 |
| `reference_number` | TEXT |
| `reason` | TEXT |
| `notes` | TEXT |
| `movement_date` | TEXT NOT NULL, ISO `YYYY-MM-DD`, not in the future |
| `created_at` | TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |

A table-level CHECK enforces the arithmetic:

```sql
CHECK (
    (movement_type = 'IN'
        AND quantity > 0
        AND updated_stock = previous_stock + quantity)
    OR (movement_type = 'OUT'
        AND quantity > 0
        AND updated_stock = previous_stock - quantity)
    OR (movement_type = 'ADJUSTMENT'
        AND quantity <> 0
        AND updated_stock = previous_stock + quantity)
)
```

### 6.3 Relationships and deletion rules

- **Category → product** is one-to-many. A category in use cannot be deleted.
- **Supplier → product** is one-to-many (optional). A supplier linked to products cannot be deleted.
- **Product → stock movement** is one-to-many. A product with any movement history cannot be deleted; this preserves the audit trail.
- **Supplier → stock movement** is one-to-many (optional). A supplier referenced only by historical movements also cannot be deleted.
- Stock movements have **no edit or delete application routes**. Two SQLite triggers (`trg_stock_movements_no_update`, `trg_stock_movements_no_delete`) reject direct updates and deletes with `Stock movement history is immutable.`

### 6.4 Indexes

```sql
CREATE UNIQUE INDEX idx_categories_name
    ON categories(category_name COLLATE NOCASE);

CREATE UNIQUE INDEX idx_products_sku
    ON products(sku COLLATE NOCASE);

CREATE UNIQUE INDEX idx_movements_reference_unique
    ON stock_movements(product_id, movement_type, reference_number)
    WHERE reference_number IS NOT NULL AND TRIM(reference_number) <> '';

-- Plus lookup indexes on category_id, supplier_id, current_stock,
-- movement product/type/date and created_at.
```

The partial unique index prevents the same reference number from being recorded twice for the same product and movement type, while still allowing the same reference across different products (for example, one purchase order with multiple products).

---

## 7. Stock operations and integrity

### 7.1 Atomic transaction pattern

Every stock-changing function in `database.py` uses one transaction helper:

```python
@contextmanager
def transaction():
    db = get_db()
    if db.in_transaction:
        raise RuntimeError("Nested transactions are not supported.")
    db.execute("BEGIN IMMEDIATE")
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    else:
        db.commit()
```

`BEGIN IMMEDIATE` takes SQLite's write lock before the balance is read. A stock operation follows this sequence:

```text
BEGIN IMMEDIATE
  read current_stock
  validate the operation
  UPDATE products
     SET current_stock = :updated
   WHERE id = :product_id AND current_stock = :previous
  if rowcount != 1 -> ROLLBACK (concurrent change)
  INSERT INTO stock_movements (...)
COMMIT
```

If the update succeeds but the movement insert fails (for example, a duplicate reference), the transaction rolls back both changes. The product balance can therefore never change without a corresponding ledger row, and a ledger row can never be written without the balance change.

### 7.2 Stock In

- Increases the product's `current_stock`.
- Requires a product, a positive whole quantity and a transaction date not in the future.
- Optional supplier, reference number and notes.
- Records an `IN` movement with the previous and updated balance.
- The reference number is unique per product and movement type.

### 7.3 Stock Out

- Decreases the product's `current_stock`.
- Requires a reason.
- Rejects the operation **before any write** if the requested quantity exceeds available stock.
- Records an `OUT` movement with the previous and updated balance.

### 7.4 Stock Adjustment — physical quantity vs signed difference

The adjustment form asks for the **actual physical quantity** counted on the shelf. It does not ask for a difference. The server calculates the signed difference:

```text
previous_stock = 10
physical_quantity = 7
quantity (ledger) = 7 - 10 = -3
previous_stock = 10
updated_stock = 7
```

So:

- `physical_quantity` is what the administrator counted.
- `quantity` in the ledger is the **signed difference** (positive or negative).
- `updated_stock` is the new physical balance.
- A zero difference is rejected because no adjustment is needed.
- A reason is mandatory.
- The ledger history shows the adjustment as a new movement; no prior movement is changed.

### 7.5 Opening stock

When a product is added with an initial stock greater than zero, the product row and an `IN` movement are inserted in the same transaction. The movement has reference `OPENING-PRD-0001` and reason `Opening stock`. This means the ledger always reconciles:

```text
current_stock = opening stock + all IN − all OUT ± all adjustments
```

The product edit form does **not** allow `current_stock` to be changed directly. Stock changes must use Stock In, Stock Out or Adjustment.

### 7.6 Duplicate-submission protection

- POST → Redirect → GET on every mutation.
- Submit buttons are disabled after submission by `script.js`.
- A partial unique index protects reference numbers at database level.
- A friendly validation message is shown if the same reference is submitted twice for the same product and movement type.

---

## 8. Financial calculations and valuation

### 8.1 Decimal arithmetic

SQLite stores unit prices in `REAL` columns as required by the task specification, but **all financial calculations use Python `Decimal`**:

- `money.py` parses amounts with `Decimal`, not `float`.
- Prices are rounded to two decimal places using `ROUND_HALF_UP`.
- Line values use `Decimal(quantity) × Decimal(unit_price)`.
- Totals are summed with `Decimal` in Python; SQL is not used to `SUM` monetary expressions.
- The dashboard and reports therefore avoid binary floating-point artifacts such as `0.30000000000000004`.
- Display uses `Rs. 1,234.50`; CSV export uses `1234.50` without the currency symbol.

This design is verified by `tests/test_money.py` and by dashboard/report tests such as:

```python
assert stats["inventory_value"] == Decimal("0.60")
```

### 8.2 Valuation method (documented and consistent)

**Cost basis:** `current_stock × purchase_price`.

| Measure | Formula | Where shown |
|---|---|---|
| Cost value (per product) | `current_stock × purchase_price` | Product detail, reports |
| Retail value (per product) | `current_stock × selling_price` | Product detail, reports |
| Total Inventory Value | sum of cost values | Dashboard card, inventory reports |
| Retail Value | sum of retail values | Dashboard hint, reports |
| Potential Margin | `retail_value − cost_value` | Valuation report |

The dashboard card labelled **Total Inventory Value** always means cost basis. Selling-price valuation is shown separately as **Retail Value**, so the two are never confused.

---

## 9. Low-stock monitoring

Stock status is **derived at query time**, never stored:

```sql
CASE
    WHEN current_stock = 0 THEN 'out'
    WHEN current_stock <= minimum_stock THEN 'low'
    ELSE 'in'
END
```

- **In Stock:** `current_stock > minimum_stock`
- **Low Stock:** `0 < current_stock <= minimum_stock`
- **Out of Stock:** `current_stock = 0`

The dashboard shows separate low-stock and out-of-stock counts. The dedicated `/low-stock` page lists all products at or below their minimum, supports search/category/status filters, calculates **units to reorder**, and links directly to a pre-selected Stock In form.

---

## 10. Search, filtering and pagination

The product list supports:

- Search by product code, name, SKU, category or supplier (and internal ID).
- Category filter.
- Stock status filter (`in`, `low`, `out`).
- Selling-price range.
- Stock-quantity range.
- Sorting by name, code, SKU, category, supplier, stock, price, cost, status or date added, ascending or descending.
- Pagination with page-size selection (10, 15, 25 or 50).

All filters can be combined. The SQL is built with bound parameters; sort columns come from a fixed whitelist. Pagination is clamped so an out-of-range page shows the last valid page rather than an empty result.

The movement ledger supports product, category, movement type, date range, reference/product search and pagination.

---

## 11. Reports and CSV export

| # | Report | Filters | Summary |
|---|---|---|---|
| 1 | Complete Inventory | Search/category | Products, units, cost value, retail value |
| 2 | Available Stock | Search/category | Same |
| 3 | Low Stock | Search/category | Same |
| 4 | Out of Stock | Search/category | Same |
| 5 | Stock In | Search/category/date range | Records, units received, products affected |
| 6 | Stock Out | Search/category/date range | Records, units removed, products affected |
| 7 | Stock Movement History | Search/category/date range | Movements, units in/out, net change |
| 8 | Category-wise Inventory | Search/category | Categories, products, units, cost and retail value |
| 9 | Inventory Valuation | Search/category | Products, units, cost value, retail value, margin |

CSV export uses the same report builder as the on-screen report, so the file and page cannot disagree. Exports include **all filtered rows**, not just the visible page. The response includes:

- `Content-Type: text/csv; charset=utf-8`
- `Content-Disposition: attachment; filename="..."`
- A UTF-8 BOM for Excel compatibility.
- Formula neutralisation for text cells that begin with `=`, `+`, `-`, `@`, tab or carriage return.

The reports page also has a print stylesheet that hides navigation, filters and buttons.

---

## 12. Validation and business rules

| Area | Rules |
|---|---|
| Product | Name required (2–120); SKU required, 2–50 characters, unique case-insensitively; category required and existing; supplier optional and existing; prices valid non-negative amounts; quantities non-negative whole numbers; maximum stock cannot be below minimum stock |
| Category | Name required (2–60), unique case-insensitively; description ≤ 255 characters |
| Supplier | Name required (2–120); email valid if supplied; phone valid (7–15 digits) if supplied; address ≤ 255 characters |
| Stock In | Product exists; quantity ≥ 1 and ≤ 1,000,000; date valid and not in the future; supplier exists if supplied; reference ≤ 50; notes ≤ 500 |
| Stock Out | Same as Stock In plus a required reason; quantity cannot exceed available stock |
| Adjustment | Product exists; physical quantity ≥ 0; reason required; difference cannot be zero; date not in the future |
| Deletion | Product blocked by movement history; category blocked by assigned products; supplier blocked by products or movements |
| Reports | Dates must be valid; end date cannot precede start date |

All validation is repeated on the server; HTML constraints are only a convenience.

---

## 13. Routes

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Dashboard |
| GET | `/products` | Product list with search, filters, sorting and pagination |
| GET, POST | `/products/add` | Add product |
| GET | `/products/<id>` | Product detail and recent movements |
| GET, POST | `/products/<id>/edit` | Edit product information and thresholds |
| POST | `/products/<id>/delete` | Delete a product with no movement history |
| GET | `/categories` | Category table and add/edit form (`?edit=<id>` for edit mode) |
| POST | `/categories/add` | Add category |
| POST | `/categories/<id>/edit` | Update category |
| POST | `/categories/<id>/delete` | Delete an unused category |
| GET | `/suppliers` | Supplier table and add/edit form (`?edit=<id>` for edit mode) |
| POST | `/suppliers/add` | Add supplier |
| POST | `/suppliers/<id>/edit` | Update supplier |
| POST | `/suppliers/<id>/delete` | Delete an unused supplier |
| GET, POST | `/stock-in` | Stock In form and submission |
| GET, POST | `/stock-out` | Stock Out form and submission |
| GET, POST | `/stock-adjustment` | Physical-count adjustment |
| GET | `/stock-movements` | Immutable movement history with filters |
| GET | `/low-stock` | Low/out-of-stock monitoring |
| GET | `/reports` | Nine inventory reports |
| GET | `/reports/export` | CSV export using current filters |

Successful POST requests redirect (302/303-style PRG); validation failures re-render with HTTP 400; missing records return 404; wrong methods return 405; unexpected errors return a branded 500 page.

---

## 14. Installation

### Prerequisites

- Python 3.11 or newer (tested on Python 3.13.16)
- Git (for publication)
- A modern browser

### Windows PowerShell

```powershell
cd D:\Project\Auspify\Task-03-Inventory-Management-System
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, you can run commands directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

### macOS / Linux

```bash
cd Task-03-Inventory-Management-System
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` contains:

```text
Flask==3.1.3
pytest==9.2.0
```

---

## 15. Running the application

With the virtual environment active:

```bash
python app.py
```

Or with the Flask CLI:

```bash
flask --app app run
```

Open `http://127.0.0.1:5000`.

If port 5000 is already in use by another project:

```bash
flask --app app run --port 5057
```

On first startup the application creates `instance/inventory_management.db` with an empty schema. **No demo data is inserted automatically.**

---

## 16. Demo data

The optional seed script adds six categories, seven suppliers, thirty realistic products and a consistent movement history including low-stock, out-of-stock and adjustment examples.

```bash
# Add missing demo records (safe to run repeatedly)
python seed_demo.py

# Drop all inventory data and reseed from scratch
python seed_demo.py --reset
```

On Windows without activation:

```powershell
.\.venv\Scripts\python.exe seed_demo.py
.\.venv\Scripts\python.exe seed_demo.py --reset
```

Notes:

- Seeding is idempotent: products are matched by SKU, categories by name, suppliers by name.
- Every demo movement is written through the same atomic stock functions as the application, so the demo ledger reconciles with each product's `current_stock`.
- Product creation dates are backdated to the first demo movement for realistic history.
- `--reset` is a developer utility that drops and recreates the tables. It is destructive and is not exposed through the web application.
- Demo passwords/secrets do not exist; the app has no authentication layer.

---

## 17. Testing

The suite uses pytest and a fresh temporary SQLite database for every test, so the real instance database is never touched.

```bash
python -m pytest -q
```

Verified result on 27 November 2026 (timing varies with machine load):

```text
103 passed
```

Test modules:

| File | Main coverage |
|---|---|
| `tests/test_database_core.py` | Schema, foreign keys, CRUD, stock math, rollback, immutable triggers, deletion guards, Decimal valuation |
| `tests/test_products.py` | Product add/view/edit/delete, duplicate SKU, numeric validation, opening movements, detail page, pagination, 404s |
| `tests/test_categories_suppliers.py` | Category/supplier CRUD, duplicate category, deletion guards, validation, movement-only supplier reference |
| `tests/test_stock.py` | Stock In/Out/Adjustment, insufficient stock, reference duplicates, atomic rollback, dynamic status, history filters, missing product |
| `tests/test_search_reports.py` | Search fields, all filters, sorting, low-stock page, nine reports, date/category filters, valuation, CSV export and formula safety, movement pagination |
| `tests/test_infrastructure.py` | Dynamic dashboard, empty state, persistence across app instances, idempotent schema/seed, 405/404/500 pages, security headers, invalid forms |
| `tests/test_money.py` | Decimal parsing, half-up rounding, exact sums, LKR formatting |

Run one module or one test verbosely:

```bash
python -m pytest tests/test_stock.py -v
python -m pytest tests/test_stock.py::test_adjustment_uses_physical_count_and_signed_difference -v
```

See `docs/QA-REPORT.md` for the full requirement-to-test mapping, browser QA matrix and actual results.

---

## 18. Screenshots

### Dashboard

![Dashboard](docs/screenshots/dashboard.png)

### Products

![Products](docs/screenshots/products.png)

### Add product

![Add product](docs/screenshots/add-product.png)

### Product detail

![Product detail](docs/screenshots/product-detail.png)

### Stock In with live product preview

![Stock In](docs/screenshots/stock-in.png)

### Low-stock monitor

![Low stock](docs/screenshots/low-stock.png)

### Stock movement history

![Stock movements](docs/screenshots/stock-movements.png)

### Reports

![Reports](docs/screenshots/reports.png)

### Categories

![Categories](docs/screenshots/categories.png)

### Responsive views

| Tablet dashboard | Mobile dashboard | Mobile products |
|---|---|---|
| ![Tablet dashboard](docs/screenshots/dashboard-tablet.png) | ![Mobile dashboard](docs/screenshots/dashboard-mobile.png) | ![Mobile products](docs/screenshots/products-mobile.png) |

All screenshots were captured from the running application with demo data.

---

## 19. Browser and responsive QA

Browser QA was performed with headless Chrome at exact viewports:

| Viewport | Pages | Result |
|---|---|---|
| 1440 × 1200 / 1400 | Dashboard, Products, Add Product, Product Detail, Stock In, Low Stock, Movement History, Reports, Categories | Pass |
| 820 × 1180 | Dashboard | Pass |
| 390 × 1400 | Dashboard, Products | Pass |

Checks performed:

- `document.documentElement.scrollWidth === clientWidth` at every viewport (no page-level horizontal overflow).
- Tables use their own responsive horizontal scroll on small screens.
- Zero console errors and zero uncaught page errors.
- Chart.js rendered the seven-day movement chart and status doughnut.
- Stock In preview showed the current balance, supplier auto-fill and post-receipt balance.
- Stock Out preview enforced the maximum quantity and displayed an insufficient-stock preview.
- Stock Adjustment preview calculated the signed difference live (−2 in the tested case).
- Delete confirmation modal opened with the correct record name.
- Mobile sidebar opened, was visible, and closed with Escape.

---

## 20. Security

- Parameterised SQL everywhere; no string interpolation of user values.
- Sorting uses a fixed whitelist; limits/offsets are cast to integers.
- Jinja autoescaping protects rendered text.
- Server-side validation is authoritative; HTML validation is supplementary.
- `PRAGMA foreign_keys = ON` on every connection.
- CHECK constraints enforce non-negative balances and movement arithmetic.
- Immutable-movement triggers prevent history tampering.
- CSV formula neutralisation prevents spreadsheet formula injection.
- Security headers: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
- Secret key can be supplied through the `SECRET_KEY` environment variable.
- No authentication is included (see limitations).

---

## 21. Error handling

| Status | Behaviour |
|---|---|
| 400 | Validation errors re-render the form with field messages, preserved values and HTTP 400 |
| 404 | Branded page for missing pages, products, categories, suppliers or records |
| 405 | Branded page for unsupported methods (e.g. GET on a POST-only delete route) |
| 500 | Branded page; the exception is logged by Flask |
| Flash messages | `success`, `danger`, `warning`, `info`; auto-dismiss after six seconds |

Database domain exceptions (`DuplicateRecordError`, `BusinessRuleError`, `InsufficientStockError`, `DuplicateReferenceError`, `ConflictError`) are translated into clear user messages rather than tracebacks.

---

## 22. Known limitations

- SQLite is a single-node embedded database; a client/server database would be needed for high-concurrency multi-branch deployment.
- The Flask development server is used; deploy behind a production WSGI server for real use.
- No authentication, roles or audit-of-user identity (not requested for Task 03).
- No barcode scanning, purchase orders, sales orders or multi-warehouse transfers.
- Unit prices are stored in SQLite `REAL` as specified; calculations avoid floats by converting to `Decimal` in Python. A production system with stricter storage requirements could store integer cents.
- Reports export CSV only; PDF/Excel output is not included.
- Chart.js, Bootstrap and Google Fonts are loaded from pinned CDNs; charts require network access, while the rest of the interface degrades gracefully.
- `seed_demo.py --reset` is destructive and should never be run against data that matters.

---

## 23. GitHub publication

### Option A — publish inside the existing Auspify monorepo

From `D:\Project\Auspify`:

```powershell
git status
git add Task-03-Inventory-Management-System
git commit -m "feat: complete Task 03 Inventory Management System"
git push origin main
```

Only the Task 03 directory is added. Task 01 and Task 02 are not modified.

### Option B — publish as a standalone repository

```powershell
cd D:\Project\Auspify\Task-03-Inventory-Management-System
git init
git add .
git commit -m "feat: complete Task 03 Inventory Management System"
git branch -M main
git remote add origin https://github.com/<your-username>/auspify-inventory-management.git
git push -u origin main
```

Before pushing:

1. Confirm `.gitignore` excludes `.venv/`, `__pycache__/`, `instance/*.db`, `.env` and IDE files.
2. Confirm `requirements.txt` is present.
3. Confirm `docs/screenshots/` is included (screenshots are documentation, not runtime data).
4. Do **not** commit the demo database; reviewers can run `python seed_demo.py` themselves.
5. Optionally add repository topics such as `flask`, `sqlite`, `inventory-management`, `python`, `bootstrap5`.

---

## 24. Technical decisions and learning notes

### Why an application factory?

`create_app(test_config)` lets tests create an isolated application with a temporary database. The same factory is used by the development server, so test and production code paths are identical.

### Why is all SQL in `database.py`?

Routes should describe user intent, not database mechanics. Keeping SQL in one module makes it easier to audit parameter binding, transactions and report queries. Routes never build SQL strings.

### Why a ledger instead of only a stock column?

`products.current_stock` is a running balance; `stock_movements` is the passbook. If only the balance existed, there would be no way to explain how it changed. Every operation writes both.

### Why `BEGIN IMMEDIATE`?

SQLite's deferred transactions can allow a write lock to be acquired later. `BEGIN IMMEDIATE` acquires it before reading the balance, reducing lost-update races. The conditional `UPDATE ... WHERE current_stock = :previous` adds a second guard, and the database CHECK prevents negative stock.

### Why does a failed Stock In not leave a half-updated balance?

The balance update and movement insert are inside the same transaction. On any exception, `transaction()` calls `ROLLBACK`. Tests simulate a ledger failure and verify the stock balance is unchanged.

### Why can movement history not be edited?

Inventory auditability depends on history being permanent. If a mistake is discovered, a new adjustment explains the correction. Database triggers enforce immutability even outside the web routes.

### How does low-stock monitoring work?

It is a derived query, not a stored flag. When stock changes, the next page load recalculates status from `current_stock` and `minimum_stock`. There is no stale status field to update.

### How is inventory valuation calculated?

Cost basis: `stock × purchase_price`. Selling-price value is shown separately. `money.py` performs the multiplication and quantisation in `Decimal`, and report summaries sum `Decimal` values in Python.

### How do reports work?

Each report is a read-only query/aggregation. The route builds columns and summary metadata, and the same report object feeds both the HTML table and the CSV writer. Date and category filters are applied to the query, and CSV exports all matching rows.

### How do the automated tests work?

Each test gets a fresh temporary SQLite file. The Flask test client sends real HTTP requests; tests then query SQLite directly to verify both the response and the stored state. This checks routes, validation, transactions and database constraints together.

---

## 25. Author

**Pasindu Dilshan Hettiarachchi**  
Software Development Internship — Task 03  
Auspify Technologies

Built with Flask, SQLite, Bootstrap 5 and a permanent stock-movement ledger.

"""SQLite persistence layer for the Inventory Management System.

All SQL lives in this module.  Application routes never construct SQL.

The two invariants that matter most:

1. ``products.current_stock`` and the corresponding immutable
   ``stock_movements`` row are written inside one ``BEGIN IMMEDIATE``
   transaction.  If either write fails, both are rolled back.
2. Financial totals are calculated in Python with ``Decimal`` (see
   ``money.py``); SQLite only stores the two-decimal unit prices.
"""

from __future__ import annotations

import math
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, timedelta

from flask import current_app, g

from money import ZERO, line_value, money_to_storage, quantize_money, to_decimal


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    category_name TEXT NOT NULL COLLATE NOCASE,
    description   TEXT,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(category_name)) BETWEEN 2 AND 60)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_categories_name
    ON categories(category_name COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS suppliers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier_name TEXT NOT NULL,
    email         TEXT,
    phone         TEXT,
    address       TEXT,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(supplier_name)) BETWEEN 2 AND 120)
);

CREATE INDEX IF NOT EXISTS idx_suppliers_name
    ON suppliers(supplier_name COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS products (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    product_code   TEXT NOT NULL UNIQUE,
    product_name   TEXT NOT NULL,
    sku            TEXT NOT NULL COLLATE NOCASE,
    category_id    INTEGER NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
    supplier_id    INTEGER REFERENCES suppliers(id) ON DELETE RESTRICT,
    description    TEXT,
    purchase_price REAL NOT NULL DEFAULT 0 CHECK (purchase_price >= 0),
    selling_price  REAL NOT NULL DEFAULT 0 CHECK (selling_price >= 0),
    current_stock  INTEGER NOT NULL DEFAULT 0 CHECK (current_stock >= 0),
    minimum_stock  INTEGER NOT NULL DEFAULT 0 CHECK (minimum_stock >= 0),
    maximum_stock  INTEGER CHECK (maximum_stock IS NULL OR maximum_stock >= minimum_stock),
    created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(product_name)) BETWEEN 2 AND 120),
    CHECK (length(trim(sku)) BETWEEN 2 AND 50),
    CHECK (product_code LIKE 'PRD-%')
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_products_sku
    ON products(sku COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_products_supplier ON products(supplier_id);
CREATE INDEX IF NOT EXISTS idx_products_stock ON products(current_stock);
CREATE INDEX IF NOT EXISTS idx_products_created ON products(created_at);

CREATE TABLE IF NOT EXISTS stock_movements (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id       INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    supplier_id      INTEGER REFERENCES suppliers(id) ON DELETE RESTRICT,
    movement_type    TEXT NOT NULL CHECK (movement_type IN ('IN', 'OUT', 'ADJUSTMENT')),
    quantity         INTEGER NOT NULL,
    previous_stock   INTEGER NOT NULL CHECK (previous_stock >= 0),
    updated_stock    INTEGER NOT NULL CHECK (updated_stock >= 0),
    reference_number TEXT,
    reason           TEXT,
    notes            TEXT,
    movement_date    TEXT NOT NULL CHECK (movement_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    created_at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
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
);

CREATE INDEX IF NOT EXISTS idx_movements_product ON stock_movements(product_id);
CREATE INDEX IF NOT EXISTS idx_movements_type_date
    ON stock_movements(movement_type, movement_date);
CREATE INDEX IF NOT EXISTS idx_movements_date
    ON stock_movements(movement_date DESC);
CREATE INDEX IF NOT EXISTS idx_movements_supplier ON stock_movements(supplier_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_movements_reference_unique
    ON stock_movements(product_id, movement_type, reference_number)
    WHERE reference_number IS NOT NULL AND TRIM(reference_number) <> '';

-- The ledger is append-only.  Corrections must be made as new adjustments.
CREATE TRIGGER IF NOT EXISTS trg_stock_movements_no_update
BEFORE UPDATE ON stock_movements
BEGIN
    SELECT RAISE(ABORT, 'Stock movement history is immutable.');
END;

CREATE TRIGGER IF NOT EXISTS trg_stock_movements_no_delete
BEFORE DELETE ON stock_movements
BEGIN
    SELECT RAISE(ABORT, 'Stock movement history is immutable.');
END;
"""


# ---------------------------------------------------------------------------
# Domain exceptions
# ---------------------------------------------------------------------------

class InventoryError(Exception):
    """Base class for expected inventory business errors."""


class RecordNotFoundError(InventoryError):
    """A requested record does not exist."""


class DuplicateRecordError(InventoryError):
    """A unique field is already in use."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


class BusinessRuleError(InventoryError):
    """An operation would violate an inventory rule."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


class ConflictError(InventoryError):
    """A concurrent write changed the record before this operation completed."""


class InsufficientStockError(BusinessRuleError):
    """A stock-out request exceeds the available quantity."""

    def __init__(self, available: int):
        super().__init__(
            f"Insufficient stock. Only {available} unit(s) are available."
        )
        self.available = available


class DuplicateReferenceError(DuplicateRecordError):
    """The same reference number was already used for this product/type."""


# ---------------------------------------------------------------------------
# Connection and transaction management
# ---------------------------------------------------------------------------

def get_db() -> sqlite3.Connection:
    """Return the request-scoped SQLite connection."""
    if "db" not in g:
        database_path = current_app.config["DATABASE"]
        parent = os.path.dirname(database_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        connection = sqlite3.connect(database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        # Explicit transaction control: every multi-step write uses transaction().
        connection.isolation_level = None
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        g.db = connection
    return g.db


def close_db(exception=None) -> None:  # noqa: ARG001 - Flask teardown signature
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db() -> None:
    """Create the schema if it does not exist.  Never inserts demo data."""
    db = get_db()
    db.executescript(SCHEMA)


def reset_database() -> None:
    """Drop and recreate all tables.  Used only by the demo seed script/tests.

    The immutability triggers intentionally block DELETE on stock_movements,
    so a full development reset must drop the table rather than delete rows.
    """
    db = get_db()
    db.executescript(
        """
        DROP TRIGGER IF EXISTS trg_stock_movements_no_update;
        DROP TRIGGER IF EXISTS trg_stock_movements_no_delete;
        DROP TABLE IF EXISTS stock_movements;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS suppliers;
        DROP TABLE IF EXISTS categories;
        """
    )
    db.executescript(SCHEMA)


@contextmanager
def transaction():
    """Run a group of writes atomically.

    BEGIN IMMEDIATE takes SQLite's write lock up front, so the balance read
    and the ledger insert cannot interleave with another writer.
    """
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


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
    os.makedirs(app.instance_path, exist_ok=True)
    database_path = app.config["DATABASE"]
    parent = os.path.dirname(database_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with app.app_context():
        init_db()


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _rows_to_dicts(rows) -> list[dict]:
    return [dict(row) for row in rows]


def _clean_optional(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def stock_status(current_stock: int, minimum_stock: int) -> str:
    """Return 'in', 'low', or 'out' for a product."""
    if int(current_stock) == 0:
        return "out"
    if int(current_stock) <= int(minimum_stock):
        return "low"
    return "in"


def _decorate_product(row) -> dict:
    """Convert a product row to a dict with Decimal money and derived values."""
    data = dict(row)
    stock = int(data["current_stock"])
    minimum = int(data["minimum_stock"])
    data["stock_status"] = data.get("stock_status") or stock_status(stock, minimum)
    data["purchase_price"] = to_decimal(data["purchase_price"])
    data["selling_price"] = to_decimal(data["selling_price"])
    data["cost_value"] = line_value(stock, data["purchase_price"])
    data["retail_value"] = line_value(stock, data["selling_price"])
    data["margin_value"] = quantize_money(data["retail_value"] - data["cost_value"])
    return data


def _category_exists(db: sqlite3.Connection, category_id: int) -> bool:
    return db.execute(
        "SELECT 1 FROM categories WHERE id = ?", (category_id,)
    ).fetchone() is not None


def _supplier_exists(db: sqlite3.Connection, supplier_id: int) -> bool:
    return db.execute(
        "SELECT 1 FROM suppliers WHERE id = ?", (supplier_id,)
    ).fetchone() is not None


def _ensure_unique_sku(
    db: sqlite3.Connection, sku: str, exclude_product_id: int | None = None
) -> None:
    if exclude_product_id is None:
        row = db.execute(
            "SELECT id FROM products WHERE sku COLLATE NOCASE = ?", (sku,)
        ).fetchone()
    else:
        row = db.execute(
            "SELECT id FROM products WHERE sku COLLATE NOCASE = ? AND id <> ?",
            (sku, exclude_product_id),
        ).fetchone()
    if row is not None:
        raise DuplicateRecordError(
            "This SKU is already used by another product.", field="sku"
        )


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------

def list_categories() -> list[dict]:
    rows = get_db().execute(
        """
        SELECT c.id, c.category_name, c.description, c.created_at,
               COUNT(p.id) AS product_count
        FROM categories c
        LEFT JOIN products p ON p.category_id = c.id
        GROUP BY c.id
        ORDER BY c.category_name COLLATE NOCASE ASC
        """
    ).fetchall()
    return _rows_to_dicts(rows)


def list_category_options() -> list[dict]:
    rows = get_db().execute(
        "SELECT id, category_name FROM categories ORDER BY category_name COLLATE NOCASE ASC"
    ).fetchall()
    return _rows_to_dicts(rows)


def get_category(category_id: int) -> dict | None:
    row = get_db().execute(
        "SELECT id, category_name, description, created_at FROM categories WHERE id = ?",
        (category_id,),
    ).fetchone()
    return dict(row) if row else None


def create_category(category_name: str, description: str | None = None) -> int:
    try:
        with transaction() as db:
            cursor = db.execute(
                "INSERT INTO categories (category_name, description) VALUES (?, ?)",
                (category_name, _clean_optional(description)),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        if "categories.category_name" in str(exc):
            raise DuplicateRecordError(
                "A category with this name already exists.", field="category_name"
            ) from exc
        raise


def update_category(
    category_id: int, category_name: str, description: str | None = None
) -> None:
    try:
        with transaction() as db:
            if not _category_exists(db, category_id):
                raise RecordNotFoundError("Category not found.")
            db.execute(
                "UPDATE categories SET category_name = ?, description = ? WHERE id = ?",
                (category_name, _clean_optional(description), category_id),
            )
    except sqlite3.IntegrityError as exc:
        if "categories.category_name" in str(exc):
            raise DuplicateRecordError(
                "A category with this name already exists.", field="category_name"
            ) from exc
        raise


def delete_category(category_id: int) -> None:
    with transaction() as db:
        category = db.execute(
            "SELECT category_name FROM categories WHERE id = ?", (category_id,)
        ).fetchone()
        if category is None:
            raise RecordNotFoundError("Category not found.")
        product_count = db.execute(
            "SELECT COUNT(*) FROM products WHERE category_id = ?", (category_id,)
        ).fetchone()[0]
        if product_count:
            raise BusinessRuleError(
                f"“{category['category_name']}” is assigned to {product_count} "
                "product(s). Reassign or delete those products first.",
                field="category_id",
            )
        db.execute("DELETE FROM categories WHERE id = ?", (category_id,))


# ---------------------------------------------------------------------------
# Suppliers
# ---------------------------------------------------------------------------

def list_suppliers() -> list[dict]:
    rows = get_db().execute(
        """
        SELECT s.id, s.supplier_name, s.email, s.phone, s.address, s.created_at,
               COUNT(DISTINCT p.id) AS product_count,
               (SELECT COUNT(*) FROM stock_movements m WHERE m.supplier_id = s.id)
                   AS movement_count
        FROM suppliers s
        LEFT JOIN products p ON p.supplier_id = s.id
        GROUP BY s.id
        ORDER BY s.supplier_name COLLATE NOCASE ASC
        """
    ).fetchall()
    return _rows_to_dicts(rows)


def list_supplier_options() -> list[dict]:
    rows = get_db().execute(
        "SELECT id, supplier_name FROM suppliers ORDER BY supplier_name COLLATE NOCASE ASC"
    ).fetchall()
    return _rows_to_dicts(rows)


def get_supplier(supplier_id: int) -> dict | None:
    row = get_db().execute(
        """
        SELECT id, supplier_name, email, phone, address, created_at
        FROM suppliers WHERE id = ?
        """,
        (supplier_id,),
    ).fetchone()
    return dict(row) if row else None


def create_supplier(
    supplier_name: str,
    email: str | None = None,
    phone: str | None = None,
    address: str | None = None,
) -> int:
    with transaction() as db:
        cursor = db.execute(
            """
            INSERT INTO suppliers (supplier_name, email, phone, address)
            VALUES (?, ?, ?, ?)
            """,
            (
                supplier_name,
                _clean_optional(email),
                _clean_optional(phone),
                _clean_optional(address),
            ),
        )
        return int(cursor.lastrowid)


def update_supplier(
    supplier_id: int,
    supplier_name: str,
    email: str | None = None,
    phone: str | None = None,
    address: str | None = None,
) -> None:
    with transaction() as db:
        if not _supplier_exists(db, supplier_id):
            raise RecordNotFoundError("Supplier not found.")
        db.execute(
            """
            UPDATE suppliers
            SET supplier_name = ?, email = ?, phone = ?, address = ?
            WHERE id = ?
            """,
            (
                supplier_name,
                _clean_optional(email),
                _clean_optional(phone),
                _clean_optional(address),
                supplier_id,
            ),
        )


def delete_supplier(supplier_id: int) -> None:
    with transaction() as db:
        supplier = db.execute(
            "SELECT supplier_name FROM suppliers WHERE id = ?", (supplier_id,)
        ).fetchone()
        if supplier is None:
            raise RecordNotFoundError("Supplier not found.")
        product_count = db.execute(
            "SELECT COUNT(*) FROM products WHERE supplier_id = ?", (supplier_id,)
        ).fetchone()[0]
        movement_count = db.execute(
            "SELECT COUNT(*) FROM stock_movements WHERE supplier_id = ?",
            (supplier_id,),
        ).fetchone()[0]
        if product_count or movement_count:
            reasons = []
            if product_count:
                reasons.append(f"{product_count} product(s)")
            if movement_count:
                reasons.append(f"{movement_count} stock movement(s)")
            raise BusinessRuleError(
                f"“{supplier['supplier_name']}” is referenced by "
                f"{' and '.join(reasons)}. It cannot be deleted while linked.",
                field="supplier_id",
            )
        db.execute("DELETE FROM suppliers WHERE id = ?", (supplier_id,))


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

PRODUCT_SELECT = """
SELECT p.id, p.product_code, p.product_name, p.sku,
       p.category_id, p.supplier_id, p.description,
       p.purchase_price, p.selling_price, p.current_stock,
       p.minimum_stock, p.maximum_stock, p.created_at,
       c.category_name, s.supplier_name,
       CASE
           WHEN p.current_stock = 0 THEN 'out'
           WHEN p.current_stock <= p.minimum_stock THEN 'low'
           ELSE 'in'
       END AS stock_status
FROM products p
JOIN categories c ON c.id = p.category_id
LEFT JOIN suppliers s ON s.id = p.supplier_id
"""

PRODUCT_JOINS = """
FROM products p
JOIN categories c ON c.id = p.category_id
LEFT JOIN suppliers s ON s.id = p.supplier_id
"""

SORT_SQL = {
    "name": "p.product_name COLLATE NOCASE",
    "sku": "p.sku COLLATE NOCASE",
    "code": "p.product_code COLLATE NOCASE",
    "category": "c.category_name COLLATE NOCASE",
    "supplier": "COALESCE(s.supplier_name, '') COLLATE NOCASE",
    "stock": "p.current_stock",
    "price": "p.selling_price",
    "cost": "p.purchase_price",
    "created": "p.created_at",
    "status": (
        "CASE WHEN p.current_stock = 0 THEN 0 "
        "WHEN p.current_stock <= p.minimum_stock THEN 1 ELSE 2 END"
    ),
}


def _product_where(filters: dict | None, force_status: str | None = None):
    filters = filters or {}
    clauses: list[str] = []
    params: list = []

    query_text = (filters.get("q") or "").strip()
    if query_text:
        like = f"%{query_text}%"
        clauses.append(
            "(p.product_code LIKE ? OR p.product_name LIKE ? OR p.sku LIKE ? "
            "OR CAST(p.id AS TEXT) LIKE ? OR c.category_name LIKE ? "
            "OR COALESCE(s.supplier_name, '') LIKE ?)"
        )
        params.extend([like, like, like, like, like, like])

    category_id = filters.get("category_id")
    if category_id:
        clauses.append("p.category_id = ?")
        params.append(int(category_id))

    status = force_status or filters.get("status")
    if status == "in":
        clauses.append("p.current_stock > p.minimum_stock")
    elif status == "low":
        clauses.append("p.current_stock > 0 AND p.current_stock <= p.minimum_stock")
    elif status == "out":
        clauses.append("p.current_stock = 0")
    elif status == "available":
        clauses.append("p.current_stock > 0")
    elif status == "at_or_below_min":
        clauses.append("p.current_stock <= p.minimum_stock")

    price_min = filters.get("price_min")
    if price_min is not None:
        clauses.append("p.selling_price >= ?")
        params.append(float(price_min))
    price_max = filters.get("price_max")
    if price_max is not None:
        clauses.append("p.selling_price <= ?")
        params.append(float(price_max))

    stock_min = filters.get("stock_min")
    if stock_min is not None:
        clauses.append("p.current_stock >= ?")
        params.append(int(stock_min))
    stock_max = filters.get("stock_max")
    if stock_max is not None:
        clauses.append("p.current_stock <= ?")
        params.append(int(stock_max))

    return clauses, params


def _count_products(clauses: list[str], params: list) -> int:
    sql = "SELECT COUNT(*) " + PRODUCT_JOINS
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    return int(get_db().execute(sql, params).fetchone()[0])


def _query_products(
    clauses: list[str],
    params: list,
    *,
    order_sql: str = "p.product_name COLLATE NOCASE ASC, p.id ASC",
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    sql = PRODUCT_SELECT
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY " + order_sql
    query_params = list(params)
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        query_params.extend([int(limit), int(offset)])
    rows = get_db().execute(sql, query_params).fetchall()
    return [_decorate_product(row) for row in rows]


def list_products(filters: dict | None, page: int = 1, per_page: int = 15):
    clauses, params = _product_where(filters)
    total = _count_products(clauses, params)

    sort_key = (filters or {}).get("sort", "name")
    sort_sql = SORT_SQL.get(sort_key, SORT_SQL["name"])
    order = "DESC" if (filters or {}).get("order") == "desc" else "ASC"
    order_sql = f"{sort_sql} {order}, p.id ASC"

    per_page = max(1, min(int(per_page), 100))
    total_pages = max(1, math.ceil(total / per_page))
    page = min(max(1, int(page)), total_pages)
    offset = (page - 1) * per_page
    rows = _query_products(
        clauses, params, order_sql=order_sql, limit=per_page, offset=offset
    )
    return rows, total


def get_product(product_id: int) -> dict | None:
    row = get_db().execute(
        PRODUCT_SELECT + " WHERE p.id = ?", (product_id,)
    ).fetchone()
    return _decorate_product(row) if row else None


def list_product_options() -> list[dict]:
    rows = get_db().execute(
        """
        SELECT p.id, p.product_code, p.product_name, p.sku,
               p.current_stock, p.minimum_stock, p.maximum_stock,
               p.category_id, p.supplier_id,
               c.category_name, s.supplier_name
        FROM products p
        JOIN categories c ON c.id = p.category_id
        LEFT JOIN suppliers s ON s.id = p.supplier_id
        ORDER BY p.product_name COLLATE NOCASE ASC
        """
    ).fetchall()
    return _rows_to_dicts(rows)


def create_product(
    data: dict, initial_stock: int = 0, created_at: str | None = None
) -> int:
    """Insert a product and (when initial stock > 0) its opening movement.

    The product row and opening movement are committed in the same
    transaction, so the ledger always reconciles with ``current_stock``.
    ``created_at`` is used only by the demo seed script to keep sample history
    chronologically realistic; the application always leaves it to the schema
    default.
    """
    initial_stock = int(initial_stock)
    if initial_stock < 0:
        raise BusinessRuleError("Initial stock cannot be negative.", field="current_stock")

    supplier_id = data.get("supplier_id")
    supplier_id = int(supplier_id) if supplier_id else None
    category_id = int(data["category_id"])

    try:
        with transaction() as db:
            if not _category_exists(db, category_id):
                raise BusinessRuleError("Select a valid category.", field="category_id")
            if supplier_id is not None and not _supplier_exists(db, supplier_id):
                raise BusinessRuleError("Select a valid supplier.", field="supplier_id")
            _ensure_unique_sku(db, data["sku"])

            temporary_code = f"PRD-TMP-{uuid.uuid4().hex[:12].upper()}"
            cursor = db.execute(
                """
                INSERT INTO products (
                    product_code, product_name, sku, category_id, supplier_id,
                    description, purchase_price, selling_price,
                    current_stock, minimum_stock, maximum_stock, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP))
                """,
                (
                    temporary_code,
                    data["product_name"],
                    data["sku"],
                    category_id,
                    supplier_id,
                    _clean_optional(data.get("description")),
                    money_to_storage(data["purchase_price"]),
                    money_to_storage(data["selling_price"]),
                    initial_stock,
                    int(data["minimum_stock"]),
                    int(data["maximum_stock"]) if data.get("maximum_stock") is not None else None,
                    created_at,
                ),
            )
            product_id = int(cursor.lastrowid)
            product_code = f"PRD-{product_id:04d}"
            db.execute(
                "UPDATE products SET product_code = ? WHERE id = ?",
                (product_code, product_id),
            )

            if initial_stock > 0:
                _insert_movement(
                    db,
                    product_id=product_id,
                    supplier_id=supplier_id,
                    movement_type="IN",
                    quantity=initial_stock,
                    previous_stock=0,
                    updated_stock=initial_stock,
                    reference_number=f"OPENING-{product_code}",
                    reason="Opening stock",
                    notes="Automatically recorded when the product was created.",
                    movement_date=date.today().isoformat(),
                )
            return product_id
    except sqlite3.IntegrityError as exc:
        message = str(exc)
        if "products.sku" in message:
            raise DuplicateRecordError(
                "This SKU is already used by another product.", field="sku"
            ) from exc
        if "FOREIGN KEY" in message:
            raise BusinessRuleError(
                "The selected category or supplier no longer exists.",
                field="category_id",
            ) from exc
        raise


def update_product(product_id: int, data: dict) -> None:
    """Update descriptive product fields only.

    ``current_stock`` is deliberately not updated here: stock changes must go
    through Stock In / Stock Out / Adjustment so every change has a ledger row.
    """
    supplier_id = data.get("supplier_id")
    supplier_id = int(supplier_id) if supplier_id else None
    category_id = int(data["category_id"])

    try:
        with transaction() as db:
            existing = db.execute(
                "SELECT id FROM products WHERE id = ?", (product_id,)
            ).fetchone()
            if existing is None:
                raise RecordNotFoundError("Product not found.")
            if not _category_exists(db, category_id):
                raise BusinessRuleError("Select a valid category.", field="category_id")
            if supplier_id is not None and not _supplier_exists(db, supplier_id):
                raise BusinessRuleError("Select a valid supplier.", field="supplier_id")
            _ensure_unique_sku(db, data["sku"], exclude_product_id=product_id)
            db.execute(
                """
                UPDATE products
                SET product_name = ?, sku = ?, category_id = ?, supplier_id = ?,
                    description = ?, purchase_price = ?, selling_price = ?,
                    minimum_stock = ?, maximum_stock = ?
                WHERE id = ?
                """,
                (
                    data["product_name"],
                    data["sku"],
                    category_id,
                    supplier_id,
                    _clean_optional(data.get("description")),
                    money_to_storage(data["purchase_price"]),
                    money_to_storage(data["selling_price"]),
                    int(data["minimum_stock"]),
                    int(data["maximum_stock"]) if data.get("maximum_stock") is not None else None,
                    product_id,
                ),
            )
    except sqlite3.IntegrityError as exc:
        message = str(exc)
        if "products.sku" in message:
            raise DuplicateRecordError(
                "This SKU is already used by another product.", field="sku"
            ) from exc
        if "FOREIGN KEY" in message:
            raise BusinessRuleError(
                "The selected category or supplier no longer exists.",
                field="category_id",
            ) from exc
        raise


def delete_product(product_id: int) -> None:
    with transaction() as db:
        product = db.execute(
            "SELECT product_code, product_name, current_stock FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()
        if product is None:
            raise RecordNotFoundError("Product not found.")
        movement_count = db.execute(
            "SELECT COUNT(*) FROM stock_movements WHERE product_id = ?",
            (product_id,),
        ).fetchone()[0]
        if movement_count:
            raise BusinessRuleError(
                f"“{product['product_name']}” has {movement_count} stock movement(s) "
                "and cannot be deleted. Stock history is permanent; keep the product "
                "or record an adjustment instead.",
                field="product_id",
            )
        if int(product["current_stock"]) > 0:
            raise BusinessRuleError(
                "This product still has stock on hand and cannot be deleted.",
                field="product_id",
            )
        db.execute("DELETE FROM products WHERE id = ?", (product_id,))


# ---------------------------------------------------------------------------
# Stock operations (atomic balance + ledger)
# ---------------------------------------------------------------------------

def _fetch_product_for_update(db: sqlite3.Connection, product_id: int) -> sqlite3.Row:
    row = db.execute(
        """
        SELECT id, product_code, product_name, current_stock, supplier_id
        FROM products WHERE id = ?
        """,
        (product_id,),
    ).fetchone()
    if row is None:
        raise RecordNotFoundError("Product not found.")
    return row


def _update_stock_guard(
    db: sqlite3.Connection, product_id: int, previous: int, updated: int
) -> None:
    cursor = db.execute(
        """
        UPDATE products
        SET current_stock = ?
        WHERE id = ? AND current_stock = ?
        """,
        (updated, product_id, previous),
    )
    if cursor.rowcount != 1:
        raise ConflictError(
            "Stock changed while this operation was being saved. "
            "Please reload and try again."
        )


def _insert_movement(
    db: sqlite3.Connection,
    *,
    product_id: int,
    supplier_id: int | None,
    movement_type: str,
    quantity: int,
    previous_stock: int,
    updated_stock: int,
    reference_number: str | None,
    reason: str | None,
    notes: str | None,
    movement_date: str,
) -> int:
    cursor = db.execute(
        """
        INSERT INTO stock_movements (
            product_id, supplier_id, movement_type, quantity,
            previous_stock, updated_stock, reference_number,
            reason, notes, movement_date
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            product_id,
            supplier_id,
            movement_type,
            int(quantity),
            int(previous_stock),
            int(updated_stock),
            _clean_optional(reference_number),
            _clean_optional(reason),
            _clean_optional(notes),
            movement_date,
        ),
    )
    return int(cursor.lastrowid)


def _duplicate_reference_error(
    exc: sqlite3.IntegrityError, label: str, reference: str | None
) -> DuplicateReferenceError | None:
    if "stock_movements" in str(exc) and "UNIQUE" in str(exc).upper():
        return DuplicateReferenceError(
            f"A {label} with reference “{reference}” has already been recorded "
            "for this product.",
            field="reference_number",
        )
    return None


def record_stock_in(
    product_id: int,
    quantity: int,
    movement_date: str,
    *,
    supplier_id: int | None = None,
    reference_number: str | None = None,
    notes: str | None = None,
) -> dict:
    quantity = int(quantity)
    if quantity <= 0:
        raise BusinessRuleError(
            "Quantity received must be a whole number greater than zero.",
            field="quantity",
        )
    supplier_id = int(supplier_id) if supplier_id else None
    reference_number = _clean_optional(reference_number)

    try:
        with transaction() as db:
            product = _fetch_product_for_update(db, product_id)
            if supplier_id is not None and not _supplier_exists(db, supplier_id):
                raise BusinessRuleError(
                    "Select a valid supplier.", field="supplier_id"
                )
            previous = int(product["current_stock"])
            updated = previous + quantity
            _update_stock_guard(db, product_id, previous, updated)
            movement_id = _insert_movement(
                db,
                product_id=product_id,
                supplier_id=supplier_id,
                movement_type="IN",
                quantity=quantity,
                previous_stock=previous,
                updated_stock=updated,
                reference_number=reference_number,
                reason=None,
                notes=notes,
                movement_date=movement_date,
            )
            return {
                "movement_id": movement_id,
                "product_id": product_id,
                "product_name": product["product_name"],
                "product_code": product["product_code"],
                "quantity": quantity,
                "previous_stock": previous,
                "updated_stock": updated,
            }
    except sqlite3.IntegrityError as exc:
        duplicate = _duplicate_reference_error(exc, "stock-in", reference_number)
        if duplicate is not None:
            raise duplicate from exc
        if "FOREIGN KEY" in str(exc):
            raise BusinessRuleError(
                "The selected supplier no longer exists.", field="supplier_id"
            ) from exc
        raise


def record_stock_out(
    product_id: int,
    quantity: int,
    movement_date: str,
    *,
    reason: str,
    reference_number: str | None = None,
    notes: str | None = None,
) -> dict:
    quantity = int(quantity)
    if quantity <= 0:
        raise BusinessRuleError(
            "Quantity removed must be a whole number greater than zero.",
            field="quantity",
        )
    reason = _clean_optional(reason)
    if not reason:
        raise BusinessRuleError("A reason is required for stock out.", field="reason")
    reference_number = _clean_optional(reference_number)

    try:
        with transaction() as db:
            product = _fetch_product_for_update(db, product_id)
            previous = int(product["current_stock"])
            if quantity > previous:
                raise InsufficientStockError(previous)
            updated = previous - quantity
            _update_stock_guard(db, product_id, previous, updated)
            movement_id = _insert_movement(
                db,
                product_id=product_id,
                supplier_id=None,
                movement_type="OUT",
                quantity=quantity,
                previous_stock=previous,
                updated_stock=updated,
                reference_number=reference_number,
                reason=reason,
                notes=notes,
                movement_date=movement_date,
            )
            return {
                "movement_id": movement_id,
                "product_id": product_id,
                "product_name": product["product_name"],
                "product_code": product["product_code"],
                "quantity": quantity,
                "previous_stock": previous,
                "updated_stock": updated,
            }
    except sqlite3.IntegrityError as exc:
        duplicate = _duplicate_reference_error(exc, "stock-out", reference_number)
        if duplicate is not None:
            raise duplicate from exc
        raise


def record_stock_adjustment(
    product_id: int,
    physical_quantity: int,
    movement_date: str,
    *,
    reason: str,
    reference_number: str | None = None,
    notes: str | None = None,
) -> dict:
    """Set stock to the counted physical quantity and record the difference.

    ``physical_quantity`` is the actual count; ``quantity`` on the resulting
    ADJUSTMENT movement is the signed difference (new - old).
    """
    physical_quantity = int(physical_quantity)
    if physical_quantity < 0:
        raise BusinessRuleError(
            "Physical quantity cannot be negative.", field="physical_quantity"
        )
    reason = _clean_optional(reason)
    if not reason:
        raise BusinessRuleError(
            "A reason is required for a stock adjustment.", field="reason"
        )
    reference_number = _clean_optional(reference_number)

    try:
        with transaction() as db:
            product = _fetch_product_for_update(db, product_id)
            previous = int(product["current_stock"])
            difference = physical_quantity - previous
            if difference == 0:
                raise BusinessRuleError(
                    "The physical count matches system stock; no adjustment is needed.",
                    field="physical_quantity",
                )
            _update_stock_guard(db, product_id, previous, physical_quantity)
            movement_id = _insert_movement(
                db,
                product_id=product_id,
                supplier_id=None,
                movement_type="ADJUSTMENT",
                quantity=difference,
                previous_stock=previous,
                updated_stock=physical_quantity,
                reference_number=reference_number,
                reason=reason,
                notes=notes,
                movement_date=movement_date,
            )
            return {
                "movement_id": movement_id,
                "product_id": product_id,
                "product_name": product["product_name"],
                "product_code": product["product_code"],
                "physical_quantity": physical_quantity,
                "difference": difference,
                "previous_stock": previous,
                "updated_stock": physical_quantity,
            }
    except sqlite3.IntegrityError as exc:
        duplicate = _duplicate_reference_error(exc, "adjustment", reference_number)
        if duplicate is not None:
            raise duplicate from exc
        raise


# ---------------------------------------------------------------------------
# Stock movement queries
# ---------------------------------------------------------------------------

MOVEMENT_SELECT = """
SELECT m.id, m.product_id, m.supplier_id, m.movement_type, m.quantity,
       m.previous_stock, m.updated_stock, m.reference_number, m.reason,
       m.notes, m.movement_date, m.created_at,
       p.product_code, p.product_name, p.sku,
       c.category_name, s.supplier_name
FROM stock_movements m
JOIN products p ON p.id = m.product_id
JOIN categories c ON c.id = p.category_id
LEFT JOIN suppliers s ON s.id = m.supplier_id
"""

MOVEMENT_JOINS = """
FROM stock_movements m
JOIN products p ON p.id = m.product_id
JOIN categories c ON c.id = p.category_id
LEFT JOIN suppliers s ON s.id = m.supplier_id
"""


def _movement_where(filters: dict | None, force_type: str | None = None):
    filters = filters or {}
    clauses: list[str] = []
    params: list = []

    product_id = filters.get("product_id")
    if product_id:
        clauses.append("m.product_id = ?")
        params.append(int(product_id))

    movement_type = force_type or filters.get("movement_type")
    if movement_type in {"IN", "OUT", "ADJUSTMENT"}:
        clauses.append("m.movement_type = ?")
        params.append(movement_type)

    category_id = filters.get("category_id")
    if category_id:
        clauses.append("p.category_id = ?")
        params.append(int(category_id))

    date_from = filters.get("date_from")
    if date_from:
        clauses.append("m.movement_date >= ?")
        params.append(str(date_from))
    date_to = filters.get("date_to")
    if date_to:
        clauses.append("m.movement_date <= ?")
        params.append(str(date_to))

    query_text = (filters.get("q") or "").strip()
    if query_text:
        like = f"%{query_text}%"
        clauses.append(
            "(p.product_code LIKE ? OR p.product_name LIKE ? OR p.sku LIKE ? "
            "OR COALESCE(m.reference_number, '') LIKE ?)"
        )
        params.extend([like, like, like, like])

    return clauses, params


def _count_movements(clauses: list[str], params: list) -> int:
    sql = "SELECT COUNT(*) " + MOVEMENT_JOINS
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    return int(get_db().execute(sql, params).fetchone()[0])


def _query_movements(
    clauses: list[str],
    params: list,
    *,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    sql = MOVEMENT_SELECT
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY m.movement_date DESC, m.id DESC"
    query_params = list(params)
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        query_params.extend([int(limit), int(offset)])
    rows = get_db().execute(sql, query_params).fetchall()
    return _rows_to_dicts(rows)


def list_movements(filters: dict | None, page: int = 1, per_page: int = 20):
    clauses, params = _movement_where(filters)
    total = _count_movements(clauses, params)
    per_page = max(1, min(int(per_page), 100))
    total_pages = max(1, math.ceil(total / per_page))
    page = min(max(1, int(page)), total_pages)
    offset = (page - 1) * per_page
    rows = _query_movements(clauses, params, limit=per_page, offset=offset)
    return rows, total


def report_movement_rows(
    filters: dict | None, movement_type: str | None = None
) -> list[dict]:
    clauses, params = _movement_where(filters, force_type=movement_type)
    return _query_movements(clauses, params)


def get_recent_movements(limit: int = 10) -> list[dict]:
    return _query_movements([], [], limit=max(1, int(limit)))


def get_product_movements(product_id: int, limit: int = 10) -> list[dict]:
    clauses, params = _movement_where({"product_id": product_id})
    return _query_movements(clauses, params, limit=max(1, int(limit)))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def dashboard_stats() -> dict:
    db = get_db()
    rows = db.execute(
        "SELECT current_stock, purchase_price, selling_price FROM products"
    ).fetchall()

    total_stock = 0
    inventory_value = ZERO
    retail_value = ZERO
    for row in rows:
        stock = int(row["current_stock"])
        total_stock += stock
        inventory_value += line_value(stock, row["purchase_price"])
        retail_value += line_value(stock, row["selling_price"])

    inventory_value = quantize_money(inventory_value)
    retail_value = quantize_money(retail_value)

    total_categories = int(
        db.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
    )
    low_stock_count = int(
        db.execute(
            """
            SELECT COUNT(*) FROM products
            WHERE current_stock > 0 AND current_stock <= minimum_stock
            """
        ).fetchone()[0]
    )
    out_of_stock_count = int(
        db.execute(
            "SELECT COUNT(*) FROM products WHERE current_stock = 0"
        ).fetchone()[0]
    )

    return {
        "total_products": len(rows),
        "total_stock": total_stock,
        "total_categories": total_categories,
        "low_stock_count": low_stock_count,
        "out_of_stock_count": out_of_stock_count,
        "inventory_value": inventory_value,
        "retail_value": retail_value,
        "potential_margin": quantize_money(retail_value - inventory_value),
    }


def stock_status_counts() -> dict:
    rows = get_db().execute(
        """
        SELECT CASE
                   WHEN current_stock = 0 THEN 'out'
                   WHEN current_stock <= minimum_stock THEN 'low'
                   ELSE 'in'
               END AS status,
               COUNT(*) AS count
        FROM products
        GROUP BY status
        """
    ).fetchall()
    counts = {"in": 0, "low": 0, "out": 0}
    for row in rows:
        counts[row["status"]] = int(row["count"])
    return counts


def movement_trend(days: int = 7) -> list[dict]:
    days = max(1, min(int(days), 90))
    end = date.today()
    start = end - timedelta(days=days - 1)
    rows = get_db().execute(
        """
        SELECT movement_date,
               SUM(CASE WHEN movement_type = 'IN' THEN quantity ELSE 0 END) AS in_qty,
               SUM(CASE WHEN movement_type = 'OUT' THEN quantity ELSE 0 END) AS out_qty
        FROM stock_movements
        WHERE movement_type IN ('IN', 'OUT')
          AND movement_date BETWEEN ? AND ?
        GROUP BY movement_date
        """,
        (start.isoformat(), end.isoformat()),
    ).fetchall()
    by_date = {
        row["movement_date"]: (int(row["in_qty"] or 0), int(row["out_qty"] or 0))
        for row in rows
    }
    trend = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        stock_in, stock_out = by_date.get(day.isoformat(), (0, 0))
        trend.append(
            {
                "date": day.isoformat(),
                "label": day.strftime("%d %b"),
                "stock_in": stock_in,
                "stock_out": stock_out,
            }
        )
    return trend


def low_stock_products(limit: int | None = None) -> list[dict]:
    """Products at or below minimum stock, including out-of-stock items."""
    clauses, params = _product_where({}, force_status="at_or_below_min")
    order_sql = "p.current_stock ASC, p.product_name COLLATE NOCASE ASC, p.id ASC"
    if limit is not None:
        return _query_products(
            clauses, params, order_sql=order_sql, limit=max(1, int(limit))
        )
    return _query_products(clauses, params, order_sql=order_sql)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

def report_product_rows(
    filters: dict | None, status_mode: str | None = None
) -> list[dict]:
    clauses, params = _product_where(filters, force_status=status_mode)
    return _query_products(
        clauses,
        params,
        order_sql="p.product_name COLLATE NOCASE ASC, p.id ASC",
    )


def report_inventory_rows(filters: dict | None) -> list[dict]:
    return report_product_rows(filters)


def report_available_stock_rows(filters: dict | None) -> list[dict]:
    return report_product_rows(filters, status_mode="available")


def report_low_stock_rows(filters: dict | None) -> list[dict]:
    return report_product_rows(filters, status_mode="low")


def report_out_of_stock_rows(filters: dict | None) -> list[dict]:
    return report_product_rows(filters, status_mode="out")


def report_category_rows(filters: dict | None = None) -> list[dict]:
    """Category-wise inventory, aggregated with Decimal arithmetic."""
    filters = filters or {}
    category_id = filters.get("category_id")
    query_text = (filters.get("q") or "").strip()
    params: list = []
    join_filter = ""
    if query_text:
        like = f"%{query_text}%"
        join_filter = (
            " AND (p.product_name LIKE ? OR p.sku LIKE ? OR p.product_code LIKE ? "
            "OR c.category_name LIKE ?)"
        )
        params.extend([like, like, like, like])

    sql = f"""
        SELECT c.id AS category_id, c.category_name,
               p.id AS product_id, p.current_stock, p.minimum_stock,
               p.purchase_price, p.selling_price
        FROM categories c
        LEFT JOIN products p ON p.category_id = c.id{join_filter}
    """
    if category_id:
        sql += " WHERE c.id = ?"
        params.append(int(category_id))
    sql += " ORDER BY c.category_name COLLATE NOCASE ASC, p.product_name COLLATE NOCASE ASC"

    groups: dict[int, dict] = {}
    order: list[int] = []
    for row in get_db().execute(sql, params).fetchall():
        key = int(row["category_id"])
        if key not in groups:
            groups[key] = {
                "category_id": key,
                "category_name": row["category_name"],
                "product_count": 0,
                "unit_count": 0,
                "low_stock_count": 0,
                "out_of_stock_count": 0,
                "cost_value": ZERO,
                "retail_value": ZERO,
            }
            order.append(key)
        group = groups[key]
        if row["product_id"] is None:
            continue
        stock = int(row["current_stock"])
        minimum = int(row["minimum_stock"])
        group["product_count"] += 1
        group["unit_count"] += stock
        if stock == 0:
            group["out_of_stock_count"] += 1
        elif stock <= minimum:
            group["low_stock_count"] += 1
        group["cost_value"] += line_value(stock, row["purchase_price"])
        group["retail_value"] += line_value(stock, row["selling_price"])

    result = []
    for key in order:
        group = groups[key]
        group["cost_value"] = quantize_money(group["cost_value"])
        group["retail_value"] = quantize_money(group["retail_value"])
        result.append(group)
    return result


def report_valuation_rows(filters: dict | None) -> list[dict]:
    rows = report_product_rows(filters)
    rows.sort(key=lambda row: (row["cost_value"], row["product_name"].lower()), reverse=True)
    return rows

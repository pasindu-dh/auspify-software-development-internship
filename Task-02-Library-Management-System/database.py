"""Database layer for the Library Management System.

All SQL lives here.  Flask routes never build SQL themselves; they call the
functions in this module, which keeps the data-access rules in one place.
"""

from __future__ import annotations

import os
import re
import sqlite3
from datetime import date

from flask import current_app, g

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    isbn               TEXT,
    title              TEXT NOT NULL,
    author             TEXT NOT NULL,
    publisher          TEXT,
    publication_year   INTEGER CHECK (
                           publication_year IS NULL
                           OR publication_year BETWEEN 1450 AND 2100
                       ),
    category           TEXT,
    quantity           INTEGER NOT NULL CHECK (quantity > 0),
    available_quantity INTEGER NOT NULL CHECK (
                           available_quantity >= 0
                           AND available_quantity <= quantity
                       ),
    description        TEXT,
    created_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_books_isbn_unique
    ON books (isbn) WHERE isbn IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_books_title
    ON books (title COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_books_author
    ON books (author COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_books_category
    ON books (category COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS members (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name         TEXT NOT NULL,
    email             TEXT NOT NULL,
    phone             TEXT,
    address           TEXT,
    registration_date TEXT NOT NULL DEFAULT (date('now')),
    created_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_members_email_unique
    ON members (email COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_members_name
    ON members (full_name COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS transactions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id     INTEGER NOT NULL REFERENCES books (id) ON DELETE RESTRICT,
    member_id   INTEGER NOT NULL REFERENCES members (id) ON DELETE RESTRICT,
    issue_date  TEXT NOT NULL,
    due_date    TEXT NOT NULL,
    return_date TEXT,
    status      TEXT NOT NULL DEFAULT 'issued'
                CHECK (status IN ('issued', 'returned')),
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (due_date >= issue_date),
    CHECK (return_date IS NULL OR return_date >= issue_date),
    CHECK (
        (status = 'issued' AND return_date IS NULL)
        OR (status = 'returned' AND return_date IS NOT NULL)
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_active_loan
    ON transactions (book_id, member_id) WHERE status = 'issued';
CREATE INDEX IF NOT EXISTS idx_transactions_status
    ON transactions (status);
CREATE INDEX IF NOT EXISTS idx_transactions_due_date
    ON transactions (due_date);
CREATE INDEX IF NOT EXISTS idx_transactions_book
    ON transactions (book_id);
CREATE INDEX IF NOT EXISTS idx_transactions_member
    ON transactions (member_id);
CREATE INDEX IF NOT EXISTS idx_transactions_issue_date
    ON transactions (issue_date);
"""

# ---------------------------------------------------------------------------
# Report catalogue
# ---------------------------------------------------------------------------

REPORT_DEFINITIONS = {
    "inventory": {
        "title": "Book Inventory",
        "short": "Inventory",
        "description": "Every registered title with its total and circulating copies.",
        "icon": "bi-journals",
        "date_label": None,
        "category": True,
        "status_filter": False,
    },
    "available": {
        "title": "Available Books",
        "short": "Available",
        "description": "Titles that currently have at least one copy on the shelf.",
        "icon": "bi-check2-square",
        "date_label": None,
        "category": True,
        "status_filter": False,
    },
    "issued": {
        "title": "Issued Books",
        "short": "Issued",
        "description": "Loans that are currently out with members.",
        "icon": "bi-arrow-up-right-square",
        "date_label": "Issue date",
        "category": False,
        "status_filter": False,
    },
    "returned": {
        "title": "Returned Books",
        "short": "Returned",
        "description": "Completed loans, including late returns.",
        "icon": "bi-arrow-down-left-square",
        "date_label": "Return date",
        "category": False,
        "status_filter": False,
    },
    "overdue": {
        "title": "Overdue Books",
        "short": "Overdue",
        "description": "Active loans whose due date has already passed.",
        "icon": "bi-exclamation-triangle",
        "date_label": "Issue date",
        "category": False,
        "status_filter": False,
    },
    "members": {
        "title": "Library Members",
        "short": "Members",
        "description": "Registered members and their borrowing activity.",
        "icon": "bi-people",
        "date_label": "Registration date",
        "category": False,
        "status_filter": False,
    },
    "transactions": {
        "title": "Transaction History",
        "short": "History",
        "description": "The complete issue and return ledger.",
        "icon": "bi-clock-history",
        "date_label": "Issue date",
        "category": False,
        "status_filter": True,
    },
}

STATUS_FILTERS = ("all", "issued", "returned", "overdue")


# ---------------------------------------------------------------------------
# Domain errors
# ---------------------------------------------------------------------------


class DuplicateEmailError(Exception):
    """Raised when a member email already exists (case-insensitive)."""


class DuplicateISBNError(Exception):
    """Raised when an ISBN already belongs to another book."""


class BusinessRuleError(Exception):
    """Raised when an operation would break a library business rule."""


# ---------------------------------------------------------------------------
# Connection lifecycle
# ---------------------------------------------------------------------------


def get_db() -> sqlite3.Connection:
    """Return the request-scoped SQLite connection."""
    if "db" not in g:
        connection = sqlite3.connect(current_app.config["DATABASE"], timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def close_db(exception: BaseException | None = None) -> None:
    """Close the request-scoped connection, if one exists."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db() -> None:
    """Create tables and indexes when they do not exist yet."""
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()


def init_app(app) -> None:
    """Register teardown handling and initialise the instance database."""
    app.teardown_appcontext(close_db)
    os.makedirs(app.instance_path, exist_ok=True)
    database_directory = os.path.dirname(app.config["DATABASE"])
    if database_directory:
        os.makedirs(database_directory, exist_ok=True)
    with app.app_context():
        init_db()


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row is not None else None


def _rows_to_dicts(rows) -> list[dict]:
    return [dict(row) for row in rows]


def _parse_record_id(term: str, prefixes: tuple[str, ...]) -> int | None:
    """Accept ``1``, ``BK-0001`` or ``book 1`` and return the numeric ID."""
    prefix_pattern = "|".join(re.escape(prefix) for prefix in prefixes)
    match = re.fullmatch(
        rf"(?:(?:{prefix_pattern})[\s-]?)?0*(\d+)", term.strip(), re.IGNORECASE
    )
    return int(match.group(1)) if match else None


def _normalise_isbn_for_search(term: str) -> str:
    return re.sub(r"[^0-9X]", "", term.upper())


def _read_scalar(sql: str, parameters: tuple = (), default=0):
    row = get_db().execute(sql, parameters).fetchone()
    if row is None:
        return default
    value = row[0]
    return default if value is None else value


# ---------------------------------------------------------------------------
# Books
# ---------------------------------------------------------------------------


def list_books(search: str | None = None, category: str | None = None) -> list[dict]:
    """Return books with derived issue/availability fields, newest titles last."""
    conditions: list[str] = []
    parameters: list[object] = []

    if search and search.strip():
        term = search.strip()
        like = f"%{term}%"
        parts = [
            "b.title LIKE ? COLLATE NOCASE",
            "b.author LIKE ? COLLATE NOCASE",
            "b.publisher LIKE ? COLLATE NOCASE",
            "b.category LIKE ? COLLATE NOCASE",
        ]
        parameters.extend([like, like, like, like])

        isbn_term = _normalise_isbn_for_search(term)
        if isbn_term:
            parts.append("b.isbn LIKE ?")
            parameters.append(f"%{isbn_term}%")

        book_id = _parse_record_id(term, ("bk", "book"))
        if book_id is not None:
            parts.append("b.id = ?")
            parameters.append(book_id)

        conditions.append("(" + " OR ".join(parts) + ")")

    if category and category.strip():
        conditions.append("b.category = ? COLLATE NOCASE")
        parameters.append(category.strip())

    sql = """
        SELECT b.*,
               (b.quantity - b.available_quantity) AS issued_quantity,
               CASE WHEN b.available_quantity > 0 THEN 1 ELSE 0 END AS is_available
        FROM books AS b
    """
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY b.title COLLATE NOCASE, b.id"

    return _rows_to_dicts(get_db().execute(sql, parameters).fetchall())


def get_book(book_id: int) -> dict | None:
    row = get_db().execute(
        """
        SELECT b.*,
               (b.quantity - b.available_quantity) AS issued_quantity,
               CASE WHEN b.available_quantity > 0 THEN 1 ELSE 0 END AS is_available
        FROM books AS b
        WHERE b.id = ?
        """,
        (book_id,),
    ).fetchone()
    return _row_to_dict(row)


def get_book_by_isbn(isbn: str) -> dict | None:
    row = get_db().execute(
        "SELECT * FROM books WHERE isbn = ? COLLATE NOCASE", (isbn,)
    ).fetchone()
    return _row_to_dict(row)


def list_categories() -> list[str]:
    rows = get_db().execute(
        """
        SELECT DISTINCT category
        FROM books
        WHERE category IS NOT NULL AND TRIM(category) <> ''
        ORDER BY category COLLATE NOCASE
        """
    ).fetchall()
    return [row["category"] for row in rows]


def create_book(data: dict) -> int:
    db = get_db()
    try:
        cursor = db.execute(
            """
            INSERT INTO books (
                isbn, title, author, publisher, publication_year, category,
                quantity, available_quantity, description
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data.get("isbn") or None,
                data["title"],
                data["author"],
                data.get("publisher") or None,
                data.get("publication_year"),
                data.get("category") or None,
                data["quantity"],
                data["quantity"],
                data.get("description") or None,
            ),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        db.rollback()
        if "books.isbn" in str(exc):
            raise DuplicateISBNError(
                "A book with this ISBN already exists."
            ) from exc
        raise
    return int(cursor.lastrowid)


def update_book(book_id: int, data: dict) -> bool:
    """Update a book without ever losing track of copies that are on loan."""
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        current = db.execute(
            "SELECT quantity, available_quantity FROM books WHERE id = ?",
            (book_id,),
        ).fetchone()
        if current is None:
            db.rollback()
            return False

        issued_copies = current["quantity"] - current["available_quantity"]
        new_quantity = int(data["quantity"])
        if new_quantity < issued_copies:
            db.rollback()
            raise BusinessRuleError(
                f"{issued_copies} copies are currently on loan. "
                "The total quantity cannot be lower than that."
            )

        new_available = new_quantity - issued_copies
        db.execute(
            """
            UPDATE books
            SET isbn = ?, title = ?, author = ?, publisher = ?,
                publication_year = ?, category = ?, quantity = ?,
                available_quantity = ?, description = ?
            WHERE id = ?
            """,
            (
                data.get("isbn") or None,
                data["title"],
                data["author"],
                data.get("publisher") or None,
                data.get("publication_year"),
                data.get("category") or None,
                new_quantity,
                new_available,
                data.get("description") or None,
                book_id,
            ),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        db.rollback()
        if "books.isbn" in str(exc):
            raise DuplicateISBNError(
                "Another book already uses this ISBN."
            ) from exc
        raise
    except Exception:
        db.rollback()
        raise
    return True


def delete_book(book_id: int) -> bool:
    """Delete a book only when it has no loan history at all."""
    db = get_db()
    active_loans = _read_scalar(
        "SELECT COUNT(*) FROM transactions WHERE book_id = ? AND status = 'issued'",
        (book_id,),
    )
    any_loans = _read_scalar(
        "SELECT COUNT(*) FROM transactions WHERE book_id = ?", (book_id,)
    )
    if active_loans:
        raise BusinessRuleError(
            "This book still has active loans. Process the returns before deleting it."
        )
    if any_loans:
        raise BusinessRuleError(
            "This book has transaction history and cannot be deleted without losing "
            "library records."
        )

    cursor = db.execute("DELETE FROM books WHERE id = ?", (book_id,))
    db.commit()
    return cursor.rowcount > 0


def count_books() -> int:
    return int(_read_scalar("SELECT SUM(quantity) FROM books"))


# ---------------------------------------------------------------------------
# Members
# ---------------------------------------------------------------------------


def list_members(
    search: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[dict]:
    conditions: list[str] = []
    parameters: list[object] = []

    if search and search.strip():
        term = search.strip()
        like = f"%{term}%"
        parts = [
            "m.full_name LIKE ? COLLATE NOCASE",
            "m.email LIKE ? COLLATE NOCASE",
            "m.phone LIKE ?",
        ]
        parameters.extend([like, like, like])

        member_id = _parse_record_id(term, ("mb", "member"))
        if member_id is not None:
            parts.append("m.id = ?")
            parameters.append(member_id)

        conditions.append("(" + " OR ".join(parts) + ")")

    if date_from:
        conditions.append("m.registration_date >= ?")
        parameters.append(date_from)
    if date_to:
        conditions.append("m.registration_date <= ?")
        parameters.append(date_to)

    sql = """
        SELECT m.*,
               (SELECT COUNT(*) FROM transactions AS t
                WHERE t.member_id = m.id AND t.status = 'issued') AS active_loans,
               (SELECT COUNT(*) FROM transactions AS t
                WHERE t.member_id = m.id) AS total_loans
        FROM members AS m
    """
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY m.full_name COLLATE NOCASE, m.id"

    return _rows_to_dicts(get_db().execute(sql, parameters).fetchall())


def get_member(member_id: int) -> dict | None:
    row = get_db().execute(
        """
        SELECT m.*,
               (SELECT COUNT(*) FROM transactions AS t
                WHERE t.member_id = m.id AND t.status = 'issued') AS active_loans,
               (SELECT COUNT(*) FROM transactions AS t
                WHERE t.member_id = m.id) AS total_loans
        FROM members AS m
        WHERE m.id = ?
        """,
        (member_id,),
    ).fetchone()
    return _row_to_dict(row)


def get_member_by_email(email: str) -> dict | None:
    row = get_db().execute(
        "SELECT * FROM members WHERE email = ? COLLATE NOCASE", (email,)
    ).fetchone()
    return _row_to_dict(row)


def create_member(data: dict) -> int:
    db = get_db()
    try:
        cursor = db.execute(
            """
            INSERT INTO members (
                full_name, email, phone, address, registration_date
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                data["full_name"],
                data["email"].lower(),
                data.get("phone") or None,
                data.get("address") or None,
                data.get("registration_date") or date.today().isoformat(),
            ),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        db.rollback()
        if "members.email" in str(exc):
            raise DuplicateEmailError(
                "A member with this email address already exists."
            ) from exc
        raise
    return int(cursor.lastrowid)


def update_member(member_id: int, data: dict) -> bool:
    db = get_db()
    try:
        cursor = db.execute(
            """
            UPDATE members
            SET full_name = ?, email = ?, phone = ?, address = ?
            WHERE id = ?
            """,
            (
                data["full_name"],
                data["email"].lower(),
                data.get("phone") or None,
                data.get("address") or None,
                member_id,
            ),
        )
        db.commit()
    except sqlite3.IntegrityError as exc:
        db.rollback()
        if "members.email" in str(exc):
            raise DuplicateEmailError(
                "Another member already uses this email address."
            ) from exc
        raise
    return cursor.rowcount > 0


def delete_member(member_id: int) -> bool:
    """Delete a member only when no loan history references them."""
    db = get_db()
    active_loans = _read_scalar(
        "SELECT COUNT(*) FROM transactions WHERE member_id = ? AND status = 'issued'",
        (member_id,),
    )
    any_loans = _read_scalar(
        "SELECT COUNT(*) FROM transactions WHERE member_id = ?", (member_id,)
    )
    if active_loans:
        raise BusinessRuleError(
            "This member still has books on loan. Process the returns before deleting them."
        )
    if any_loans:
        raise BusinessRuleError(
            "This member has transaction history and cannot be deleted without losing "
            "library records."
        )

    cursor = db.execute("DELETE FROM members WHERE id = ?", (member_id,))
    db.commit()
    return cursor.rowcount > 0


def count_members() -> int:
    return int(_read_scalar("SELECT COUNT(*) FROM members"))


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------

_TRANSACTION_SELECT = """
    SELECT t.*,
           b.title AS book_title,
           b.author AS book_author,
           b.isbn AS book_isbn,
           b.category AS book_category,
           m.full_name AS member_name,
           m.email AS member_email,
           CASE
               WHEN t.status = 'issued' AND t.due_date < date('now') THEN 1
               ELSE 0
           END AS is_overdue,
           CASE
               WHEN t.status = 'issued' THEN
                   MAX(0, CAST(julianday(date('now')) - julianday(t.due_date) AS INTEGER))
               ELSE 0
           END AS days_overdue,
           CASE
               WHEN t.status = 'returned' AND t.return_date > t.due_date
               THEN CAST(julianday(t.return_date) - julianday(t.due_date) AS INTEGER)
               ELSE 0
           END AS days_late,
           CASE
               WHEN t.status = 'issued' AND t.due_date < date('now') THEN 'overdue'
               WHEN t.status = 'issued' THEN 'issued'
               WHEN t.return_date > t.due_date THEN 'returned late'
               ELSE 'returned'
           END AS display_status
    FROM transactions AS t
    JOIN books AS b ON b.id = t.book_id
    JOIN members AS m ON m.id = t.member_id
"""


def _transaction_conditions(
    search: str | None,
    status: str | None,
    date_from: str | None,
    date_to: str | None,
    date_field: str = "issue_date",
) -> tuple[str, list[object]]:
    conditions: list[str] = []
    parameters: list[object] = []

    if search and search.strip():
        term = search.strip()
        like = f"%{term}%"
        parts = [
            "b.title LIKE ? COLLATE NOCASE",
            "b.author LIKE ? COLLATE NOCASE",
            "b.isbn LIKE ?",
            "m.full_name LIKE ? COLLATE NOCASE",
            "m.email LIKE ? COLLATE NOCASE",
        ]
        parameters.extend([like, like, like, like, like])

        transaction_id = _parse_record_id(term, ("txn", "transaction", "loan"))
        if transaction_id is not None:
            parts.append("t.id = ?")
            parameters.append(transaction_id)

        book_id = _parse_record_id(term, ("bk", "book"))
        if book_id is not None:
            parts.append("t.book_id = ?")
            parameters.append(book_id)

        member_id = _parse_record_id(term, ("mb", "member"))
        if member_id is not None:
            parts.append("t.member_id = ?")
            parameters.append(member_id)

        conditions.append("(" + " OR ".join(parts) + ")")

    if status == "issued":
        conditions.append("t.status = 'issued'")
    elif status == "returned":
        conditions.append("t.status = 'returned'")
    elif status == "overdue":
        conditions.append("t.status = 'issued' AND t.due_date < date('now')")

    if date_field not in ("issue_date", "return_date", "registration_date"):
        date_field = "issue_date"
    if date_from:
        conditions.append(f"t.{date_field} >= ?")
        parameters.append(date_from)
    if date_to:
        conditions.append(f"t.{date_field} <= ?")
        parameters.append(date_to)

    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
    return where, parameters


def list_active_loans(
    search: str | None = None, overdue_only: bool = False
) -> list[dict]:
    where, parameters = _transaction_conditions(search, None, None, None)
    if where:
        where += " AND t.status = 'issued'"
    else:
        where = " WHERE t.status = 'issued'"
    if overdue_only:
        where += " AND t.due_date < date('now')"

    sql = _TRANSACTION_SELECT + where + " ORDER BY t.due_date, t.id"
    return _rows_to_dicts(get_db().execute(sql, parameters).fetchall())


def list_transactions(
    search: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    date_field: str = "issue_date",
) -> list[dict]:
    where, parameters = _transaction_conditions(
        search, status, date_from, date_to, date_field
    )
    sql = _TRANSACTION_SELECT + where + " ORDER BY t.issue_date DESC, t.id DESC"
    return _rows_to_dicts(get_db().execute(sql, parameters).fetchall())


def get_transaction(transaction_id: int) -> dict | None:
    row = get_db().execute(
        _TRANSACTION_SELECT + " WHERE t.id = ?", (transaction_id,)
    ).fetchone()
    return _row_to_dict(row)


def issue_book(data: dict) -> int:
    """Issue one copy atomically and return the new transaction ID."""
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")

        book = db.execute(
            "SELECT * FROM books WHERE id = ?", (data["book_id"],)
        ).fetchone()
        member = db.execute(
            "SELECT * FROM members WHERE id = ?", (data["member_id"],)
        ).fetchone()

        if book is None:
            raise BusinessRuleError("That book no longer exists.")
        if member is None:
            raise BusinessRuleError("That member is not registered.")

        issue_date = data["issue_date"]
        due_date = data["due_date"]
        if due_date < issue_date:
            raise BusinessRuleError(
                "The expected return date cannot be before the issue date."
            )

        if book["available_quantity"] <= 0:
            raise BusinessRuleError(
                "No copies of this book are available right now."
            )

        existing = db.execute(
            """
            SELECT 1 FROM transactions
            WHERE book_id = ? AND member_id = ? AND status = 'issued'
            """,
            (data["book_id"], data["member_id"]),
        ).fetchone()
        if existing is not None:
            raise BusinessRuleError(
                "This member already has an active loan for this book."
            )

        cursor = db.execute(
            """
            UPDATE books
            SET available_quantity = available_quantity - 1
            WHERE id = ? AND available_quantity > 0
            """,
            (data["book_id"],),
        )
        if cursor.rowcount != 1:
            raise BusinessRuleError("This book is no longer available.")

        cursor = db.execute(
            """
            INSERT INTO transactions (
                book_id, member_id, issue_date, due_date, status
            ) VALUES (?, ?, ?, ?, 'issued')
            """,
            (data["book_id"], data["member_id"], issue_date, due_date),
        )
        transaction_id = int(cursor.lastrowid)
        db.commit()
        return transaction_id

    except sqlite3.IntegrityError as exc:
        db.rollback()
        if "idx_transactions_active_loan" in str(exc) or "UNIQUE" in str(exc):
            raise BusinessRuleError(
                "This member already has an active loan for this book."
            ) from exc
        raise
    except Exception:
        db.rollback()
        raise


def return_book(transaction_id: int, return_date: str) -> dict:
    """Mark an active loan as returned and restore one available copy."""
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")

        transaction = db.execute(
            "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
        ).fetchone()
        if transaction is None:
            raise BusinessRuleError("That transaction does not exist.")
        if transaction["status"] != "issued" or transaction["return_date"] is not None:
            raise BusinessRuleError("This loan has already been returned.")
        if return_date < transaction["issue_date"]:
            raise BusinessRuleError(
                "The return date cannot be earlier than the issue date."
            )
        if return_date > date.today().isoformat():
            raise BusinessRuleError("The return date cannot be in the future.")

        cursor = db.execute(
            """
            UPDATE transactions
            SET status = 'returned', return_date = ?
            WHERE id = ? AND status = 'issued'
            """,
            (return_date, transaction_id),
        )
        if cursor.rowcount != 1:
            raise BusinessRuleError("This loan has already been returned.")

        cursor = db.execute(
            """
            UPDATE books
            SET available_quantity = available_quantity + 1
            WHERE id = ? AND available_quantity < quantity
            """,
            (transaction["book_id"],),
        )
        if cursor.rowcount != 1:
            raise BusinessRuleError(
                "The available quantity cannot exceed the total quantity. "
                "The return was not saved."
            )

        db.commit()
    except Exception:
        db.rollback()
        raise

    result = get_transaction(transaction_id)
    return result or {}


def recent_transactions(limit: int = 6) -> list[dict]:
    sql = (
        _TRANSACTION_SELECT
        + " ORDER BY t.created_at DESC, t.id DESC LIMIT ?"
    )
    return _rows_to_dicts(get_db().execute(sql, (limit,)).fetchall())


def dashboard_stats() -> dict:
    row = get_db().execute(
        """
        SELECT
            (SELECT COALESCE(SUM(quantity), 0) FROM books) AS total_books,
            (SELECT COUNT(*) FROM books) AS total_titles,
            (SELECT COALESCE(SUM(available_quantity), 0) FROM books)
                AS available_books,
            (SELECT COUNT(*) FROM books WHERE available_quantity > 0)
                AS available_titles,
            (SELECT COUNT(*) FROM transactions WHERE status = 'issued')
                AS issued_books,
            (SELECT COUNT(*) FROM members) AS total_members,
            (SELECT COUNT(*) FROM transactions
             WHERE status = 'issued' AND due_date < date('now'))
                AS overdue_books
        """
    ).fetchone()
    return dict(row)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------


def _book_rows(search, category) -> list[dict]:
    rows = list_books(search=search, category=category)
    for row in rows:
        row["category"] = row.get("category") or "Uncategorised"
        row["isbn"] = row.get("isbn") or "—"
    return rows


def _transaction_row_for_report(row: dict) -> dict:
    row["display_status"] = row["display_status"].title()
    return row


def get_report(report_type: str, filters: dict) -> dict:
    """Build the data for one report, shared by the HTML page and CSV export."""
    if report_type not in REPORT_DEFINITIONS:
        report_type = "inventory"

    definition = REPORT_DEFINITIONS[report_type]
    search = (filters.get("q") or "").strip()
    category = (filters.get("category") or "").strip()
    status = (filters.get("status") or "all").strip().lower()
    if status not in STATUS_FILTERS:
        status = "all"
    date_from = filters.get("date_from") or None
    date_to = filters.get("date_to") or None

    report = {
        "key": report_type,
        **definition,
        "date_from": date_from or "",
        "date_to": date_to or "",
        "q": search,
        "category_value": category,
        "status_value": status,
        "rows": [],
        "columns": [],
        "summary": [],
        "empty_message": "No records match the selected filters.",
    }

    if report_type in ("inventory", "available"):
        rows = _book_rows(search, category)
        if report_type == "available":
            rows = [row for row in rows if row["available_quantity"] > 0]

        report["columns"] = [
            {"key": "id", "label": "Book ID", "type": "code", "prefix": "BK"},
            {"key": "title", "label": "Title"},
            {"key": "author", "label": "Author"},
            {"key": "isbn", "label": "ISBN"},
            {"key": "category", "label": "Category"},
            {"key": "publication_year", "label": "Year", "type": "number"},
            {"key": "quantity", "label": "Total", "type": "number"},
            {
                "key": "available_quantity",
                "label": "Available",
                "type": "number",
            },
            {"key": "issued_quantity", "label": "On loan", "type": "number"},
        ]
        report["rows"] = rows
        total_copies = sum(row["quantity"] for row in rows)
        available_copies = sum(row["available_quantity"] for row in rows)
        issued_copies = total_copies - available_copies
        report["summary"] = [
            {"label": "Titles", "value": len(rows)},
            {"label": "Total copies", "value": total_copies},
            {"label": "Available", "value": available_copies},
            {"label": "On loan", "value": issued_copies},
        ]
        report["empty_message"] = (
            "No books have been registered yet."
            if not search and not category
            else "No books match the selected filters."
        )

    elif report_type in ("issued", "overdue"):
        rows = list_transactions(
            search=search,
            status="overdue" if report_type == "overdue" else "issued",
            date_from=date_from,
            date_to=date_to,
            date_field="issue_date",
        )
        rows = [_transaction_row_for_report(dict(row)) for row in rows]

        report["columns"] = [
            {
                "key": "id",
                "label": "Transaction",
                "type": "code",
                "prefix": "TXN",
            },
            {"key": "book_title", "label": "Book"},
            {"key": "member_name", "label": "Member"},
            {"key": "issue_date", "label": "Issued", "type": "date"},
            {"key": "due_date", "label": "Due", "type": "date"},
            {"key": "display_status", "label": "Status", "type": "status"},
            {"key": "days_overdue", "label": "Days overdue", "type": "number"},
        ]
        report["rows"] = rows
        report["summary"] = [
            {"label": "Active loans", "value": len(rows)},
            {
                "label": "Overdue",
                "value": sum(1 for row in rows if row["is_overdue"]),
            },
            {
                "label": "Distinct members",
                "value": len({row["member_id"] for row in rows}),
            },
            {
                "label": "Longest overdue",
                "value": max((row["days_overdue"] for row in rows), default=0),
            },
        ]
        report["empty_message"] = (
            "No books are currently on loan."
            if not search and not date_from and not date_to
            else "No active loans match the selected filters."
        )

    elif report_type == "returned":
        rows = list_transactions(
            search=search,
            status="returned",
            date_from=date_from,
            date_to=date_to,
            date_field="return_date",
        )
        rows = [_transaction_row_for_report(dict(row)) for row in rows]
        report["columns"] = [
            {
                "key": "id",
                "label": "Transaction",
                "type": "code",
                "prefix": "TXN",
            },
            {"key": "book_title", "label": "Book"},
            {"key": "member_name", "label": "Member"},
            {"key": "issue_date", "label": "Issued", "type": "date"},
            {"key": "due_date", "label": "Due", "type": "date"},
            {"key": "return_date", "label": "Returned", "type": "date"},
            {"key": "display_status", "label": "Status", "type": "status"},
            {"key": "days_late", "label": "Days late", "type": "number"},
        ]
        report["rows"] = rows
        late = sum(1 for row in rows if row["days_late"] > 0)
        report["summary"] = [
            {"label": "Returned", "value": len(rows)},
            {"label": "Late returns", "value": late},
            {"label": "On time", "value": len(rows) - late},
            {
                "label": "Distinct members",
                "value": len({row["member_id"] for row in rows}),
            },
        ]
        report["empty_message"] = (
            "No books have been returned yet."
            if not search and not date_from and not date_to
            else "No returned loans match the selected filters."
        )

    elif report_type == "members":
        rows = list_members(
            search=search, date_from=date_from, date_to=date_to
        )
        report["columns"] = [
            {"key": "id", "label": "Member ID", "type": "code", "prefix": "MB"},
            {"key": "full_name", "label": "Name"},
            {"key": "email", "label": "Email"},
            {"key": "phone", "label": "Phone"},
            {
                "key": "registration_date",
                "label": "Registered",
                "type": "date",
            },
            {"key": "active_loans", "label": "Active loans", "type": "number"},
            {"key": "total_loans", "label": "Total loans", "type": "number"},
        ]
        report["rows"] = rows
        report["summary"] = [
            {"label": "Members", "value": len(rows)},
            {
                "label": "With active loans",
                "value": sum(1 for row in rows if row["active_loans"] > 0),
            },
            {
                "label": "Active loans",
                "value": sum(row["active_loans"] for row in rows),
            },
            {
                "label": "Total loans",
                "value": sum(row["total_loans"] for row in rows),
            },
        ]
        report["empty_message"] = (
            "No members have been registered yet."
            if not search and not date_from and not date_to
            else "No members match the selected filters."
        )

    elif report_type == "transactions":
        rows = list_transactions(
            search=search,
            status=status,
            date_from=date_from,
            date_to=date_to,
            date_field="issue_date",
        )
        rows = [_transaction_row_for_report(dict(row)) for row in rows]
        report["columns"] = [
            {
                "key": "id",
                "label": "Transaction",
                "type": "code",
                "prefix": "TXN",
            },
            {"key": "book_title", "label": "Book"},
            {"key": "member_name", "label": "Member"},
            {"key": "issue_date", "label": "Issued", "type": "date"},
            {"key": "due_date", "label": "Due", "type": "date"},
            {"key": "return_date", "label": "Returned", "type": "date"},
            {"key": "display_status", "label": "Status", "type": "status"},
            {"key": "days_late", "label": "Days late", "type": "number"},
        ]
        report["rows"] = rows
        report["summary"] = [
            {"label": "Transactions", "value": len(rows)},
            {
                "label": "Active",
                "value": sum(1 for row in rows if row["status"] == "issued"),
            },
            {
                "label": "Returned",
                "value": sum(1 for row in rows if row["status"] == "returned"),
            },
            {
                "label": "Overdue",
                "value": sum(1 for row in rows if row["is_overdue"]),
            },
        ]
        report["empty_message"] = (
            "No transactions have been recorded yet."
            if not search and not date_from and not date_to and status == "all"
            else "No transactions match the selected filters."
        )

    return report


# ---------------------------------------------------------------------------
# Maintenance
# ---------------------------------------------------------------------------


def clear_all_data() -> None:
    """Remove all demo/library records while keeping the schema intact."""
    db = get_db()
    db.execute("DELETE FROM transactions")
    db.execute("DELETE FROM members")
    db.execute("DELETE FROM books")
    db.execute(
        "DELETE FROM sqlite_sequence WHERE name IN ('books', 'members', 'transactions')"
    )
    db.commit()

"""SQLite persistence layer for the Employee Management System.

All SQL lives in this module.  Flask routes never construct SQL.

The key integrity guarantees:

1. Every connection enables foreign keys, so an employee cannot reference a
   department that does not exist.
2. Employee codes are generated from the inserted row id inside one
   ``BEGIN IMMEDIATE`` transaction.  The temporary code satisfies the
   ``EMP-%`` constraint and is replaced immediately after the insert, so two
   concurrent registrations can never receive the same code.
3. A department cannot be deleted while employees are assigned to it.  The
   application checks the count and SQLite's ``ON DELETE RESTRICT`` provides a
   final database-level guard.
"""

from __future__ import annotations

import math
import os
import re
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import date, timedelta

from flask import current_app, g

EMPLOYMENT_TYPES = ("Full-Time", "Part-Time", "Contract")
EMPLOYMENT_STATUSES = ("Active", "Inactive", "On Leave")


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

SCHEMA = """
CREATE TABLE IF NOT EXISTS departments (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    department_code TEXT NOT NULL,
    department_name TEXT NOT NULL,
    description     TEXT NOT NULL DEFAULT '',
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(department_code)) BETWEEN 2 AND 12),
    CHECK (length(trim(department_name)) BETWEEN 2 AND 80),
    CHECK (length(description) <= 500),
    CHECK (department_code GLOB '[A-Z][A-Z0-9-]*')
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_departments_code_unique
    ON departments(department_code COLLATE NOCASE);
CREATE UNIQUE INDEX IF NOT EXISTS idx_departments_name_unique
    ON departments(department_name COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS employees (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_code      TEXT NOT NULL UNIQUE,
    first_name         TEXT NOT NULL,
    last_name          TEXT NOT NULL,
    email              TEXT NOT NULL,
    phone              TEXT NOT NULL,
    gender             TEXT,
    date_of_birth      TEXT,
    address            TEXT NOT NULL,
    department_id      INTEGER NOT NULL REFERENCES departments(id)
                       ON DELETE RESTRICT,
    job_title          TEXT NOT NULL,
    employment_type    TEXT NOT NULL CHECK (
                           employment_type IN ('Full-Time', 'Part-Time', 'Contract')
                       ),
    hire_date          TEXT NOT NULL,
    employment_status  TEXT NOT NULL DEFAULT 'Active' CHECK (
                           employment_status IN ('Active', 'Inactive', 'On Leave')
                       ),
    emergency_contact  TEXT,
    emergency_phone    TEXT,
    notes              TEXT NOT NULL DEFAULT '',
    created_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (employee_code LIKE 'EMP-%'),
    CHECK (length(trim(first_name)) BETWEEN 1 AND 50),
    CHECK (length(trim(last_name)) BETWEEN 1 AND 50),
    CHECK (length(trim(email)) BETWEEN 3 AND 120),
    CHECK (length(trim(phone)) BETWEEN 7 AND 20),
    CHECK (gender IS NULL OR gender IN ('Male', 'Female', 'Other')),
    CHECK (
        date_of_birth IS NULL
        OR date_of_birth GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
    ),
    CHECK (length(trim(address)) BETWEEN 1 AND 255),
    CHECK (length(trim(job_title)) BETWEEN 2 AND 100),
    CHECK (
        hire_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
    ),
    CHECK (emergency_contact IS NULL OR length(emergency_contact) <= 100),
    CHECK (
        emergency_phone IS NULL
        OR length(trim(emergency_phone)) BETWEEN 7 AND 20
    ),
    CHECK (length(notes) <= 1000),
    CHECK (date_of_birth IS NULL OR date_of_birth < hire_date)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_employees_email_unique
    ON employees(email COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_employees_department
    ON employees(department_id);
CREATE INDEX IF NOT EXISTS idx_employees_status
    ON employees(employment_status);
CREATE INDEX IF NOT EXISTS idx_employees_type
    ON employees(employment_type);
CREATE INDEX IF NOT EXISTS idx_employees_hire_date
    ON employees(hire_date);
CREATE INDEX IF NOT EXISTS idx_employees_created
    ON employees(created_at);
CREATE INDEX IF NOT EXISTS idx_employees_name
    ON employees(last_name COLLATE NOCASE, first_name COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_employees_department_status
    ON employees(department_id, employment_status);
"""


# ---------------------------------------------------------------------------
# Domain exceptions
# ---------------------------------------------------------------------------

class EmployeeManagementError(Exception):
    """Base class for expected application errors."""


class RecordNotFoundError(EmployeeManagementError):
    """A requested record does not exist."""


class DuplicateRecordError(EmployeeManagementError):
    """A unique field is already in use."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


class BusinessRuleError(EmployeeManagementError):
    """An operation would violate an employee-management rule."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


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
        # Explicit transaction control: every write uses transaction().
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
    get_db().executescript(SCHEMA)


def reset_database() -> None:
    """Drop and recreate the application tables.

    Used only by ``seed_demo.py --reset``.  Dropping the tables also clears
    their AUTOINCREMENT counters, so employee codes restart at EMP-0001.
    """
    db = get_db()
    db.executescript(
        """
        DROP TABLE IF EXISTS employees;
        DROP TABLE IF EXISTS departments;
        """
    )
    db.executescript(SCHEMA)


@contextmanager
def transaction():
    """Run a group of writes atomically.

    ``BEGIN IMMEDIATE`` takes SQLite's write lock up front, so a read followed
    by a write cannot interleave with another writer.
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

_PHONE_DIGITS_SQL = (
    "REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(e.phone, ' ', ''), "
    "'+', ''), '-', ''), '(', ''), ')', ''), '.', '')"
)

_EMPLOYEE_ID_PATTERN = re.compile(r"^(?:emp[\s-]?)?0*(\d+)$", re.IGNORECASE)

SORT_SQL = {
    "name": ("e.last_name COLLATE NOCASE", "e.first_name COLLATE NOCASE"),
    "code": ("e.employee_code COLLATE NOCASE",),
    "email": ("e.email COLLATE NOCASE",),
    "department": ("d.department_name COLLATE NOCASE",),
    "job_title": ("e.job_title COLLATE NOCASE",),
    "type": ("e.employment_type",),
    "hire_date": ("e.hire_date",),
    "status": (
        "CASE e.employment_status "
        "WHEN 'Active' THEN 0 WHEN 'On Leave' THEN 1 ELSE 2 END",
    ),
    "created": ("e.created_at",),
}


def _rows_to_dicts(rows) -> list[dict]:
    return [dict(row) for row in rows]


def _clean_optional(value) -> str | None:
    text = (value or "").strip()
    return text or None


def _like_pattern(value: str) -> str:
    """Escape LIKE wildcards so a search term is matched literally."""
    text = str(value).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{text}%"


def _parse_employee_id(value: str) -> int | None:
    match = _EMPLOYEE_ID_PATTERN.fullmatch((value or "").strip())
    if not match:
        return None
    number = int(match.group(1))
    return number if number > 0 else None


def format_employee_code(employee_id: int) -> str:
    """Return the presentation code for an employee row id."""
    return f"EMP-{int(employee_id):04d}"


def _department_exists(db: sqlite3.Connection, department_id: int) -> bool:
    row = db.execute(
        "SELECT 1 FROM departments WHERE id = ?", (department_id,)
    ).fetchone()
    return row is not None


def _ensure_unique_department(
    db: sqlite3.Connection,
    department_code: str,
    department_name: str,
    exclude_department_id: int | None = None,
) -> None:
    excluded = exclude_department_id or 0
    if db.execute(
        "SELECT 1 FROM departments WHERE department_code = ? COLLATE NOCASE "
        "AND id != ?",
        (department_code, excluded),
    ).fetchone():
        raise DuplicateRecordError(
            "A department with this code already exists.",
            field="department_code",
        )
    if db.execute(
        "SELECT 1 FROM departments WHERE department_name = ? COLLATE NOCASE "
        "AND id != ?",
        (department_name, excluded),
    ).fetchone():
        raise DuplicateRecordError(
            "A department with this name already exists.",
            field="department_name",
        )


def _ensure_unique_email(
    db: sqlite3.Connection,
    email: str,
    exclude_employee_id: int | None = None,
) -> None:
    excluded = exclude_employee_id or 0
    if db.execute(
        "SELECT 1 FROM employees WHERE email = ? COLLATE NOCASE AND id != ?",
        (email, excluded),
    ).fetchone():
        raise DuplicateRecordError(
            "This email address is already registered.",
            field="email",
        )


def _department_integrity_error(exc: sqlite3.IntegrityError):
    message = str(exc)
    if "idx_departments_code_unique" in message or "departments.department_code" in message:
        return DuplicateRecordError(
            "A department with this code already exists.",
            field="department_code",
        )
    if "idx_departments_name_unique" in message or "departments.department_name" in message:
        return DuplicateRecordError(
            "A department with this name already exists.",
            field="department_name",
        )
    return None


def _employee_integrity_error(exc: sqlite3.IntegrityError):
    message = str(exc)
    if "idx_employees_email_unique" in message or "employees.email" in message:
        return DuplicateRecordError(
            "This email address is already registered.",
            field="email",
        )
    if "FOREIGN KEY" in message or "employees.department_id" in message:
        return BusinessRuleError(
            "The selected department no longer exists.",
            field="department_id",
        )
    return None


# ---------------------------------------------------------------------------
# Departments
# ---------------------------------------------------------------------------

def list_departments(search: str | None = None) -> list[dict]:
    """Return every department with employee counts, optionally filtered."""
    clauses: list[str] = []
    params: list = []
    term = (search or "").strip()
    if term:
        like = _like_pattern(term[:100])
        clauses.append(
            "(d.department_code LIKE ? ESCAPE '\\' "
            "OR d.department_name LIKE ? ESCAPE '\\')"
        )
        params.extend([like, like])

    sql = """
        SELECT d.id, d.department_code, d.department_name, d.description,
               d.created_at,
               COUNT(e.id) AS employee_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'Active'
                                 THEN 1 ELSE 0 END), 0) AS active_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'Inactive'
                                 THEN 1 ELSE 0 END), 0) AS inactive_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'On Leave'
                                 THEN 1 ELSE 0 END), 0) AS on_leave_count
        FROM departments d
        LEFT JOIN employees e ON e.department_id = d.id
    """
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " GROUP BY d.id ORDER BY d.department_name COLLATE NOCASE ASC"
    return _rows_to_dicts(get_db().execute(sql, params).fetchall())


def list_department_options() -> list[dict]:
    rows = get_db().execute(
        """
        SELECT id, department_code, department_name
        FROM departments
        ORDER BY department_name COLLATE NOCASE ASC
        """
    ).fetchall()
    return _rows_to_dicts(rows)


def get_department(department_id: int) -> dict | None:
    row = get_db().execute(
        """
        SELECT d.id, d.department_code, d.department_name, d.description,
               d.created_at,
               COUNT(e.id) AS employee_count
        FROM departments d
        LEFT JOIN employees e ON e.department_id = d.id
        WHERE d.id = ?
        GROUP BY d.id
        """,
        (department_id,),
    ).fetchone()
    return dict(row) if row else None


def create_department(
    department_code: str,
    department_name: str,
    description: str | None = None,
) -> int:
    try:
        with transaction() as db:
            _ensure_unique_department(db, department_code, department_name)
            cursor = db.execute(
                """
                INSERT INTO departments
                    (department_code, department_name, description)
                VALUES (?, ?, ?)
                """,
                (department_code, department_name, description or ""),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        mapped = _department_integrity_error(exc)
        if mapped:
            raise mapped from exc
        raise


def update_department(
    department_id: int,
    department_code: str,
    department_name: str,
    description: str | None = None,
) -> None:
    try:
        with transaction() as db:
            if not _department_exists(db, department_id):
                raise RecordNotFoundError("Department not found.")
            _ensure_unique_department(
                db, department_code, department_name, department_id
            )
            db.execute(
                """
                UPDATE departments
                SET department_code = ?, department_name = ?, description = ?
                WHERE id = ?
                """,
                (department_code, department_name, description or "", department_id),
            )
    except sqlite3.IntegrityError as exc:
        mapped = _department_integrity_error(exc)
        if mapped:
            raise mapped from exc
        raise


def delete_department(department_id: int) -> None:
    try:
        with transaction() as db:
            department = db.execute(
                "SELECT department_name FROM departments WHERE id = ?",
                (department_id,),
            ).fetchone()
            if department is None:
                raise RecordNotFoundError("Department not found.")
            employee_count = int(
                db.execute(
                    "SELECT COUNT(*) FROM employees WHERE department_id = ?",
                    (department_id,),
                ).fetchone()[0]
            )
            if employee_count:
                raise BusinessRuleError(
                    f"“{department['department_name']}” has {employee_count} "
                    "employee(s) assigned. Reassign or delete those employees "
                    "first.",
                    field="department_id",
                )
            db.execute("DELETE FROM departments WHERE id = ?", (department_id,))
    except sqlite3.IntegrityError as exc:
        if "FOREIGN KEY" in str(exc):
            raise BusinessRuleError(
                "This department still has employees assigned and cannot be deleted.",
                field="department_id",
            ) from exc
        raise


# ---------------------------------------------------------------------------
# Employees
# ---------------------------------------------------------------------------

EMPLOYEE_SELECT = """
SELECT e.id, e.employee_code, e.first_name, e.last_name,
       e.first_name || ' ' || e.last_name AS full_name,
       e.email, e.phone, e.gender, e.date_of_birth, e.address,
       e.department_id, d.department_code, d.department_name,
       e.job_title, e.employment_type, e.hire_date, e.employment_status,
       e.emergency_contact, e.emergency_phone, e.notes,
       e.created_at, e.updated_at
FROM employees e
JOIN departments d ON d.id = e.department_id
"""

EMPLOYEE_JOINS = """
FROM employees e
JOIN departments d ON d.id = e.department_id
"""


def _employee_where(
    filters: dict | None, forced_status: str | None = None
) -> tuple[list[str], list]:
    filters = filters or {}
    clauses: list[str] = []
    params: list = []

    query_text = (filters.get("q") or "").strip()[:100]
    if query_text:
        like = _like_pattern(query_text)
        parts = [
            "e.employee_code LIKE ? ESCAPE '\\'",
            "e.first_name LIKE ? ESCAPE '\\'",
            "e.last_name LIKE ? ESCAPE '\\'",
            "(e.first_name || ' ' || e.last_name) LIKE ? ESCAPE '\\'",
            "(e.last_name || ' ' || e.first_name) LIKE ? ESCAPE '\\'",
            "e.email LIKE ? ESCAPE '\\'",
            "e.phone LIKE ? ESCAPE '\\'",
            "d.department_name LIKE ? ESCAPE '\\'",
            "d.department_code LIKE ? ESCAPE '\\'",
            "e.job_title LIKE ? ESCAPE '\\'",
        ]
        params.extend([like] * len(parts))

        digits = re.sub(r"\D", "", query_text)
        if len(digits) >= 3:
            parts.append(f"{_PHONE_DIGITS_SQL} LIKE ? ESCAPE '\\'")
            params.append(_like_pattern(digits))

        employee_id = _parse_employee_id(query_text)
        if employee_id is not None:
            parts.append("e.id = ?")
            params.append(employee_id)

        clauses.append("(" + " OR ".join(parts) + ")")

    department_id = filters.get("department_id")
    if department_id:
        clauses.append("e.department_id = ?")
        params.append(int(department_id))

    status = forced_status or filters.get("employment_status")
    if status in EMPLOYMENT_STATUSES:
        clauses.append("e.employment_status = ?")
        params.append(status)

    employment_type = filters.get("employment_type")
    if employment_type in EMPLOYMENT_TYPES:
        clauses.append("e.employment_type = ?")
        params.append(employment_type)

    hire_from = filters.get("hire_from")
    if hire_from:
        clauses.append("e.hire_date >= ?")
        params.append(hire_from)
    hire_to = filters.get("hire_to")
    if hire_to:
        clauses.append("e.hire_date <= ?")
        params.append(hire_to)

    return clauses, params


def _count_employees(clauses: list[str], params: list) -> int:
    sql = "SELECT COUNT(*) " + EMPLOYEE_JOINS
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    return int(get_db().execute(sql, params).fetchone()[0])


def _query_employees(
    clauses: list[str],
    params: list,
    *,
    order_sql: str,
    limit: int | None = None,
    offset: int = 0,
) -> list[dict]:
    sql = EMPLOYEE_SELECT
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY " + order_sql
    query_params = list(params)
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        query_params.extend([int(limit), int(offset)])
    rows = get_db().execute(sql, query_params).fetchall()
    return _rows_to_dicts(rows)


def list_employees(
    filters: dict | None, page: int = 1, per_page: int = 15
) -> tuple[list[dict], int]:
    """Return one page of employees and the total number of matches."""
    clauses, params = _employee_where(filters)
    total = _count_employees(clauses, params)

    filter_values = filters or {}
    sort_key = filter_values.get("sort", "name")
    sort_parts = SORT_SQL.get(sort_key, SORT_SQL["name"])
    direction = "DESC" if filter_values.get("order") == "desc" else "ASC"
    order_sql = ", ".join(f"{part} {direction}" for part in sort_parts)
    order_sql += ", e.id ASC"

    per_page = max(1, min(int(per_page), 100))
    total_pages = max(1, math.ceil(total / per_page)) if total else 1
    page = min(max(1, int(page)), total_pages)
    offset = (page - 1) * per_page
    rows = _query_employees(
        clauses, params, order_sql=order_sql, limit=per_page, offset=offset
    )
    return rows, total


def get_employee(employee_id: int) -> dict | None:
    row = get_db().execute(
        EMPLOYEE_SELECT + " WHERE e.id = ?", (employee_id,)
    ).fetchone()
    return dict(row) if row else None


def get_employee_by_email(email: str) -> dict | None:
    row = get_db().execute(
        EMPLOYEE_SELECT + " WHERE e.email = ? COLLATE NOCASE", (email,)
    ).fetchone()
    return dict(row) if row else None


def create_employee(data: dict, created_at: str | None = None) -> int:
    """Insert an employee and generate an EMP-#### code from the row id.

    ``created_at`` is used only by the demo seed script to keep sample
    registration dates realistic; the application leaves it to the default.
    """
    department_id = int(data["department_id"])

    try:
        with transaction() as db:
            if not _department_exists(db, department_id):
                raise BusinessRuleError(
                    "Select a valid department.", field="department_id"
                )
            email = str(data["email"]).strip().lower()
            _ensure_unique_email(db, email)

            temporary_code = f"EMP-TMP-{uuid.uuid4().hex[:12].upper()}"
            cursor = db.execute(
                """
                INSERT INTO employees (
                    employee_code, first_name, last_name, email, phone,
                    gender, date_of_birth, address, department_id, job_title,
                    employment_type, hire_date, employment_status,
                    emergency_contact, emergency_phone, notes,
                    created_at, updated_at
                ) VALUES (
                    ?, ?, ?, ?, ?,
                    ?, ?, ?, ?, ?,
                    ?, ?, ?,
                    ?, ?, ?,
                    COALESCE(?, CURRENT_TIMESTAMP),
                    COALESCE(?, CURRENT_TIMESTAMP)
                )
                """,
                (
                    temporary_code,
                    data["first_name"],
                    data["last_name"],
                    email,
                    data["phone"],
                    _clean_optional(data.get("gender")),
                    _clean_optional(data.get("date_of_birth")),
                    data["address"],
                    department_id,
                    data["job_title"],
                    data["employment_type"],
                    data["hire_date"],
                    data["employment_status"],
                    _clean_optional(data.get("emergency_contact")),
                    _clean_optional(data.get("emergency_phone")),
                    (data.get("notes") or "").strip(),
                    created_at,
                    created_at,
                ),
            )
            employee_id = int(cursor.lastrowid)
            employee_code = format_employee_code(employee_id)
            db.execute(
                "UPDATE employees SET employee_code = ? WHERE id = ?",
                (employee_code, employee_id),
            )
            return employee_id
    except sqlite3.IntegrityError as exc:
        mapped = _employee_integrity_error(exc)
        if mapped:
            raise mapped from exc
        raise


def update_employee(employee_id: int, data: dict) -> None:
    department_id = int(data["department_id"])

    try:
        with transaction() as db:
            if not db.execute(
                "SELECT 1 FROM employees WHERE id = ?", (employee_id,)
            ).fetchone():
                raise RecordNotFoundError("Employee not found.")
            if not _department_exists(db, department_id):
                raise BusinessRuleError(
                    "Select a valid department.", field="department_id"
                )
            email = str(data["email"]).strip().lower()
            _ensure_unique_email(db, email, employee_id)

            db.execute(
                """
                UPDATE employees
                SET first_name = ?, last_name = ?, email = ?, phone = ?,
                    gender = ?, date_of_birth = ?, address = ?,
                    department_id = ?, job_title = ?, employment_type = ?,
                    hire_date = ?, employment_status = ?,
                    emergency_contact = ?, emergency_phone = ?, notes = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    data["first_name"],
                    data["last_name"],
                    email,
                    data["phone"],
                    _clean_optional(data.get("gender")),
                    _clean_optional(data.get("date_of_birth")),
                    data["address"],
                    department_id,
                    data["job_title"],
                    data["employment_type"],
                    data["hire_date"],
                    data["employment_status"],
                    _clean_optional(data.get("emergency_contact")),
                    _clean_optional(data.get("emergency_phone")),
                    (data.get("notes") or "").strip(),
                    employee_id,
                ),
            )
    except sqlite3.IntegrityError as exc:
        mapped = _employee_integrity_error(exc)
        if mapped:
            raise mapped from exc
        raise


def delete_employee(employee_id: int) -> None:
    with transaction() as db:
        row = db.execute(
            "SELECT id FROM employees WHERE id = ?", (employee_id,)
        ).fetchone()
        if row is None:
            raise RecordNotFoundError("Employee not found.")
        db.execute("DELETE FROM employees WHERE id = ?", (employee_id,))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def dashboard_stats() -> dict:
    """All workforce counters in one aggregate query."""
    cutoff = (date.today() - timedelta(days=30)).isoformat()
    row = get_db().execute(
        """
        SELECT COUNT(*) AS total_employees,
               COALESCE(SUM(employment_status = 'Active'), 0) AS active_count,
               COALESCE(SUM(employment_status = 'Inactive'), 0) AS inactive_count,
               COALESCE(SUM(employment_status = 'On Leave'), 0) AS on_leave_count,
               COALESCE(SUM(hire_date >= ?), 0) AS recent_hire_count,
               (SELECT COUNT(*) FROM departments) AS total_departments
        FROM employees
        """,
        (cutoff,),
    ).fetchone()
    return dict(row)


def department_distribution() -> list[dict]:
    """Employee counts by department, including departments with zero."""
    rows = get_db().execute(
        """
        SELECT d.id, d.department_code, d.department_name,
               COUNT(e.id) AS employee_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'Active'
                                 THEN 1 ELSE 0 END), 0) AS active_count
        FROM departments d
        LEFT JOIN employees e ON e.department_id = d.id
        GROUP BY d.id
        ORDER BY employee_count DESC, d.department_name COLLATE NOCASE ASC
        """
    ).fetchall()
    result = _rows_to_dicts(rows)
    total = sum(int(row["employee_count"]) for row in result)
    for row in result:
        row["percentage"] = (
            round(int(row["employee_count"]) * 100 / total) if total else 0
        )
    return result


def recent_hires(limit: int = 6) -> list[dict]:
    limit = max(1, min(int(limit), 20))
    rows = get_db().execute(
        """
        SELECT e.id, e.employee_code, e.first_name, e.last_name,
               e.first_name || ' ' || e.last_name AS full_name,
               e.job_title, e.hire_date, e.employment_status,
               d.department_name
        FROM employees e
        JOIN departments d ON d.id = e.department_id
        ORDER BY e.hire_date DESC, e.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return _rows_to_dicts(rows)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

def report_employee_rows(
    filters: dict | None, forced_status: str | None = None
) -> list[dict]:
    clauses, params = _employee_where(filters, forced_status=forced_status)
    order_sql = (
        "e.last_name COLLATE NOCASE ASC, e.first_name COLLATE NOCASE ASC, "
        "e.id ASC"
    )
    return _query_employees(clauses, params, order_sql=order_sql)


def report_recently_joined_rows(
    filters: dict | None, days: int = 30
) -> list[dict]:
    filters = dict(filters or {})
    if not filters.get("hire_from") and not filters.get("hire_to"):
        today = date.today()
        filters["hire_from"] = (today - timedelta(days=days)).isoformat()
        filters["hire_to"] = today.isoformat()
    clauses, params = _employee_where(filters)
    order_sql = "e.hire_date DESC, e.id DESC"
    return _query_employees(clauses, params, order_sql=order_sql)


def report_department_rows(filters: dict | None) -> list[dict]:
    """Aggregate matching employees by department.

    Every department is shown (with zero counts) unless a department filter is
    applied; employee filters live in the LEFT JOIN so non-matching departments
    are not removed from the report.
    """
    filters = filters or {}
    employee_filters = dict(filters)
    employee_filters["department_id"] = None
    clauses, params = _employee_where(employee_filters)
    join_sql = " AND ".join(clauses) if clauses else "1 = 1"

    sql = f"""
        SELECT d.id AS department_id, d.department_code, d.department_name,
               COUNT(e.id) AS employee_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'Active'
                                 THEN 1 ELSE 0 END), 0) AS active_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'Inactive'
                                 THEN 1 ELSE 0 END), 0) AS inactive_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'On Leave'
                                 THEN 1 ELSE 0 END), 0) AS on_leave_count
        FROM departments d
        LEFT JOIN employees e ON e.department_id = d.id AND {join_sql}
    """
    query_params = list(params)
    department_id = filters.get("department_id")
    if department_id:
        sql += " WHERE d.id = ?"
        query_params.append(int(department_id))
    sql += " GROUP BY d.id ORDER BY d.department_name COLLATE NOCASE ASC"
    return _rows_to_dicts(get_db().execute(sql, query_params).fetchall())


def report_employment_type_rows(filters: dict | None) -> list[dict]:
    """Aggregate matching employees by employment type.

    When no type filter is applied, all three fixed types are returned,
    including zero rows.
    """
    filters = filters or {}
    selected_type = filters.get("employment_type")
    employee_filters = dict(filters)
    employee_filters["employment_type"] = None
    clauses, params = _employee_where(employee_filters)
    if selected_type in EMPLOYMENT_TYPES:
        clauses.append("e.employment_type = ?")
        params.append(selected_type)

    where_sql = " AND ".join(clauses) if clauses else "1 = 1"
    rows = get_db().execute(
        f"""
        SELECT e.employment_type,
               COUNT(*) AS employee_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'Active'
                                 THEN 1 ELSE 0 END), 0) AS active_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'Inactive'
                                 THEN 1 ELSE 0 END), 0) AS inactive_count,
               COALESCE(SUM(CASE WHEN e.employment_status = 'On Leave'
                                 THEN 1 ELSE 0 END), 0) AS on_leave_count
        FROM employees e
        JOIN departments d ON d.id = e.department_id
        WHERE {where_sql}
        GROUP BY e.employment_type
        """,
        params,
    ).fetchall()

    by_type = {row["employment_type"]: dict(row) for row in rows}
    types = (
        [selected_type]
        if selected_type in EMPLOYMENT_TYPES
        else list(EMPLOYMENT_TYPES)
    )
    result = []
    for employment_type in types:
        row = by_type.get(employment_type)
        if row is None:
            row = {
                "employment_type": employment_type,
                "employee_count": 0,
                "active_count": 0,
                "inactive_count": 0,
                "on_leave_count": 0,
            }
        result.append(row)
    return result

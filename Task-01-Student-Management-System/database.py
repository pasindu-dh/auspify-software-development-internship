"""SQLite data-access layer for the Student Management System.

Every SQL statement in the application lives in this module, keeping Flask
view functions focused on HTTP concerns. All values supplied by users are
passed through parameter binding (``?`` or ``:name`` placeholders), which is
the correct defence against SQL injection.
"""

from __future__ import annotations

import os
import re
import sqlite3
from typing import Any

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    phone         TEXT,
    gender        TEXT,
    date_of_birth TEXT,
    course        TEXT,
    address       TEXT,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_students_full_name ON students (full_name);
CREATE INDEX IF NOT EXISTS idx_students_course ON students (course);
"""

STUDENT_COLUMNS = (
    "full_name",
    "email",
    "phone",
    "gender",
    "date_of_birth",
    "course",
    "address",
)


class DuplicateEmailError(Exception):
    """Raised when an email address already belongs to another student."""


# ---------------------------------------------------------------------------
# Connection lifecycle
# ---------------------------------------------------------------------------


def get_db() -> sqlite3.Connection:
    """Open one SQLite connection per request and reuse it via Flask's ``g``."""
    if "db" not in g:
        connection = sqlite3.connect(current_app.config["DATABASE"], timeout=5)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def close_db(exception: BaseException | None = None) -> None:
    """Close the request-scoped connection (registered as a teardown handler)."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db() -> None:
    """Create the schema when the database file is new or missing tables."""
    connection = get_db()
    connection.executescript(SCHEMA)
    connection.commit()


def init_app(app) -> None:
    """Wire the database into a Flask app and guarantee it exists."""
    app.teardown_appcontext(close_db)
    os.makedirs(app.instance_path, exist_ok=True)
    parent_directory = os.path.dirname(app.config["DATABASE"])
    if parent_directory:
        os.makedirs(parent_directory, exist_ok=True)
    with app.app_context():
        init_db()


# ---------------------------------------------------------------------------
# Read operations
# ---------------------------------------------------------------------------


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def list_students(search: str | None = None) -> list[dict[str, Any]]:
    """Return all students newest-first, optionally filtered by a search term.

    The search covers name, email, course and student ID. For example,
    ``STU-0004``, ``stu-4`` and ``4`` all match the student whose id is 4.
    """
    sql = "SELECT * FROM students"
    parameters: list[Any] = []

    if search:
        term = search.strip()
        wildcard = f"%{term.lower()}%"
        clauses = [
            "LOWER(full_name) LIKE ?",
            "LOWER(email) LIKE ?",
            "LOWER(COALESCE(course, '')) LIKE ?",
        ]
        parameters = [wildcard, wildcard, wildcard]

        id_match = re.fullmatch(r"(?:stu-?)?0*(\d+)", term, flags=re.IGNORECASE)
        if id_match:
            clauses.append("id = ?")
            parameters.append(int(id_match.group(1)))

        sql += " WHERE (" + " OR ".join(clauses) + ")"

    sql += " ORDER BY id DESC"
    rows = get_db().execute(sql, parameters).fetchall()
    return [dict(row) for row in rows]


def get_student(student_id: int) -> dict[str, Any] | None:
    """Fetch one student by primary key, or ``None`` if it does not exist."""
    row = get_db().execute(
        "SELECT * FROM students WHERE id = ?", (student_id,)
    ).fetchone()
    return _row_to_dict(row)


def get_student_by_email(email: str) -> dict[str, Any] | None:
    """Fetch a student by email using a case-insensitive comparison."""
    row = get_db().execute(
        "SELECT * FROM students WHERE LOWER(email) = LOWER(?)", (email,)
    ).fetchone()
    return _row_to_dict(row)


def count_students() -> int:
    row = get_db().execute("SELECT COUNT(*) AS total FROM students").fetchone()
    return int(row["total"])


def count_courses() -> int:
    row = get_db().execute(
        """
        SELECT COUNT(DISTINCT course) AS total
          FROM students
         WHERE course IS NOT NULL AND TRIM(course) <> ''
        """
    ).fetchone()
    return int(row["total"])


def count_students_this_month() -> int:
    row = get_db().execute(
        """
        SELECT COUNT(*) AS total
          FROM students
         WHERE strftime('%Y-%m', created_at) = strftime('%Y-%m', 'now')
        """
    ).fetchone()
    return int(row["total"])


def recent_students(limit: int = 5) -> list[dict[str, Any]]:
    rows = get_db().execute(
        "SELECT * FROM students ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# Write operations
# ---------------------------------------------------------------------------


def _student_values(data: dict[str, str]) -> dict[str, str | None]:
    """Keep editable columns only; store an empty optional address as NULL."""
    values: dict[str, str | None] = {
        column: data.get(column, "") for column in STUDENT_COLUMNS
    }
    values["address"] = values["address"] or None
    return values


def create_student(data: dict[str, str]) -> int:
    """Insert a student and return its generated numeric id.

    Raises ``DuplicateEmailError`` when the unique constraint is violated.
    """
    connection = get_db()
    try:
        cursor = connection.execute(
            """
            INSERT INTO students
                (full_name, email, phone, gender, date_of_birth, course, address)
            VALUES
                (:full_name, :email, :phone, :gender, :date_of_birth,
                 :course, :address)
            """,
            _student_values(data),
        )
        connection.commit()
    except sqlite3.IntegrityError as exc:
        connection.rollback()
        if "UNIQUE" in str(exc).upper():
            raise DuplicateEmailError("That email address is already registered.") from exc
        raise
    return int(cursor.lastrowid)


def update_student(student_id: int, data: dict[str, str]) -> bool:
    """Update a student. Return ``False`` when the id no longer exists."""
    connection = get_db()
    parameters = {**_student_values(data), "student_id": student_id}
    try:
        cursor = connection.execute(
            """
            UPDATE students
               SET full_name     = :full_name,
                   email         = :email,
                   phone         = :phone,
                   gender        = :gender,
                   date_of_birth = :date_of_birth,
                   course        = :course,
                   address       = :address
             WHERE id = :student_id
            """,
            parameters,
        )
        connection.commit()
    except sqlite3.IntegrityError as exc:
        connection.rollback()
        if "UNIQUE" in str(exc).upper():
            raise DuplicateEmailError("That email address is already registered.") from exc
        raise
    return cursor.rowcount > 0


def delete_student(student_id: int) -> bool:
    """Delete a student. Return ``False`` when no matching row existed."""
    connection = get_db()
    cursor = connection.execute("DELETE FROM students WHERE id = ?", (student_id,))
    connection.commit()
    return cursor.rowcount > 0

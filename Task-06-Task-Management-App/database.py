"""SQLite persistence layer for the Auspify Task Management App.

All SQL lives in this module. Flask routes never construct SQL.

Integrity guarantees:

1. Every connection enables foreign keys, so tasks always belong to a real
   user and projects cannot be orphaned silently.
2. Writes use ``BEGIN IMMEDIATE`` so task/project updates cannot interleave.
3. Email addresses are unique case-insensitively; project names are unique per
   user, also case-insensitively.
4. A task's project must belong to the same user. SQLite cannot express that
   cross-table ownership rule cleanly, so the data layer enforces it and the
   test suite covers it.
5. Completed tasks always carry a ``completed_at`` timestamp; reopening clears
   it. The database enforces the pairing with a CHECK constraint.
6. Every task query is scoped by ``user_id``. There is no unscoped fetch.

Dates:

- ``due_date`` is a local calendar date in ``YYYY-MM-DD`` form. Deadlines are
  calendar concepts, so storing a date avoids timezone drift.
- ``created_at``, ``updated_at`` and ``completed_at`` are UTC timestamps.
"""

from __future__ import annotations

import math
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

from flask import current_app, g

PRIORITIES = ("low", "medium", "high")
STATUSES = ("todo", "in_progress", "completed")
DUE_FILTERS = ("overdue", "today", "week", "none", "has")
TASK_SORT_KEYS = ("due", "priority", "created", "updated", "title", "status")
PER_PAGE_OPTIONS = (10, 15, 25, 50)
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DATE_GLOB = "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'"
UTC_GLOB = (
    "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] "
    "[0-9][0-9]:[0-9][0-9]:[0-9][0-9]'"
)
EXPORT_ROW_LIMIT = 10000


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL,
    email         TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(full_name)) BETWEEN 2 AND 100),
    CHECK (length(trim(email)) BETWEEN 3 AND 120),
    CHECK (length(password_hash) BETWEEN 20 AND 512)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique
    ON users (email COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS projects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    color       TEXT NOT NULL DEFAULT '#2563eb',
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(name)) BETWEEN 1 AND 60),
    CHECK (length(description) <= 500),
    CHECK (color GLOB '#[0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f]')
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_projects_user_name_unique
    ON projects (user_id, name COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_projects_user_archived
    ON projects (user_id, is_archived);

CREATE TABLE IF NOT EXISTS tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    project_id   INTEGER REFERENCES projects (id) ON DELETE SET NULL,
    title        TEXT NOT NULL,
    description  TEXT NOT NULL DEFAULT '',
    priority     TEXT NOT NULL DEFAULT 'medium'
                 CHECK (priority IN ('low', 'medium', 'high')),
    status       TEXT NOT NULL DEFAULT 'todo'
                 CHECK (status IN ('todo', 'in_progress', 'completed')),
    due_date     TEXT,
    completed_at TEXT,
    created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(title)) BETWEEN 1 AND 120),
    CHECK (length(description) <= 2000),
    CHECK (
        due_date IS NULL
        OR (
            due_date GLOB {DATE_GLOB}
            AND date(due_date) IS NOT NULL
            AND date(due_date) = due_date
        )
    ),
    CHECK (completed_at IS NULL OR completed_at GLOB {UTC_GLOB}),
    CHECK (
        (status = 'completed' AND completed_at IS NOT NULL)
        OR (status <> 'completed' AND completed_at IS NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_tasks_user_status
    ON tasks (user_id, status);
CREATE INDEX IF NOT EXISTS idx_tasks_user_due
    ON tasks (user_id, due_date);
CREATE INDEX IF NOT EXISTS idx_tasks_user_priority
    ON tasks (user_id, priority);
CREATE INDEX IF NOT EXISTS idx_tasks_user_updated
    ON tasks (user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_tasks_project
    ON tasks (project_id);
"""


# ---------------------------------------------------------------------------
# Date/time helpers
# ---------------------------------------------------------------------------

def utc_now() -> str:
    """Return the current UTC time in the storage format.

    Tests monkeypatch this function to control the clock.
    """
    return datetime.now(timezone.utc).strftime(DATETIME_FORMAT)


def parse_utc(value: str | None) -> datetime | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        parsed = datetime.strptime(text, DATETIME_FORMAT)
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc)


def local_datetime(value: str | None) -> datetime | None:
    parsed = parse_utc(value)
    return parsed.astimezone() if parsed is not None else None


def local_date(value: str | None) -> date | None:
    parsed = local_datetime(value)
    return parsed.date() if parsed is not None else None


def format_local_datetime(value: str | None, include_time: bool = True) -> str:
    parsed = local_datetime(value)
    if parsed is None:
        return "—"
    if include_time:
        return parsed.strftime("%d %b %Y, %H:%M")
    return parsed.strftime("%d %b %Y")


def format_local_date(value: date | str | None) -> str:
    if value is None:
        return "—"
    if isinstance(value, str):
        try:
            value = date.fromisoformat(value)
        except ValueError:
            return "—"
    return value.strftime("%d %b %Y")


def week_start(value: date) -> date:
    return value - timedelta(days=value.weekday())


# ---------------------------------------------------------------------------
# Domain exceptions
# ---------------------------------------------------------------------------

class TaskAppError(Exception):
    """Base class for expected application errors."""


class RecordNotFoundError(TaskAppError):
    """A requested record does not exist or is not visible to this user."""


class DuplicateRecordError(TaskAppError):
    """A unique field is already in use."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


class BusinessRuleError(TaskAppError):
    """An operation would violate an application rule."""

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
        connection.isolation_level = None
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        g.db = connection
    return g.db


def close_db(exception=None) -> None:  # noqa: ARG001
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def init_db() -> None:
    """Create the schema if needed. Never inserts demo data."""
    get_db().executescript(SCHEMA)


def reset_database() -> None:
    """Drop and recreate all tables. Used only by ``seed_demo.py --reset``."""
    db = get_db()
    db.executescript(
        """
        DROP TABLE IF EXISTS tasks;
        DROP TABLE IF EXISTS projects;
        DROP TABLE IF EXISTS users;
        """
    )
    db.executescript(SCHEMA)


@contextmanager
def transaction():
    """Run a group of writes atomically under SQLite's write lock."""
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
# Small query helpers
# ---------------------------------------------------------------------------

def _rows_to_dicts(rows) -> list[dict]:
    return [dict(row) for row in rows]


def _row_to_dict(row) -> dict | None:
    return dict(row) if row is not None else None


def _like_pattern(value: str | None) -> str:
    text = (value or "").strip()
    text = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{text}%"


def _clean_optional(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _project_is_owned(db: sqlite3.Connection, user_id: int, project_id: int) -> bool:
    row = db.execute(
        "SELECT 1 FROM projects WHERE id = ? AND user_id = ?",
        (project_id, user_id),
    ).fetchone()
    return row is not None


def _assert_project_owned(db: sqlite3.Connection, user_id: int, project_id) -> None:
    if project_id is None:
        return
    if not _project_is_owned(db, user_id, int(project_id)):
        raise BusinessRuleError(
            "Choose one of your own projects.", "project_id"
        )


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def get_user_by_id(user_id: int) -> dict | None:
    row = get_db().execute(
        "SELECT * FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    return _row_to_dict(row)


def get_user_by_email(email: str) -> dict | None:
    row = get_db().execute(
        "SELECT * FROM users WHERE email = ? COLLATE NOCASE",
        ((email or "").strip().lower(),),
    ).fetchone()
    return _row_to_dict(row)


def create_user(full_name: str, email: str, password_hash: str) -> int:
    with transaction() as db:
        try:
            cursor = db.execute(
                """
                INSERT INTO users (full_name, email, password_hash)
                VALUES (?, ?, ?)
                """,
                (full_name, email, password_hash),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateRecordError(
                "An account with this email already exists.", "email"
            ) from exc
        return int(cursor.lastrowid)


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

_PROJECT_SELECT = """
SELECT
    p.*,
    COUNT(t.id) AS task_count,
    COALESCE(SUM(CASE WHEN t.status = 'completed' THEN 1 ELSE 0 END), 0)
        AS completed_count,
    COALESCE(SUM(CASE WHEN t.status <> 'completed' THEN 1 ELSE 0 END), 0)
        AS open_count
FROM projects p
LEFT JOIN tasks t ON t.project_id = p.id AND t.user_id = p.user_id
WHERE p.user_id = ?
"""


def _decorate_project(row: dict) -> dict:
    total = int(row.get("task_count") or 0)
    completed = int(row.get("completed_count") or 0)
    row["progress"] = round(completed * 100 / total) if total else 0
    return row


def list_projects(user_id: int, include_archived: bool = True) -> list[dict]:
    sql = _PROJECT_SELECT
    params: list[object] = [user_id]
    if not include_archived:
        sql += " AND p.is_archived = 0"
    sql += " GROUP BY p.id ORDER BY p.is_archived ASC, p.name COLLATE NOCASE ASC"
    rows = get_db().execute(sql, tuple(params)).fetchall()
    return [_decorate_project(dict(row)) for row in rows]


def get_project(user_id: int, project_id: int) -> dict | None:
    sql = _PROJECT_SELECT + " AND p.id = ? GROUP BY p.id"
    row = get_db().execute(sql, (user_id, project_id)).fetchone()
    return _decorate_project(dict(row)) if row is not None else None


def create_project(user_id: int, data: dict) -> int:
    with transaction() as db:
        try:
            cursor = db.execute(
                """
                INSERT INTO projects (user_id, name, description, color)
                VALUES (?, ?, ?, ?)
                """,
                (
                    user_id,
                    data["name"],
                    data.get("description") or "",
                    data.get("color") or "#2563eb",
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateRecordError(
                "You already have a project with this name.", "name"
            ) from exc
        return int(cursor.lastrowid)


def update_project(user_id: int, project_id: int, data: dict) -> None:
    with transaction() as db:
        try:
            cursor = db.execute(
                """
                UPDATE projects
                SET name = ?, description = ?, color = ?, updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (
                    data["name"],
                    data.get("description") or "",
                    data.get("color") or "#2563eb",
                    utc_now(),
                    project_id,
                    user_id,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateRecordError(
                "You already have a project with this name.", "name"
            ) from exc
        if cursor.rowcount == 0:
            raise RecordNotFoundError("Project not found.")


def set_project_archived(user_id: int, project_id: int, archived: bool) -> None:
    with transaction() as db:
        cursor = db.execute(
            """
            UPDATE projects
            SET is_archived = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (1 if archived else 0, utc_now(), project_id, user_id),
        )
        if cursor.rowcount == 0:
            raise RecordNotFoundError("Project not found.")


def delete_project(user_id: int, project_id: int) -> None:
    with transaction() as db:
        cursor = db.execute(
            "DELETE FROM projects WHERE id = ? AND user_id = ?",
            (project_id, user_id),
        )
        if cursor.rowcount == 0:
            raise RecordNotFoundError("Project not found.")


# ---------------------------------------------------------------------------
# Task queries
# ---------------------------------------------------------------------------

_TASK_SELECT = """
SELECT
    t.*,
    p.name AS project_name,
    p.color AS project_color
FROM tasks t
LEFT JOIN projects p ON p.id = t.project_id
"""


def _build_task_filter(user_id: int, filters: dict | None, today: date) -> tuple[str, list[object]]:
    filters = filters or {}
    clauses = ["t.user_id = ?"]
    params: list[object] = [user_id]

    query = (filters.get("q") or "").strip()
    if query:
        pattern = _like_pattern(query)
        clauses.append(
            "(t.title LIKE ? ESCAPE '\\' OR t.description LIKE ? ESCAPE '\\' "
            "OR IFNULL(p.name, '') LIKE ? ESCAPE '\\')"
        )
        params.extend([pattern, pattern, pattern])

    status = filters.get("status")
    if status in STATUSES:
        clauses.append("t.status = ?")
        params.append(status)

    priority = filters.get("priority")
    if priority in PRIORITIES:
        clauses.append("t.priority = ?")
        params.append(priority)

    project_id = filters.get("project_id")
    if project_id is not None:
        clauses.append("t.project_id = ?")
        params.append(int(project_id))

    due = filters.get("due")
    if due == "overdue":
        clauses.append(
            "t.status <> 'completed' AND t.due_date IS NOT NULL AND t.due_date < ?"
        )
        params.append(today.isoformat())
    elif due == "today":
        clauses.append("t.status <> 'completed' AND t.due_date = ?")
        params.append(today.isoformat())
    elif due == "week":
        clauses.append(
            "t.status <> 'completed' AND t.due_date IS NOT NULL "
            "AND t.due_date BETWEEN ? AND ?"
        )
        params.extend([today.isoformat(), (today + timedelta(days=7)).isoformat()])
    elif due == "none":
        clauses.append("t.due_date IS NULL")
    elif due == "has":
        clauses.append("t.due_date IS NOT NULL")

    return " WHERE " + " AND ".join(clauses), params


def _build_task_order(sort: str, direction: str) -> str:
    direction = "DESC" if direction == "desc" else "ASC"
    if sort == "priority":
        return (
            "CASE t.priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END "
            f"{direction}, t.id DESC"
        )
    if sort == "created":
        return f"t.created_at {direction}, t.id DESC"
    if sort == "updated":
        return f"t.updated_at {direction}, t.id DESC"
    if sort == "title":
        return f"t.title COLLATE NOCASE {direction}, t.id DESC"
    if sort == "status":
        return (
            "CASE t.status WHEN 'todo' THEN 0 WHEN 'in_progress' THEN 1 ELSE 2 END "
            f"{direction}, t.id DESC"
        )
    # Default: open tasks first, soonest deadline first, undated tasks last.
    if direction == "DESC":
        return (
            "(t.status = 'completed') ASC, t.due_date IS NULL ASC, "
            "t.due_date DESC, t.id DESC"
        )
    return (
        "(t.status = 'completed') ASC, t.due_date IS NULL ASC, "
        "t.due_date ASC, t.id DESC"
    )


def list_tasks(
    user_id: int,
    filters: dict | None = None,
    sort: str = "due",
    direction: str = "asc",
    page: int = 1,
    per_page: int = 15,
    today: date | None = None,
) -> tuple[list[dict], int]:
    today = today or date.today()
    if sort not in TASK_SORT_KEYS:
        sort = "due"
    direction = "desc" if direction == "desc" else "asc"
    per_page = per_page if per_page in PER_PAGE_OPTIONS else 15
    page = max(1, int(page or 1))

    where_sql, params = _build_task_filter(user_id, filters, today)
    db = get_db()
    total_row = db.execute(
        "SELECT COUNT(*) AS total FROM tasks t "
        "LEFT JOIN projects p ON p.id = t.project_id" + where_sql,
        tuple(params),
    ).fetchone()
    total = int(total_row["total"])
    total_pages = max(1, math.ceil(total / per_page)) if per_page else 1
    page = min(page, total_pages)

    offset = (page - 1) * per_page
    rows = db.execute(
        _TASK_SELECT
        + where_sql
        + " ORDER BY "
        + _build_task_order(sort, direction)
        + " LIMIT ? OFFSET ?",
        tuple(params + [per_page, offset]),
    ).fetchall()
    return _rows_to_dicts(rows), total


def list_all_tasks(
    user_id: int,
    filters: dict | None = None,
    sort: str = "due",
    direction: str = "asc",
    today: date | None = None,
    limit: int = EXPORT_ROW_LIMIT,
) -> list[dict]:
    today = today or date.today()
    if sort not in TASK_SORT_KEYS:
        sort = "due"
    direction = "desc" if direction == "desc" else "asc"
    where_sql, params = _build_task_filter(user_id, filters, today)
    rows = get_db().execute(
        _TASK_SELECT
        + where_sql
        + " ORDER BY "
        + _build_task_order(sort, direction)
        + " LIMIT ?",
        tuple(params + [limit]),
    ).fetchall()
    return _rows_to_dicts(rows)


def get_task(user_id: int, task_id: int) -> dict | None:
    row = get_db().execute(
        _TASK_SELECT + " WHERE t.id = ? AND t.user_id = ?",
        (task_id, user_id),
    ).fetchone()
    return _row_to_dict(row)


def _completed_at_for(status: str, existing: str | None) -> str | None:
    if status == "completed":
        return existing or utc_now()
    return None


def create_task(user_id: int, data: dict) -> int:
    with transaction() as db:
        project_id = data.get("project_id")
        _assert_project_owned(db, user_id, project_id)
        status = data.get("status") or "todo"
        completed_at = utc_now() if status == "completed" else None
        cursor = db.execute(
            """
            INSERT INTO tasks (
                user_id, project_id, title, description, priority, status,
                due_date, completed_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                project_id,
                data["title"],
                data.get("description") or "",
                data.get("priority") or "medium",
                status,
                _clean_optional(data.get("due_date")),
                completed_at,
            ),
        )
        return int(cursor.lastrowid)


def update_task(user_id: int, task_id: int, data: dict) -> None:
    existing = get_task(user_id, task_id)
    if existing is None:
        raise RecordNotFoundError("Task not found.")
    with transaction() as db:
        project_id = data.get("project_id")
        _assert_project_owned(db, user_id, project_id)
        status = data.get("status") or "todo"
        completed_at = _completed_at_for(status, existing.get("completed_at"))
        cursor = db.execute(
            """
            UPDATE tasks
            SET project_id = ?, title = ?, description = ?, priority = ?,
                status = ?, due_date = ?, completed_at = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                project_id,
                data["title"],
                data.get("description") or "",
                data.get("priority") or "medium",
                status,
                _clean_optional(data.get("due_date")),
                completed_at,
                utc_now(),
                task_id,
                user_id,
            ),
        )
        if cursor.rowcount == 0:
            raise RecordNotFoundError("Task not found.")


def set_task_status(user_id: int, task_id: int, status: str) -> None:
    if status not in STATUSES:
        raise BusinessRuleError("Choose a valid task status.", "status")
    existing = get_task(user_id, task_id)
    if existing is None:
        raise RecordNotFoundError("Task not found.")
    with transaction() as db:
        cursor = db.execute(
            """
            UPDATE tasks
            SET status = ?, completed_at = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                status,
                _completed_at_for(status, existing.get("completed_at")),
                utc_now(),
                task_id,
                user_id,
            ),
        )
        if cursor.rowcount == 0:
            raise RecordNotFoundError("Task not found.")


def delete_task(user_id: int, task_id: int) -> None:
    with transaction() as db:
        cursor = db.execute(
            "DELETE FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id),
        )
        if cursor.rowcount == 0:
            raise RecordNotFoundError("Task not found.")


# ---------------------------------------------------------------------------
# Dashboard and report queries
# ---------------------------------------------------------------------------

def dashboard_stats(user_id: int, today: date | None = None) -> dict:
    today = today or date.today()
    start_of_week = week_start(today)
    db = get_db()
    row = db.execute(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(CASE WHEN status = 'todo' THEN 1 ELSE 0 END), 0)
                AS todo,
            COALESCE(SUM(CASE WHEN status = 'in_progress' THEN 1 ELSE 0 END), 0)
                AS in_progress,
            COALESCE(SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END), 0)
                AS completed,
            COALESCE(SUM(CASE WHEN status <> 'completed'
                AND due_date IS NOT NULL AND due_date < ? THEN 1 ELSE 0 END), 0)
                AS overdue,
            COALESCE(SUM(CASE WHEN status <> 'completed' AND due_date = ?
                THEN 1 ELSE 0 END), 0) AS due_today,
            COALESCE(SUM(CASE WHEN status = 'completed'
                AND date(completed_at, 'localtime') >= ? THEN 1 ELSE 0 END), 0)
                AS completed_this_week
        FROM tasks
        WHERE user_id = ?
        """,
        (today.isoformat(), today.isoformat(), start_of_week.isoformat(), user_id),
    ).fetchone()
    stats = dict(row)
    for key in (
        "total", "todo", "in_progress", "completed", "overdue",
        "due_today", "completed_this_week",
    ):
        stats[key] = int(stats[key] or 0)
    stats["open"] = stats["total"] - stats["completed"]
    stats["completion_rate"] = (
        round(stats["completed"] * 100 / stats["total"], 1)
        if stats["total"] else 0.0
    )
    stats["today"] = today
    stats["week_start"] = start_of_week
    return stats


def upcoming_tasks(
    user_id: int, today: date | None = None, days: int = 7, limit: int = 6
) -> list[dict]:
    today = today or date.today()
    rows = get_db().execute(
        _TASK_SELECT
        + """
        WHERE t.user_id = ? AND t.status <> 'completed'
          AND t.due_date IS NOT NULL
          AND t.due_date BETWEEN ? AND ?
        ORDER BY t.due_date ASC,
                 CASE t.priority WHEN 'high' THEN 0
                                 WHEN 'medium' THEN 1 ELSE 2 END ASC,
                 t.id DESC
        LIMIT ?
        """,
        (
            user_id,
            today.isoformat(),
            (today + timedelta(days=days)).isoformat(),
            limit,
        ),
    ).fetchall()
    return _rows_to_dicts(rows)


def overdue_tasks(
    user_id: int, today: date | None = None, limit: int = 6
) -> list[dict]:
    today = today or date.today()
    rows = get_db().execute(
        _TASK_SELECT
        + """
        WHERE t.user_id = ? AND t.status <> 'completed'
          AND t.due_date IS NOT NULL AND t.due_date < ?
        ORDER BY t.due_date ASC,
                 CASE t.priority WHEN 'high' THEN 0
                                 WHEN 'medium' THEN 1 ELSE 2 END ASC,
                 t.id DESC
        LIMIT ?
        """,
        (user_id, today.isoformat(), limit),
    ).fetchall()
    return _rows_to_dicts(rows)


def due_today_tasks(
    user_id: int, today: date | None = None, limit: int = 6
) -> list[dict]:
    today = today or date.today()
    rows = get_db().execute(
        _TASK_SELECT
        + """
        WHERE t.user_id = ? AND t.status <> 'completed' AND t.due_date = ?
        ORDER BY CASE t.priority WHEN 'high' THEN 0
                                 WHEN 'medium' THEN 1 ELSE 2 END ASC,
                 t.id DESC
        LIMIT ?
        """,
        (user_id, today.isoformat(), limit),
    ).fetchall()
    return _rows_to_dicts(rows)


def recent_tasks(user_id: int, limit: int = 6) -> list[dict]:
    rows = get_db().execute(
        _TASK_SELECT
        + " WHERE t.user_id = ? ORDER BY t.updated_at DESC, t.id DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    return _rows_to_dicts(rows)


def _all_task_rows(user_id: int) -> list[dict]:
    rows = get_db().execute(
        _TASK_SELECT + " WHERE t.user_id = ? ORDER BY t.updated_at DESC, t.id DESC",
        (user_id,),
    ).fetchall()
    return _rows_to_dicts(rows)


def report_stats(user_id: int, today: date | None = None) -> dict:
    today = today or date.today()
    rows = _all_task_rows(user_id)
    by_status = {status: 0 for status in STATUSES}
    by_priority = {priority: 0 for priority in PRIORITIES}
    by_project: dict[str, dict] = {}
    completed = 0
    completed_with_due = 0
    on_time = 0
    completion_days: list[float] = []
    overdue = 0
    due_week = 0
    week_end = today + timedelta(days=7)

    for task in rows:
        status = task["status"]
        priority = task["priority"]
        by_status[status] = by_status.get(status, 0) + 1
        by_priority[priority] = by_priority.get(priority, 0) + 1

        project_name = task.get("project_name") or "No project"
        bucket = by_project.setdefault(
            project_name,
            {
                "name": project_name,
                "color": task.get("project_color") or "#64748b",
                "total": 0,
                "completed": 0,
                "open": 0,
            },
        )
        bucket["total"] += 1
        if status == "completed":
            bucket["completed"] += 1
        else:
            bucket["open"] += 1

        if status == "completed":
            completed += 1
            finished = local_date(task.get("completed_at"))
            created = local_date(task.get("created_at"))
            if finished is not None and created is not None:
                completion_days.append((finished - created).days)
            due = date.fromisoformat(task["due_date"]) if task.get("due_date") else None
            if due is not None:
                completed_with_due += 1
                if finished is not None and finished <= due:
                    on_time += 1
        else:
            due = date.fromisoformat(task["due_date"]) if task.get("due_date") else None
            if due is not None:
                if due < today:
                    overdue += 1
                elif today <= due <= week_end:
                    due_week += 1

    total = len(rows)
    completion_rate = round(completed * 100 / total, 1) if total else 0.0
    on_time_rate = (
        round(on_time * 100 / completed_with_due, 1)
        if completed_with_due else 0.0
    )
    average_days = (
        round(sum(completion_days) / len(completion_days), 1)
        if completion_days else 0.0
    )

    weekly = _weekly_completions(rows, today)

    return {
        "total": total,
        "completed": completed,
        "open": total - completed,
        "overdue": overdue,
        "due_week": due_week,
        "completion_rate": completion_rate,
        "on_time_rate": on_time_rate,
        "on_time_completed": on_time,
        "completed_with_due": completed_with_due,
        "average_days": average_days,
        "by_status": by_status,
        "by_priority": by_priority,
        "by_project": sorted(
            by_project.values(), key=lambda item: (-item["total"], item["name"])
        ),
        "weekly": weekly,
        "today": today,
    }


def _weekly_completions(rows: list[dict], today: date, weeks: int = 8) -> list[dict]:
    current_start = week_start(today)
    buckets = []
    for index in range(weeks - 1, -1, -1):
        start = current_start - timedelta(days=7 * index)
        buckets.append(
            {
                "start": start,
                "label": start.strftime("%d %b"),
                "count": 0,
            }
        )
    lookup = {bucket["start"]: bucket for bucket in buckets}
    earliest = buckets[0]["start"] if buckets else current_start
    for task in rows:
        if task["status"] != "completed":
            continue
        finished = local_date(task.get("completed_at"))
        if finished is None or finished < earliest or finished > today:
            continue
        bucket_start = week_start(finished)
        if bucket_start in lookup:
            lookup[bucket_start]["count"] += 1
    return [
        {"label": bucket["label"], "count": bucket["count"]}
        for bucket in buckets
    ]

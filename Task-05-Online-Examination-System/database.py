"""SQLite persistence layer for the Auspify Online Examination System.

All SQL lives in this module.  Flask routes never construct SQL.

Integrity guarantees:

1. Every connection enables foreign keys, so an attempt cannot reference a
   missing exam or student, and exam history cannot be silently destroyed.
2. All writes use ``BEGIN IMMEDIATE`` so state transitions (start, autosave,
   submit, publish, delete) cannot interleave with another writer.
3. A student has exactly one attempt per examination, enforced by a unique
   index as well as the application check.
4. Exam content and questions are locked once any attempt exists.  Attempt
   scores therefore stay reproducible.
5. Correctness is computed only when an attempt is finalised.  The
   attempt-taking query never selects ``correct_option``.
"""

from __future__ import annotations

import math
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from flask import current_app, g

ROLES = ("student", "admin")
EXAM_STATUSES = ("draft", "published", "closed")
ATTEMPT_STATUSES = ("in_progress", "submitted")
SUBMISSION_TYPES = ("manual", "auto")
OPTION_LETTERS = ("A", "B", "C", "D")
SUBMISSION_GRACE_SECONDS = 10
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DATETIME_INPUT_FORMAT = "%Y-%m-%dT%H:%M"
UTC_GLOB = "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9] [0-9][0-9]:[0-9][0-9]:[0-9][0-9]'"


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL,
    email         TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'student'
                  CHECK (role IN ('student', 'admin')),
    created_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at    TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(full_name)) BETWEEN 2 AND 100),
    CHECK (length(trim(email)) BETWEEN 3 AND 120),
    CHECK (length(password_hash) BETWEEN 20 AND 512)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique
    ON users (email COLLATE NOCASE);
CREATE INDEX IF NOT EXISTS idx_users_role ON users (role);

CREATE TABLE IF NOT EXISTS exams (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    title             TEXT NOT NULL,
    description       TEXT NOT NULL DEFAULT '',
    duration_minutes  INTEGER NOT NULL,
    pass_mark_percent INTEGER NOT NULL,
    status            TEXT NOT NULL DEFAULT 'draft'
                      CHECK (status IN ('draft', 'published', 'closed')),
    available_from    TEXT,
    available_until   TEXT,
    created_by        INTEGER NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    published_at      TEXT,
    closed_at         TEXT,
    created_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at        TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(title)) BETWEEN 3 AND 120),
    CHECK (length(description) <= 2000),
    CHECK (duration_minutes BETWEEN 1 AND 480),
    CHECK (pass_mark_percent BETWEEN 1 AND 100),
    CHECK (
        (available_from IS NULL AND available_until IS NULL)
        OR (
            available_from IS NOT NULL
            AND available_until IS NOT NULL
            AND available_from GLOB {UTC_GLOB}
            AND available_until GLOB {UTC_GLOB}
            AND available_until > available_from
        )
    ),
    CHECK (published_at IS NULL OR published_at GLOB {UTC_GLOB}),
    CHECK (closed_at IS NULL OR closed_at GLOB {UTC_GLOB}),
    CHECK (
        (status = 'draft' AND published_at IS NULL AND closed_at IS NULL)
        OR (status = 'published'
            AND published_at IS NOT NULL AND closed_at IS NULL)
        OR (status = 'closed'
            AND published_at IS NOT NULL AND closed_at IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_exams_status_window
    ON exams (status, available_from, available_until);
CREATE INDEX IF NOT EXISTS idx_exams_created_by ON exams (created_by);
CREATE INDEX IF NOT EXISTS idx_exams_title ON exams (title COLLATE NOCASE);

CREATE TABLE IF NOT EXISTS questions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id        INTEGER NOT NULL REFERENCES exams (id) ON DELETE RESTRICT,
    question_text  TEXT NOT NULL,
    option_a       TEXT NOT NULL,
    option_b       TEXT NOT NULL,
    option_c       TEXT NOT NULL,
    option_d       TEXT NOT NULL,
    correct_option TEXT NOT NULL CHECK (correct_option IN ('A', 'B', 'C', 'D')),
    marks          INTEGER NOT NULL DEFAULT 1 CHECK (marks BETWEEN 1 AND 100),
    position       INTEGER NOT NULL CHECK (position BETWEEN 1 AND 999),
    created_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(trim(question_text)) BETWEEN 5 AND 1000),
    CHECK (length(trim(option_a)) BETWEEN 1 AND 300),
    CHECK (length(trim(option_b)) BETWEEN 1 AND 300),
    CHECK (length(trim(option_c)) BETWEEN 1 AND 300),
    CHECK (length(trim(option_d)) BETWEEN 1 AND 300),
    CHECK (lower(trim(option_a)) <> lower(trim(option_b))),
    CHECK (lower(trim(option_a)) <> lower(trim(option_c))),
    CHECK (lower(trim(option_a)) <> lower(trim(option_d))),
    CHECK (lower(trim(option_b)) <> lower(trim(option_c))),
    CHECK (lower(trim(option_b)) <> lower(trim(option_d))),
    CHECK (lower(trim(option_c)) <> lower(trim(option_d)))
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_questions_exam_position
    ON questions (exam_id, position);
CREATE INDEX IF NOT EXISTS idx_questions_exam ON questions (exam_id);

CREATE TABLE IF NOT EXISTS attempts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id         INTEGER NOT NULL REFERENCES exams (id) ON DELETE RESTRICT,
    user_id         INTEGER NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    started_at      TEXT NOT NULL,
    expires_at      TEXT NOT NULL,
    submitted_at    TEXT,
    status          TEXT NOT NULL DEFAULT 'in_progress'
                    CHECK (status IN ('in_progress', 'submitted')),
    submission_type TEXT CHECK (submission_type IN ('manual', 'auto')),
    score           INTEGER NOT NULL DEFAULT 0 CHECK (score >= 0),
    total_marks     INTEGER NOT NULL DEFAULT 0 CHECK (total_marks >= 0),
    total_questions INTEGER NOT NULL DEFAULT 0 CHECK (total_questions >= 0),
    correct_count   INTEGER NOT NULL DEFAULT 0 CHECK (correct_count >= 0),
    percentage      REAL NOT NULL DEFAULT 0
                    CHECK (percentage BETWEEN 0 AND 100),
    passed          INTEGER CHECK (passed IN (0, 1)),
    created_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (started_at GLOB {UTC_GLOB}),
    CHECK (expires_at GLOB {UTC_GLOB}),
    CHECK (submitted_at IS NULL OR submitted_at GLOB {UTC_GLOB}),
    CHECK (expires_at > started_at),
    CHECK (score <= total_marks),
    CHECK (correct_count <= total_questions),
    CHECK (
        (status = 'in_progress'
            AND submitted_at IS NULL
            AND submission_type IS NULL
            AND passed IS NULL)
        OR (status = 'submitted'
            AND submitted_at IS NOT NULL
            AND submission_type IS NOT NULL
            AND passed IS NOT NULL
            AND total_marks > 0)
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_attempts_user_exam_unique
    ON attempts (user_id, exam_id);
CREATE INDEX IF NOT EXISTS idx_attempts_user_submitted
    ON attempts (user_id, submitted_at);
CREATE INDEX IF NOT EXISTS idx_attempts_exam_status
    ON attempts (exam_id, status);
CREATE INDEX IF NOT EXISTS idx_attempts_status_expiry
    ON attempts (status, expires_at);
CREATE INDEX IF NOT EXISTS idx_attempts_status_submitted
    ON attempts (status, submitted_at);
CREATE INDEX IF NOT EXISTS idx_attempts_passed_submitted
    ON attempts (passed, submitted_at);

CREATE TABLE IF NOT EXISTS attempt_answers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id      INTEGER NOT NULL REFERENCES attempts (id) ON DELETE CASCADE,
    question_id     INTEGER NOT NULL REFERENCES questions (id) ON DELETE RESTRICT,
    selected_option TEXT NOT NULL CHECK (selected_option IN ('A', 'B', 'C', 'D')),
    is_correct      INTEGER CHECK (is_correct IN (0, 1)),
    awarded_marks   INTEGER CHECK (awarded_marks >= 0),
    answered_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (attempt_id, question_id),
    CHECK (
        (is_correct IS NULL AND awarded_marks IS NULL)
        OR (is_correct IS NOT NULL AND awarded_marks IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_attempt_answers_attempt
    ON attempt_answers (attempt_id);
CREATE INDEX IF NOT EXISTS idx_attempt_answers_question
    ON attempt_answers (question_id);
"""


# ---------------------------------------------------------------------------
# Date/time helpers
# ---------------------------------------------------------------------------

def utc_now() -> datetime:
    """Return the current UTC time without microseconds.

    Tests monkeypatch this function to control the clock.
    """
    return datetime.now(timezone.utc).replace(microsecond=0, tzinfo=None)


def format_utc(value: datetime) -> str:
    return value.strftime(DATETIME_FORMAT)


def parse_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.strptime(str(value), DATETIME_FORMAT)
    except (TypeError, ValueError):
        return None


def local_input_to_utc(value: str | None) -> str | None:
    """Convert a ``datetime-local`` value in server-local time to UTC text."""
    text = (value or "").strip()
    if not text:
        return None
    try:
        naive = datetime.strptime(text, DATETIME_INPUT_FORMAT)
    except ValueError:
        return None
    local_aware = naive.astimezone()
    return local_aware.astimezone(timezone.utc).strftime(DATETIME_FORMAT)


def utc_to_local_input(value: str | None) -> str:
    """Convert stored UTC text into a ``datetime-local`` value."""
    parsed = parse_utc(value)
    if parsed is None:
        return ""
    local_aware = parsed.replace(tzinfo=timezone.utc).astimezone()
    return local_aware.strftime(DATETIME_INPUT_FORMAT)


def format_local_datetime(value: str | None, include_time: bool = True) -> str:
    parsed = parse_utc(value)
    if parsed is None:
        return "—"
    local_aware = parsed.replace(tzinfo=timezone.utc).astimezone()
    if include_time:
        return local_aware.strftime("%d %b %Y, %H:%M")
    return local_aware.strftime("%d %b %Y")


def decimal_percentage(score: int, total: int) -> float:
    """Round a score to one decimal place, half-up, without float drift."""
    if not total:
        return 0.0
    value = (Decimal(int(score)) * Decimal(100) / Decimal(int(total))).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )
    return float(value)


def is_passed(score: int, total: int, pass_mark_percent: int) -> bool:
    """Exact pass test; never use the rounded display percentage."""
    return int(score) * 100 >= int(pass_mark_percent) * int(total)


# ---------------------------------------------------------------------------
# Domain exceptions
# ---------------------------------------------------------------------------

class ExamSystemError(Exception):
    """Base class for expected application errors."""


class RecordNotFoundError(ExamSystemError):
    """A requested record does not exist or is not visible to this user."""


class DuplicateRecordError(ExamSystemError):
    """A unique field is already in use."""

    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.field = field


class BusinessRuleError(ExamSystemError):
    """An operation would violate an examination rule."""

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
    """Create the schema if needed.  Never inserts demo data."""
    get_db().executescript(SCHEMA)


def reset_database() -> None:
    """Drop and recreate all application tables.

    Used only by ``seed_demo.py --reset``.  Attempt answers are dropped
    before attempts, and child tables before parents, to satisfy foreign keys.
    """
    db = get_db()
    db.executescript(
        """
        DROP TABLE IF EXISTS attempt_answers;
        DROP TABLE IF EXISTS attempts;
        DROP TABLE IF EXISTS questions;
        DROP TABLE IF EXISTS exams;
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


def _like_pattern(value: str | None) -> str:
    text = (value or "").strip()
    text = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{text}%"


def _clean_optional(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _question_ids_for_exam(db: sqlite3.Connection, exam_id: int) -> set[int]:
    return {
        int(row["id"])
        for row in db.execute(
            "SELECT id FROM questions WHERE exam_id = ?", (exam_id,)
        ).fetchall()
    }


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def get_user_by_id(user_id: int) -> dict | None:
    """Return a safe user record (never includes the password hash)."""
    row = get_db().execute(
        """
        SELECT id, full_name, email, role, created_at, updated_at
        FROM users WHERE id = ?
        """,
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def get_user_by_email(email: str) -> dict | None:
    """Return credentials for login; callers must not render this dict."""
    row = get_db().execute(
        """
        SELECT id, full_name, email, password_hash, role, created_at, updated_at
        FROM users WHERE email = ? COLLATE NOCASE
        """,
        ((email or "").strip().lower(),),
    ).fetchone()
    return dict(row) if row else None


def create_user(
    full_name: str,
    email: str,
    password_hash: str,
    role: str = "student",
    created_at: str | None = None,
) -> int:
    if role not in ROLES:
        raise BusinessRuleError("Select a valid role.", field="role")
    full_name = " ".join((full_name or "").split())
    email = (email or "").strip().lower()
    try:
        with transaction() as db:
            existing = db.execute(
                "SELECT id FROM users WHERE email = ? COLLATE NOCASE", (email,)
            ).fetchone()
            if existing:
                raise DuplicateRecordError(
                    "An account with this email address already exists.",
                    field="email",
                )
            cursor = db.execute(
                """
                INSERT INTO users (full_name, email, password_hash, role,
                                   created_at, updated_at)
                VALUES (?, ?, ?, ?, COALESCE(?, CURRENT_TIMESTAMP),
                        COALESCE(?, CURRENT_TIMESTAMP))
                """,
                (full_name, email, password_hash, role, created_at, created_at),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise DuplicateRecordError(
            "An account with this email address already exists.",
            field="email",
        ) from exc


def count_students() -> int:
    row = get_db().execute(
        "SELECT COUNT(*) AS count FROM users WHERE role = 'student'"
    ).fetchone()
    return int(row["count"])


# ---------------------------------------------------------------------------
# Exams
# ---------------------------------------------------------------------------

EXAM_SORT_SQL = {
    "created": ("e.created_at", "e.id"),
    "title": ("e.title COLLATE NOCASE", "e.id"),
    "duration": ("e.duration_minutes", "e.id"),
    "questions": ("question_count", "e.id"),
    "attempts": ("attempt_count", "e.id"),
    "status": (
        "CASE e.status WHEN 'published' THEN 0 WHEN 'draft' THEN 1 ELSE 2 END",
        "e.id",
    ),
}

STUDENT_EXAM_SORT_SQL = {
    "newest": ("e.created_at", "e.id"),
    "title": ("e.title COLLATE NOCASE", "e.id"),
    "duration": ("e.duration_minutes", "e.id"),
    "questions": ("question_count", "e.id"),
}


def _exam_filters(filters: dict | None, student_view: bool = False) -> tuple[list[str], list]:
    filters = filters or {}
    clauses: list[str] = []
    params: list = []
    if student_view:
        clauses.append("e.status = 'published'")
    else:
        status = filters.get("status")
        if status in EXAM_STATUSES:
            clauses.append("e.status = ?")
            params.append(status)
    q = (filters.get("q") or "").strip()
    if q:
        pattern = _like_pattern(q)
        clauses.append(
            "(e.title LIKE ? ESCAPE '\\' OR e.description LIKE ? ESCAPE '\\')"
        )
        params.extend([pattern, pattern])
    return clauses, params


def _where_sql(clauses: list[str]) -> str:
    return f" WHERE {' AND '.join(clauses)}" if clauses else ""


def create_exam(data: dict, created_by: int, created_at: str | None = None) -> int:
    title = " ".join((data.get("title") or "").split())
    description = (data.get("description") or "").strip()
    try:
        with transaction() as db:
            creator = db.execute(
                "SELECT id FROM users WHERE id = ? AND role = 'admin'",
                (created_by,),
            ).fetchone()
            if creator is None:
                raise BusinessRuleError(
                    "Only an administrator can create an examination.",
                    field="_form",
                )
            cursor = db.execute(
                """
                INSERT INTO exams (
                    title, description, duration_minutes, pass_mark_percent,
                    status, available_from, available_until, created_by,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'draft', ?, ?, ?,
                          COALESCE(?, CURRENT_TIMESTAMP),
                          COALESCE(?, CURRENT_TIMESTAMP))
                """,
                (
                    title,
                    description,
                    int(data["duration_minutes"]),
                    int(data["pass_mark_percent"]),
                    _clean_optional(data.get("available_from")),
                    _clean_optional(data.get("available_until")),
                    created_by,
                    created_at,
                    created_at,
                ),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise BusinessRuleError(
            "The examination details violate a database rule.", field="_form"
        ) from exc


def get_exam_by_title(title: str) -> dict | None:
    row = get_db().execute(
        "SELECT * FROM exams WHERE title = ? COLLATE NOCASE",
        ((title or "").strip(),),
    ).fetchone()
    return dict(row) if row else None


def get_exam(exam_id: int) -> dict | None:
    row = get_db().execute(
        """
        SELECT e.*, u.full_name AS creator_name,
               (SELECT COUNT(*) FROM questions q
                WHERE q.exam_id = e.id) AS question_count,
               (SELECT COALESCE(SUM(q.marks), 0) FROM questions q
                WHERE q.exam_id = e.id) AS total_marks,
               (SELECT COUNT(*) FROM attempts a
                WHERE a.exam_id = e.id) AS attempt_count,
               (SELECT COUNT(*) FROM attempts a
                WHERE a.exam_id = e.id
                  AND a.status = 'submitted') AS submitted_count
        FROM exams e
        JOIN users u ON u.id = e.created_by
        WHERE e.id = ?
        """,
        (exam_id,),
    ).fetchone()
    return dict(row) if row else None


def _exam_attempt_count(db: sqlite3.Connection, exam_id: int) -> int:
    row = db.execute(
        "SELECT COUNT(*) AS count FROM attempts WHERE exam_id = ?", (exam_id,)
    ).fetchone()
    return int(row["count"])


def _exam_question_count(db: sqlite3.Connection, exam_id: int) -> int:
    row = db.execute(
        "SELECT COUNT(*) AS count FROM questions WHERE exam_id = ?", (exam_id,)
    ).fetchone()
    return int(row["count"])


def _ensure_exam_editable(db: sqlite3.Connection, exam_id: int) -> dict:
    exam = db.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
    if exam is None:
        raise RecordNotFoundError("Examination not found.")
    exam_dict = dict(exam)
    if exam_dict["status"] == "closed":
        raise BusinessRuleError(
            "Closed examinations cannot be changed.", field="_form"
        )
    if _exam_attempt_count(db, exam_id) > 0:
        raise BusinessRuleError(
            "This examination cannot be edited because at least one student "
            "has started it.",
            field="_form",
        )
    return exam_dict


def update_exam(exam_id: int, data: dict) -> None:
    title = " ".join((data.get("title") or "").split())
    description = (data.get("description") or "").strip()
    try:
        with transaction() as db:
            _ensure_exam_editable(db, exam_id)
            db.execute(
                """
                UPDATE exams
                SET title = ?, description = ?, duration_minutes = ?,
                    pass_mark_percent = ?, available_from = ?,
                    available_until = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    title,
                    description,
                    int(data["duration_minutes"]),
                    int(data["pass_mark_percent"]),
                    _clean_optional(data.get("available_from")),
                    _clean_optional(data.get("available_until")),
                    exam_id,
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise BusinessRuleError(
            "The examination details violate a database rule.", field="_form"
        ) from exc


def publish_exam(exam_id: int, now: datetime | None = None) -> None:
    now = now or utc_now()
    now_text = format_utc(now)
    with transaction() as db:
        exam = db.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if exam is None:
            raise RecordNotFoundError("Examination not found.")
        exam = dict(exam)
        if exam["status"] != "draft":
            raise BusinessRuleError(
                "Only draft examinations can be published.", field="_form"
            )
        if _exam_question_count(db, exam_id) == 0:
            raise BusinessRuleError(
                "Add at least one question before publishing this examination.",
                field="_form",
            )
        if exam["available_until"] and exam["available_until"] <= now_text:
            raise BusinessRuleError(
                "This examination cannot be published because its end date "
                "and time has already passed.",
                field="_form",
            )
        db.execute(
            """
            UPDATE exams
            SET status = 'published', published_at = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (now_text, exam_id),
        )


def close_exam(exam_id: int, now: datetime | None = None) -> None:
    now = now or utc_now()
    now_text = format_utc(now)
    with transaction() as db:
        exam = db.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if exam is None:
            raise RecordNotFoundError("Examination not found.")
        if exam["status"] != "published":
            raise BusinessRuleError(
                "Only published examinations can be closed.", field="_form"
            )
        db.execute(
            """
            UPDATE exams
            SET status = 'closed', closed_at = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (now_text, exam_id),
        )


def delete_exam(exam_id: int) -> None:
    with transaction() as db:
        exam = db.execute("SELECT id FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if exam is None:
            raise RecordNotFoundError("Examination not found.")
        if _exam_attempt_count(db, exam_id) > 0:
            raise BusinessRuleError(
                "This examination has attempts and cannot be deleted.",
                field="_form",
            )
        # Delete questions explicitly; the questions -> attempts/answers
        # foreign keys are the final guard if an attempt raced in.
        db.execute("DELETE FROM questions WHERE exam_id = ?", (exam_id,))
        db.execute("DELETE FROM exams WHERE id = ?", (exam_id,))


def list_exams(
    filters: dict | None, page: int = 1, per_page: int = 15
) -> tuple[list[dict], int]:
    filters = filters or {}
    clauses, params = _exam_filters(filters)
    where = _where_sql(clauses)
    db = get_db()
    total = int(
        db.execute(
            f"SELECT COUNT(*) AS count FROM exams e{where}", tuple(params)
        ).fetchone()["count"]
    )

    sort_key = filters.get("sort", "created")
    sort_parts = EXAM_SORT_SQL.get(sort_key, EXAM_SORT_SQL["created"])
    direction = "DESC" if filters.get("order") == "desc" else "ASC"
    order_sql = ", ".join(f"{part} {direction}" for part in sort_parts)
    per_page = max(1, min(int(per_page), 100))
    total_pages = max(1, math.ceil(total / per_page)) if total else 1
    page = min(max(1, int(page)), total_pages)
    offset = (page - 1) * per_page

    rows = db.execute(
        f"""
        SELECT e.*, u.full_name AS creator_name,
               (SELECT COUNT(*) FROM questions q
                WHERE q.exam_id = e.id) AS question_count,
               (SELECT COALESCE(SUM(q.marks), 0) FROM questions q
                WHERE q.exam_id = e.id) AS total_marks,
               (SELECT COUNT(*) FROM attempts a
                WHERE a.exam_id = e.id) AS attempt_count,
               (SELECT COUNT(*) FROM attempts a
                WHERE a.exam_id = e.id AND a.status = 'submitted')
                   AS submitted_count
        FROM exams e
        JOIN users u ON u.id = e.created_by
        {where}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        tuple(params + [per_page, offset]),
    ).fetchall()
    return _rows_to_dicts(rows), total


def list_published_exams(
    user_id: int,
    filters: dict | None,
    page: int = 1,
    per_page: int = 9,
) -> tuple[list[dict], int]:
    filters = filters or {}
    clauses, params = _exam_filters(filters, student_view=True)
    where = _where_sql(clauses)
    db = get_db()
    total = int(
        db.execute(
            f"SELECT COUNT(*) AS count FROM exams e{where}", tuple(params)
        ).fetchone()["count"]
    )

    sort_key = filters.get("sort", "newest")
    sort_parts = STUDENT_EXAM_SORT_SQL.get(
        sort_key, STUDENT_EXAM_SORT_SQL["newest"]
    )
    direction = "DESC" if filters.get("order") == "desc" else "ASC"
    order_sql = ", ".join(f"{part} {direction}" for part in sort_parts)
    per_page = max(1, min(int(per_page), 100))
    total_pages = max(1, math.ceil(total / per_page)) if total else 1
    page = min(max(1, int(page)), total_pages)
    offset = (page - 1) * per_page

    rows = db.execute(
        f"""
        SELECT e.*,
               (SELECT COUNT(*) FROM questions q
                WHERE q.exam_id = e.id) AS question_count,
               (SELECT COALESCE(SUM(q.marks), 0) FROM questions q
                WHERE q.exam_id = e.id) AS total_marks,
               a.id AS attempt_id,
               a.status AS attempt_status,
               a.percentage AS attempt_percentage,
               a.passed AS attempt_passed,
               a.submitted_at AS attempt_submitted_at
        FROM exams e
        LEFT JOIN attempts a
               ON a.exam_id = e.id AND a.user_id = ?
        {where}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        tuple([user_id] + params + [per_page, offset]),
    ).fetchall()
    return _rows_to_dicts(rows), total


def count_available_exams(now: datetime | None = None) -> int:
    now_text = format_utc(now or utc_now())
    row = get_db().execute(
        """
        SELECT COUNT(*) AS count FROM exams
        WHERE status = 'published'
          AND (available_from IS NULL
               OR (available_from <= ? AND available_until > ?))
        """,
        (now_text, now_text),
    ).fetchone()
    return int(row["count"])


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------

def get_question(question_id: int, exam_id: int | None = None) -> dict | None:
    db = get_db()
    if exam_id is None:
        row = db.execute(
            "SELECT * FROM questions WHERE id = ?", (question_id,)
        ).fetchone()
    else:
        row = db.execute(
            "SELECT * FROM questions WHERE id = ? AND exam_id = ?",
            (question_id, exam_id),
        ).fetchone()
    return dict(row) if row else None


def list_questions(exam_id: int) -> list[dict]:
    rows = get_db().execute(
        "SELECT * FROM questions WHERE exam_id = ? ORDER BY position, id",
        (exam_id,),
    ).fetchall()
    return _rows_to_dicts(rows)


def list_questions_for_attempt(attempt_id: int, exam_id: int) -> list[dict]:
    """Question data safe to send to a student during an attempt.

    ``correct_option`` is deliberately not selected.
    """
    rows = get_db().execute(
        """
        SELECT q.id, q.question_text, q.option_a, q.option_b, q.option_c,
               q.option_d, q.marks, q.position, aa.selected_option
        FROM questions q
        LEFT JOIN attempt_answers aa
               ON aa.question_id = q.id AND aa.attempt_id = ?
        WHERE q.exam_id = ?
        ORDER BY q.position, q.id
        """,
        (attempt_id, exam_id),
    ).fetchall()
    return _rows_to_dicts(rows)


def get_attempt_review_rows(attempt_id: int, exam_id: int) -> list[dict]:
    rows = get_db().execute(
        """
        SELECT q.id, q.question_text, q.option_a, q.option_b, q.option_c,
               q.option_d, q.correct_option, q.marks, q.position,
               aa.selected_option, aa.is_correct, aa.awarded_marks
        FROM questions q
        LEFT JOIN attempt_answers aa
               ON aa.question_id = q.id AND aa.attempt_id = ?
        WHERE q.exam_id = ?
        ORDER BY q.position, q.id
        """,
        (attempt_id, exam_id),
    ).fetchall()
    return _rows_to_dicts(rows)


def _next_position(db: sqlite3.Connection, exam_id: int) -> int:
    row = db.execute(
        "SELECT COALESCE(MAX(position), 0) + 1 AS next FROM questions WHERE exam_id = ?",
        (exam_id,),
    ).fetchone()
    return int(row["next"])


def create_question(exam_id: int, data: dict) -> int:
    try:
        with transaction() as db:
            _ensure_exam_editable(db, exam_id)
            position = int(data.get("position") or 0)
            if position < 1:
                position = _next_position(db, exam_id)
            cursor = db.execute(
                """
                INSERT INTO questions (
                    exam_id, question_text, option_a, option_b, option_c,
                    option_d, correct_option, marks, position
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    exam_id,
                    data["question_text"],
                    data["option_a"],
                    data["option_b"],
                    data["option_c"],
                    data["option_d"],
                    data["correct_option"],
                    int(data["marks"]),
                    position,
                ),
            )
            db.execute(
                "UPDATE exams SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (exam_id,),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        if "questions.exam_id, questions.position" in str(exc):
            raise DuplicateRecordError(
                "Another question already uses this position.",
                field="position",
            ) from exc
        raise BusinessRuleError(
            "The question details violate a database rule.", field="_form"
        ) from exc


def update_question(question_id: int, exam_id: int, data: dict) -> None:
    try:
        with transaction() as db:
            _ensure_exam_editable(db, exam_id)
            existing = db.execute(
                "SELECT id FROM questions WHERE id = ? AND exam_id = ?",
                (question_id, exam_id),
            ).fetchone()
            if existing is None:
                raise RecordNotFoundError("Question not found.")
            db.execute(
                """
                UPDATE questions
                SET question_text = ?, option_a = ?, option_b = ?, option_c = ?,
                    option_d = ?, correct_option = ?, marks = ?, position = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND exam_id = ?
                """,
                (
                    data["question_text"],
                    data["option_a"],
                    data["option_b"],
                    data["option_c"],
                    data["option_d"],
                    data["correct_option"],
                    int(data["marks"]),
                    int(data["position"]),
                    question_id,
                    exam_id,
                ),
            )
            db.execute(
                "UPDATE exams SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (exam_id,),
            )
    except sqlite3.IntegrityError as exc:
        if "questions.exam_id, questions.position" in str(exc):
            raise DuplicateRecordError(
                "Another question already uses this position.",
                field="position",
            ) from exc
        raise BusinessRuleError(
            "The question details violate a database rule.", field="_form"
        ) from exc


def delete_question(question_id: int, exam_id: int) -> None:
    with transaction() as db:
        exam = _ensure_exam_editable(db, exam_id)
        existing = db.execute(
            "SELECT id FROM questions WHERE id = ? AND exam_id = ?",
            (question_id, exam_id),
        ).fetchone()
        if existing is None:
            raise RecordNotFoundError("Question not found.")
        if exam["status"] == "published" and _exam_question_count(db, exam_id) <= 1:
            raise BusinessRuleError(
                "A published examination must keep at least one question.",
                field="_form",
            )
        db.execute(
            "DELETE FROM questions WHERE id = ? AND exam_id = ?",
            (question_id, exam_id),
        )
        db.execute(
            "UPDATE exams SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (exam_id,),
        )


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def score_answers(questions: list[dict], answers: dict[int, str] | None) -> dict:
    """Mark answers against questions, without touching the database.

    ``questions`` must include ``id``, ``correct_option`` and ``marks``.
    ``answers`` maps question id -> option letter.  Missing/invalid values
    count as unanswered.
    """
    answers = answers or {}
    rows: list[dict] = []
    score = 0
    correct_count = 0
    total_marks = 0
    for question in questions:
        question_id = int(question["id"])
        marks = int(question["marks"])
        total_marks += marks
        selected = answers.get(question_id)
        if isinstance(selected, str):
            selected = selected.strip().upper()
        if selected not in OPTION_LETTERS:
            selected = None
        is_correct = 1 if selected == question["correct_option"] else 0
        awarded = marks if is_correct else 0
        score += awarded
        correct_count += is_correct
        rows.append(
            {
                "question_id": question_id,
                "selected_option": selected,
                "is_correct": is_correct,
                "awarded_marks": awarded,
            }
        )
    return {
        "rows": rows,
        "score": score,
        "total_marks": total_marks,
        "total_questions": len(questions),
        "correct_count": correct_count,
        "percentage": decimal_percentage(score, total_marks),
    }


# ---------------------------------------------------------------------------
# Attempts
# ---------------------------------------------------------------------------

def get_attempt(attempt_id: int) -> dict | None:
    row = get_db().execute(
        """
        SELECT a.*, e.title AS exam_title, e.description AS exam_description,
               e.pass_mark_percent, e.duration_minutes, e.status AS exam_status,
               u.full_name AS student_name, u.email AS student_email
        FROM attempts a
        JOIN exams e ON e.id = a.exam_id
        JOIN users u ON u.id = a.user_id
        WHERE a.id = ?
        """,
        (attempt_id,),
    ).fetchone()
    return dict(row) if row else None


def get_user_attempt(exam_id: int, user_id: int) -> dict | None:
    row = get_db().execute(
        """
        SELECT a.*, e.title AS exam_title, e.pass_mark_percent,
               e.duration_minutes, e.status AS exam_status
        FROM attempts a
        JOIN exams e ON e.id = a.exam_id
        WHERE a.exam_id = ? AND a.user_id = ?
        """,
        (exam_id, user_id),
    ).fetchone()
    return dict(row) if row else None


def start_attempt(
    exam_id: int, user_id: int, now: datetime | None = None
) -> tuple[int, bool]:
    """Create one attempt for a student; return ``(attempt_id, created)``.

    Idempotent: if an attempt already exists it is returned unchanged.
    """
    now = now or utc_now()
    now_text = format_utc(now)
    try:
        with transaction() as db:
            exam = db.execute(
                "SELECT * FROM exams WHERE id = ?", (exam_id,)
            ).fetchone()
            if exam is None:
                raise RecordNotFoundError("Examination not found.")
            exam = dict(exam)
            if exam["status"] != "published":
                raise BusinessRuleError(
                    "This examination is not open for attempts.", field="_form"
                )
            if exam["available_from"] and now_text < exam["available_from"]:
                raise BusinessRuleError(
                    "This examination has not started yet.", field="_form"
                )
            if exam["available_until"] and now_text >= exam["available_until"]:
                raise BusinessRuleError(
                    "This examination is no longer accepting attempts.",
                    field="_form",
                )

            existing = db.execute(
                "SELECT id FROM attempts WHERE exam_id = ? AND user_id = ?",
                (exam_id, user_id),
            ).fetchone()
            if existing:
                return int(existing["id"]), False

            question_row = db.execute(
                """
                SELECT COUNT(*) AS count, COALESCE(SUM(marks), 0) AS total
                FROM questions WHERE exam_id = ?
                """,
                (exam_id,),
            ).fetchone()
            if int(question_row["count"]) == 0:
                raise BusinessRuleError(
                    "This examination has no questions yet.", field="_form"
                )

            expires = now + timedelta(minutes=int(exam["duration_minutes"]))
            if exam["available_until"]:
                until = parse_utc(exam["available_until"])
                if until is not None and until < expires:
                    expires = until
            if expires <= now:
                raise BusinessRuleError(
                    "There is not enough time left to start this examination.",
                    field="_form",
                )

            cursor = db.execute(
                """
                INSERT INTO attempts (
                    exam_id, user_id, started_at, expires_at, status,
                    total_marks, total_questions
                ) VALUES (?, ?, ?, ?, 'in_progress', ?, ?)
                """,
                (
                    exam_id,
                    user_id,
                    now_text,
                    format_utc(expires),
                    int(question_row["total"]),
                    int(question_row["count"]),
                ),
            )
            return int(cursor.lastrowid), True
    except sqlite3.IntegrityError:
        existing = get_user_attempt(exam_id, user_id)
        if existing:
            return int(existing["id"]), False
        raise


def _upsert_answers(
    db: sqlite3.Connection,
    attempt_id: int,
    exam_id: int,
    answers: dict[int, str] | None,
) -> None:
    answers = answers or {}
    valid_ids = _question_ids_for_exam(db, exam_id)
    for question_id, selected in answers.items():
        try:
            question_id = int(question_id)
        except (TypeError, ValueError) as exc:
            raise BusinessRuleError(
                "The submitted answers were invalid.", field="_form"
            ) from exc
        selected = (selected or "").strip().upper()
        if question_id not in valid_ids or selected not in OPTION_LETTERS:
            raise BusinessRuleError(
                "The submitted answers were invalid.", field="_form"
            )
        db.execute(
            """
            INSERT INTO attempt_answers (
                attempt_id, question_id, selected_option, is_correct,
                awarded_marks, answered_at, updated_at
            ) VALUES (?, ?, ?, NULL, NULL,
                      CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            ON CONFLICT (attempt_id, question_id) DO UPDATE SET
                selected_option = excluded.selected_option,
                is_correct = NULL,
                awarded_marks = NULL,
                updated_at = CURRENT_TIMESTAMP
            """,
            (attempt_id, question_id, selected),
        )


def _persisted_answers(db: sqlite3.Connection, attempt_id: int) -> dict[int, str]:
    rows = db.execute(
        "SELECT question_id, selected_option FROM attempt_answers WHERE attempt_id = ?",
        (attempt_id,),
    ).fetchall()
    return {int(row["question_id"]): row["selected_option"] for row in rows}


def save_attempt_answers(
    attempt_id: int,
    user_id: int,
    answers: dict[int, str] | None,
    now: datetime | None = None,
) -> dict:
    """Autosave selected options.  Never computes correctness."""
    now = now or utc_now()
    with transaction() as db:
        attempt = db.execute(
            "SELECT * FROM attempts WHERE id = ? AND user_id = ?",
            (attempt_id, user_id),
        ).fetchone()
        if attempt is None:
            raise RecordNotFoundError("Attempt not found.")
        attempt = dict(attempt)
        if attempt["status"] == "submitted":
            raise BusinessRuleError(
                "This attempt has already been submitted.", field="status"
            )
        expires = parse_utc(attempt["expires_at"])
        if expires is not None and now >= expires:
            raise BusinessRuleError("This attempt has expired.", field="expired")
        _upsert_answers(db, attempt_id, int(attempt["exam_id"]), answers)
        return {"saved_at": format_utc(now)}


def submit_attempt(
    attempt_id: int,
    user_id: int | None = None,
    answers: dict[int, str] | None = None,
    now: datetime | None = None,
    auto: bool = False,
) -> dict:
    """Finalise an attempt and return a small result summary.

    Within the grace period, posted answers are applied.  After the grace
    period (or when ``auto`` is true), posted answers are ignored and only
    persisted autosave answers are scored.
    """
    now = now or utc_now()
    now_text = format_utc(now)
    with transaction() as db:
        row = db.execute(
            """
            SELECT a.*, e.pass_mark_percent
            FROM attempts a
            JOIN exams e ON e.id = a.exam_id
            WHERE a.id = ?
            """,
            (attempt_id,),
        ).fetchone()
        if row is None:
            raise RecordNotFoundError("Attempt not found.")
        row = dict(row)
        if user_id is not None and int(row["user_id"]) != int(user_id):
            raise RecordNotFoundError("Attempt not found.")
        if row["status"] == "submitted":
            return {
                "attempt_id": attempt_id,
                "already_submitted": True,
                "auto": row["submission_type"] == "auto",
                "score": int(row["score"]),
                "total_marks": int(row["total_marks"]),
                "percentage": float(row["percentage"]),
                "passed": bool(row["passed"]),
            }

        expires = parse_utc(row["expires_at"])
        late = expires is not None and now > expires + timedelta(
            seconds=SUBMISSION_GRACE_SECONDS
        )
        use_posted = (not auto) and (not late) and answers is not None
        if use_posted:
            _upsert_answers(db, attempt_id, int(row["exam_id"]), answers)

        questions = _rows_to_dicts(
            db.execute(
                """
                SELECT id, correct_option, marks
                FROM questions WHERE exam_id = ?
                ORDER BY position, id
                """,
                (row["exam_id"],),
            ).fetchall()
        )
        if not questions:
            raise BusinessRuleError("This examination has no questions.")

        result = score_answers(questions, _persisted_answers(db, attempt_id))
        if (
            result["total_marks"] != int(row["total_marks"])
            or result["total_questions"] != int(row["total_questions"])
        ):
            raise BusinessRuleError(
                "Examination content changed during the attempt.",
                field="_form",
            )

        db.executemany(
            """
            UPDATE attempt_answers
            SET is_correct = ?, awarded_marks = ?, updated_at = CURRENT_TIMESTAMP
            WHERE attempt_id = ? AND question_id = ?
            """,
            [
                (
                    answer["is_correct"],
                    answer["awarded_marks"],
                    attempt_id,
                    answer["question_id"],
                )
                for answer in result["rows"]
                if answer["selected_option"] is not None
            ],
        )

        submission_type = "auto" if (auto or late) else "manual"
        if submission_type == "auto":
            submitted_at = row["expires_at"]
        else:
            submitted_at = now_text
        passed = 1 if is_passed(
            result["score"], result["total_marks"], int(row["pass_mark_percent"])
        ) else 0

        db.execute(
            """
            UPDATE attempts
            SET status = 'submitted', submission_type = ?, submitted_at = ?,
                score = ?, total_marks = ?, total_questions = ?,
                correct_count = ?, percentage = ?, passed = ?
            WHERE id = ?
            """,
            (
                submission_type,
                submitted_at,
                result["score"],
                result["total_marks"],
                result["total_questions"],
                result["correct_count"],
                result["percentage"],
                passed,
                attempt_id,
            ),
        )
        return {
            "attempt_id": attempt_id,
            "already_submitted": False,
            "auto": submission_type == "auto",
            "score": result["score"],
            "total_marks": result["total_marks"],
            "percentage": result["percentage"],
            "passed": bool(passed),
        }


def finalize_expired_attempts(
    now: datetime | None = None, user_id: int | None = None
) -> int:
    """Finalise abandoned attempts after the grace period.

    Called from dashboards, histories and reports so no attempt stays
    ``in_progress`` forever without a background scheduler.
    """
    now = now or utc_now()
    cutoff = format_utc(now - timedelta(seconds=SUBMISSION_GRACE_SECONDS))
    db = get_db()
    if user_id is None:
        rows = db.execute(
            """
            SELECT id FROM attempts
            WHERE status = 'in_progress' AND expires_at < ?
            ORDER BY id
            """,
            (cutoff,),
        ).fetchall()
    else:
        rows = db.execute(
            """
            SELECT id FROM attempts
            WHERE status = 'in_progress' AND expires_at < ? AND user_id = ?
            ORDER BY id
            """,
            (cutoff, user_id),
        ).fetchall()
    count = 0
    for row in rows:
        try:
            submit_attempt(int(row["id"]), answers=None, now=now, auto=True)
            count += 1
        except RecordNotFoundError:
            continue
    return count


def get_user_attempts(
    user_id: int, page: int = 1, per_page: int = 10
) -> tuple[list[dict], int]:
    db = get_db()
    total = int(
        db.execute(
            """
            SELECT COUNT(*) AS count FROM attempts
            WHERE user_id = ? AND status = 'submitted'
            """,
            (user_id,),
        ).fetchone()["count"]
    )
    per_page = max(1, min(int(per_page), 100))
    total_pages = max(1, math.ceil(total / per_page)) if total else 1
    page = min(max(1, int(page)), total_pages)
    offset = (page - 1) * per_page
    rows = db.execute(
        """
        SELECT a.*, e.title AS exam_title, e.pass_mark_percent,
               e.duration_minutes
        FROM attempts a
        JOIN exams e ON e.id = a.exam_id
        WHERE a.user_id = ? AND a.status = 'submitted'
        ORDER BY a.submitted_at DESC, a.id DESC
        LIMIT ? OFFSET ?
        """,
        (user_id, per_page, offset),
    ).fetchall()
    return _rows_to_dicts(rows), total


def get_user_attempt_stats(user_id: int) -> dict:
    row = get_db().execute(
        """
        SELECT COUNT(*) AS total_attempts,
               COALESCE(SUM(passed), 0) AS passed_attempts,
               COALESCE(AVG(percentage), 0) AS average_percentage,
               COALESCE(MAX(percentage), 0) AS best_percentage
        FROM attempts
        WHERE user_id = ? AND status = 'submitted'
        """,
        (user_id,),
    ).fetchone()
    return dict(row)


# ---------------------------------------------------------------------------
# Dashboards
# ---------------------------------------------------------------------------

def admin_dashboard_stats(now: datetime | None = None) -> dict:
    now_text = format_utc(now or utc_now())
    row = get_db().execute(
        """
        SELECT
            (SELECT COUNT(*) FROM users WHERE role = 'student')
                AS total_students,
            (SELECT COUNT(*) FROM exams) AS total_exams,
            (SELECT COUNT(*) FROM exams WHERE status = 'published')
                AS published_exams,
            (SELECT COUNT(*) FROM exams
             WHERE status = 'published'
               AND (available_from IS NULL
                    OR (available_from <= ? AND available_until > ?)))
                AS available_exams,
            (SELECT COUNT(*) FROM questions) AS total_questions,
            (SELECT COUNT(*) FROM attempts WHERE status = 'submitted')
                AS submitted_attempts,
            (SELECT COUNT(*) FROM attempts WHERE status = 'in_progress')
                AS in_progress_attempts,
            (SELECT COALESCE(AVG(percentage), 0) FROM attempts
             WHERE status = 'submitted') AS average_percentage,
            (SELECT COALESCE(SUM(passed), 0) FROM attempts
             WHERE status = 'submitted') AS passed_attempts
        """,
        (now_text, now_text),
    ).fetchone()
    stats = dict(row)
    submitted = int(stats["submitted_attempts"])
    stats["pass_rate"] = (
        round(int(stats["passed_attempts"]) * 100 / submitted, 1)
        if submitted
        else 0.0
    )
    return stats


def student_dashboard_stats(user_id: int, now: datetime | None = None) -> dict:
    now_text = format_utc(now or utc_now())
    row = get_db().execute(
        """
        SELECT
            (SELECT COUNT(*) FROM exams
             WHERE status = 'published'
               AND (available_from IS NULL
                    OR (available_from <= ? AND available_until > ?)))
                AS available_exams,
            (SELECT COUNT(*) FROM attempts
             WHERE user_id = ? AND status = 'submitted')
                AS completed_attempts,
            (SELECT COALESCE(SUM(passed), 0) FROM attempts
             WHERE user_id = ? AND status = 'submitted')
                AS passed_attempts,
            (SELECT COALESCE(AVG(percentage), 0) FROM attempts
             WHERE user_id = ? AND status = 'submitted')
                AS average_percentage,
            (SELECT COALESCE(MAX(percentage), 0) FROM attempts
             WHERE user_id = ? AND status = 'submitted')
                AS best_percentage
        """,
        (now_text, now_text, user_id, user_id, user_id, user_id),
    ).fetchone()
    return dict(row)


def recent_attempts(limit: int = 6, user_id: int | None = None) -> list[dict]:
    limit = max(1, min(int(limit), 20))
    db = get_db()
    if user_id is None:
        rows = db.execute(
            """
            SELECT a.id, a.percentage, a.passed, a.submitted_at,
                   a.submission_type, e.title AS exam_title,
                   u.full_name AS student_name, u.email AS student_email
            FROM attempts a
            JOIN exams e ON e.id = a.exam_id
            JOIN users u ON u.id = a.user_id
            WHERE a.status = 'submitted'
            ORDER BY a.submitted_at DESC, a.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    else:
        rows = db.execute(
            """
            SELECT a.id, a.percentage, a.passed, a.submitted_at,
                   a.submission_type, e.title AS exam_title
            FROM attempts a
            JOIN exams e ON e.id = a.exam_id
            WHERE a.user_id = ? AND a.status = 'submitted'
            ORDER BY a.submitted_at DESC, a.id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    return _rows_to_dicts(rows)


def exam_performance(limit: int = 8) -> list[dict]:
    limit = max(1, min(int(limit), 20))
    rows = get_db().execute(
        """
        SELECT e.id, e.title, e.status,
               COUNT(a.id) AS attempt_count,
               COALESCE(SUM(a.status = 'submitted'), 0) AS submitted_count,
               COALESCE(AVG(CASE WHEN a.status = 'submitted'
                                 THEN a.percentage END), 0)
                   AS average_percentage,
               COALESCE(SUM(CASE WHEN a.status = 'submitted' AND a.passed = 1
                                 THEN 1 ELSE 0 END), 0) AS passed_count,
               COALESCE(MAX(CASE WHEN a.status = 'submitted'
                                 THEN a.percentage END), 0)
                   AS highest_percentage,
               COALESCE(MIN(CASE WHEN a.status = 'submitted'
                                 THEN a.percentage END), 0)
                   AS lowest_percentage
        FROM exams e
        LEFT JOIN attempts a ON a.exam_id = e.id
        GROUP BY e.id
        ORDER BY submitted_count DESC, e.title COLLATE NOCASE ASC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    result = _rows_to_dicts(rows)
    for row in result:
        submitted = int(row["submitted_count"])
        row["pass_rate"] = (
            round(int(row["passed_count"]) * 100 / submitted, 1)
            if submitted
            else 0.0
        )
    return result


# ---------------------------------------------------------------------------
# Result reporting
# ---------------------------------------------------------------------------

RESULT_SORT_SQL = {
    "recent": ("a.submitted_at", "a.id"),
    "student": ("u.full_name COLLATE NOCASE", "a.id"),
    "exam": ("e.title COLLATE NOCASE", "a.id"),
    "score": ("a.percentage", "a.id"),
    "status": (
        "CASE a.status WHEN 'submitted' THEN 0 ELSE 1 END",
        "a.id",
    ),
}


def _result_filters(filters: dict | None) -> tuple[list[str], list]:
    filters = filters or {}
    clauses: list[str] = []
    params: list = []
    q = (filters.get("q") or "").strip()
    if q:
        pattern = _like_pattern(q)
        clauses.append(
            "(u.full_name LIKE ? ESCAPE '\\' "
            "OR u.email LIKE ? ESCAPE '\\' "
            "OR e.title LIKE ? ESCAPE '\\')"
        )
        params.extend([pattern, pattern, pattern])
    exam_id = filters.get("exam_id")
    if exam_id:
        clauses.append("a.exam_id = ?")
        params.append(int(exam_id))
    outcome = filters.get("outcome")
    if outcome == "passed":
        clauses.append("a.status = 'submitted' AND a.passed = 1")
    elif outcome == "failed":
        clauses.append("a.status = 'submitted' AND a.passed = 0")
    status = filters.get("status")
    if status in ATTEMPT_STATUSES:
        clauses.append("a.status = ?")
        params.append(status)
    submission_type = filters.get("submission_type")
    if submission_type in SUBMISSION_TYPES:
        clauses.append("a.submission_type = ?")
        params.append(submission_type)
    date_from = filters.get("date_from_utc")
    if date_from:
        clauses.append("a.submitted_at >= ?")
        params.append(date_from)
    date_to = filters.get("date_to_utc")
    if date_to:
        clauses.append("a.submitted_at <= ?")
        params.append(date_to)
    return clauses, params


def list_all_attempts(
    filters: dict | None, page: int = 1, per_page: int = 15
) -> tuple[list[dict], int]:
    filters = filters or {}
    clauses, params = _result_filters(filters)
    where = _where_sql(clauses)
    db = get_db()
    total = int(
        db.execute(
            f"""
            SELECT COUNT(*) AS count
            FROM attempts a
            JOIN exams e ON e.id = a.exam_id
            JOIN users u ON u.id = a.user_id
            {where}
            """,
            tuple(params),
        ).fetchone()["count"]
    )

    sort_key = filters.get("sort", "recent")
    sort_parts = RESULT_SORT_SQL.get(sort_key, RESULT_SORT_SQL["recent"])
    direction = "ASC" if filters.get("order") == "asc" else "DESC"
    order_sql = ", ".join(f"{part} {direction}" for part in sort_parts)
    per_page = max(1, min(int(per_page), 100))
    total_pages = max(1, math.ceil(total / per_page)) if total else 1
    page = min(max(1, int(page)), total_pages)
    offset = (page - 1) * per_page

    rows = db.execute(
        f"""
        SELECT a.*, e.title AS exam_title, e.pass_mark_percent,
               u.full_name AS student_name, u.email AS student_email
        FROM attempts a
        JOIN exams e ON e.id = a.exam_id
        JOIN users u ON u.id = a.user_id
        {where}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        tuple(params + [per_page, offset]),
    ).fetchall()
    return _rows_to_dicts(rows), total


def attempt_summary(filters: dict | None = None) -> dict:
    clauses, params = _result_filters(filters)
    where = _where_sql(clauses)
    row = get_db().execute(
        f"""
        SELECT COUNT(*) AS total_attempts,
               COALESCE(SUM(a.status = 'submitted'), 0) AS submitted_count,
               COALESCE(SUM(a.status = 'in_progress'), 0) AS in_progress_count,
               COALESCE(AVG(CASE WHEN a.status = 'submitted'
                                 THEN a.percentage END), 0)
                   AS average_percentage,
               COALESCE(SUM(CASE WHEN a.status = 'submitted' AND a.passed = 1
                                 THEN 1 ELSE 0 END), 0) AS passed_count,
               COALESCE(MAX(CASE WHEN a.status = 'submitted'
                                 THEN a.percentage END), 0)
                   AS highest_percentage
        FROM attempts a
        JOIN exams e ON e.id = a.exam_id
        JOIN users u ON u.id = a.user_id
        {where}
        """,
        tuple(params),
    ).fetchone()
    summary = dict(row)
    submitted = int(summary["submitted_count"])
    summary["pass_rate"] = (
        round(int(summary["passed_count"]) * 100 / submitted, 1)
        if submitted
        else 0.0
    )
    return summary


def export_attempt_rows(filters: dict | None = None) -> list[dict]:
    """Return every filtered result for CSV export (capped for safety)."""
    filters = filters or {}
    clauses, params = _result_filters(filters)
    where = _where_sql(clauses)
    sort_key = filters.get("sort", "recent")
    sort_parts = RESULT_SORT_SQL.get(sort_key, RESULT_SORT_SQL["recent"])
    direction = "ASC" if filters.get("order") == "asc" else "DESC"
    order_sql = ", ".join(f"{part} {direction}" for part in sort_parts)
    rows = get_db().execute(
        f"""
        SELECT a.*, e.title AS exam_title, e.pass_mark_percent,
               u.full_name AS student_name, u.email AS student_email
        FROM attempts a
        JOIN exams e ON e.id = a.exam_id
        JOIN users u ON u.id = a.user_id
        {where}
        ORDER BY {order_sql}
        LIMIT 10000
        """,
        tuple(params),
    ).fetchall()
    return _rows_to_dicts(rows)


def list_exam_options() -> list[dict]:
    rows = get_db().execute(
        "SELECT id, title FROM exams ORDER BY title COLLATE NOCASE, id"
    ).fetchall()
    return _rows_to_dicts(rows)


# ---------------------------------------------------------------------------
# Seed helpers
# ---------------------------------------------------------------------------

def create_completed_attempt(
    exam_id: int,
    user_id: int,
    answers: dict[int, str],
    started_at: str,
    submitted_at: str,
    submission_type: str = "manual",
) -> int:
    """Create an already-finalised attempt for demo seed data.

    Uses the same scoring helper as live submissions so seeded results are
    consistent with the application.
    """
    if submission_type not in SUBMISSION_TYPES:
        submission_type = "manual"
    with transaction() as db:
        exam = db.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        if exam is None:
            raise RecordNotFoundError("Examination not found.")
        exam = dict(exam)
        questions = _rows_to_dicts(
            db.execute(
                """
                SELECT id, correct_option, marks
                FROM questions WHERE exam_id = ?
                ORDER BY position, id
                """,
                (exam_id,),
            ).fetchall()
        )
        if not questions:
            raise BusinessRuleError("This examination has no questions.")
        result = score_answers(questions, answers)
        start_dt = parse_utc(started_at)
        expires_dt = start_dt + timedelta(minutes=int(exam["duration_minutes"]))
        if exam["available_until"]:
            until = parse_utc(exam["available_until"])
            if until is not None and until < expires_dt:
                expires_dt = until
        passed = 1 if is_passed(
            result["score"], result["total_marks"], int(exam["pass_mark_percent"])
        ) else 0
        cursor = db.execute(
            """
            INSERT INTO attempts (
                exam_id, user_id, started_at, expires_at, submitted_at,
                status, submission_type, score, total_marks, total_questions,
                correct_count, percentage, passed, created_at
            ) VALUES (?, ?, ?, ?, ?, 'submitted', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                exam_id,
                user_id,
                started_at,
                format_utc(expires_dt),
                submitted_at,
                submission_type,
                result["score"],
                result["total_marks"],
                result["total_questions"],
                result["correct_count"],
                result["percentage"],
                passed,
                started_at,
            ),
        )
        attempt_id = int(cursor.lastrowid)
        for answer in result["rows"]:
            if answer["selected_option"] is None:
                continue
            db.execute(
                """
                INSERT INTO attempt_answers (
                    attempt_id, question_id, selected_option, is_correct,
                    awarded_marks, answered_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    attempt_id,
                    answer["question_id"],
                    answer["selected_option"],
                    answer["is_correct"],
                    answer["awarded_marks"],
                    started_at,
                    submitted_at,
                ),
            )
        return attempt_id

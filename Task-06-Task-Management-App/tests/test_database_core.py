"""Schema, constraint, transaction and date-helper tests."""

from __future__ import annotations

import re
import sqlite3
from datetime import date

import pytest

import database


def _user_id(make_user) -> int:
    return make_user()["id"]


def test_schema_creates_expected_tables(fetchall):
    rows = fetchall(
        "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
    )
    names = {row["name"] for row in rows}
    assert {"users", "projects", "tasks"} <= names


def test_schema_creates_expected_indexes(fetchall):
    rows = fetchall(
        "SELECT name FROM sqlite_master WHERE type = 'index' AND name LIKE 'idx_%'"
    )
    names = {row["name"] for row in rows}
    assert "idx_users_email_unique" in names
    assert "idx_projects_user_name_unique" in names
    assert "idx_tasks_user_status" in names
    assert "idx_tasks_user_due" in names


def test_init_db_is_idempotent(app_ctx):
    database.init_db()
    database.init_db()


def test_foreign_keys_are_enabled(db):
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_reset_database_removes_all_rows(app_ctx, logged_in, make_project, make_task):
    project_id = make_project(logged_in["id"], name="Reset project")
    make_task(logged_in["id"], project_id=project_id)
    database.reset_database()
    assert database.get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    assert database.get_db().execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0
    assert database.get_db().execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_user_email_is_unique_case_insensitively(app_ctx, user):
    with pytest.raises(database.DuplicateRecordError) as excinfo:
        database.create_user("Another", user["email"].upper(), "x" * 30)
    assert excinfo.value.field == "email"


def test_project_name_is_unique_per_user_case_insensitively(
    app_ctx, logged_in, make_project
):
    make_project(logged_in["id"], name="Portfolio")
    with pytest.raises(database.DuplicateRecordError):
        make_project(logged_in["id"], name="portfolio")


def test_project_name_can_repeat_for_different_users(app_ctx, make_user):
    first = make_user()
    second = make_user()
    first_id = database.create_project(
        first["id"], {"name": "Same", "description": "", "color": "#2563eb"}
    )
    second_id = database.create_project(
        second["id"], {"name": "Same", "description": "", "color": "#2563eb"}
    )
    assert first_id != second_id


def test_user_deletion_cascades_to_projects_and_tasks(
    app_ctx, logged_in, make_project, make_task
):
    project_id = make_project(logged_in["id"], name="Cascade")
    make_task(logged_in["id"], project_id=project_id)
    db = database.get_db()
    db.execute("DELETE FROM users WHERE id = ?", (logged_in["id"],))
    assert db.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_deleting_project_sets_task_project_to_null(
    app_ctx, logged_in, make_project, make_task
):
    project_id = make_project(logged_in["id"], name="Set null")
    task_id = make_task(logged_in["id"], project_id=project_id)
    db = database.get_db()
    db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    row = db.execute("SELECT project_id FROM tasks WHERE id = ?", (task_id,)).fetchone()
    assert row["project_id"] is None


def test_task_cannot_reference_missing_user(app_ctx):
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(
            "INSERT INTO tasks (user_id, title) VALUES (99999, 'Orphan')"
        )


def test_task_cannot_reference_missing_project(app_ctx, logged_in):
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(
            "INSERT INTO tasks (user_id, project_id, title) VALUES (?, 99999, 'Orphan')",
            (logged_in["id"],),
        )


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("priority", "urgent"),
        ("status", "blocked"),
    ],
)
def test_task_enum_checks(app_ctx, logged_in, column, value):
    sql = f"INSERT INTO tasks (user_id, title, {column}) VALUES (?, 'Bad', ?)"
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(sql, (logged_in["id"], value))


@pytest.mark.parametrize(
    ("title", "description"),
    [
        ("", ""),
        ("   ", ""),
        ("x" * 121, ""),
        ("Valid", "x" * 2001),
    ],
)
def test_task_text_length_checks(app_ctx, logged_in, title, description):
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(
            "INSERT INTO tasks (user_id, title, description) VALUES (?, ?, ?)",
            (logged_in["id"], title, description),
        )


@pytest.mark.parametrize(
    "due_date",
    ["2026-13-40", "2026-02-30", "28/11/2026", "2026-1-1", "soon"],
)
def test_task_due_date_format_check(app_ctx, logged_in, due_date):
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(
            "INSERT INTO tasks (user_id, title, due_date) VALUES (?, 'Bad date', ?)",
            (logged_in["id"], due_date),
        )


def test_completed_task_requires_completed_at(app_ctx, logged_in):
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(
            "INSERT INTO tasks (user_id, title, status) VALUES (?, 'Bad', 'completed')",
            (logged_in["id"],),
        )


def test_open_task_cannot_have_completed_at(app_ctx, logged_in):
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(
            "INSERT INTO tasks (user_id, title, status, completed_at) "
            "VALUES (?, 'Bad', 'todo', '2026-01-01 10:00:00')",
            (logged_in["id"],),
        )


@pytest.mark.parametrize("color", ["blue", "#12345", "#1234567", "2563eb"])
def test_project_color_check(app_ctx, logged_in, color):
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(
            "INSERT INTO projects (user_id, name, color) VALUES (?, 'Bad', ?)",
            (logged_in["id"], color),
        )


@pytest.mark.parametrize("name", ["", "   ", "x" * 61])
def test_project_name_length_check(app_ctx, logged_in, name):
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(
            "INSERT INTO projects (user_id, name) VALUES (?, ?)",
            (logged_in["id"], name),
        )


def test_project_description_length_check(app_ctx, logged_in):
    with pytest.raises(sqlite3.IntegrityError):
        database.get_db().execute(
            "INSERT INTO projects (user_id, name, description) VALUES (?, 'Bad', ?)",
            (logged_in["id"], "x" * 501),
        )


def test_transaction_rolls_back_on_exception(app_ctx):
    with pytest.raises(RuntimeError):
        with database.transaction() as db:
            db.execute(
                "INSERT INTO users (full_name, email, password_hash) "
                "VALUES ('Rollback', 'rollback@example.com', ?)",
                ("x" * 30,),
            )
            raise RuntimeError("boom")
    assert database.get_db().execute(
        "SELECT COUNT(*) FROM users WHERE email = 'rollback@example.com'"
    ).fetchone()[0] == 0


def test_nested_transactions_are_rejected(app_ctx):
    with database.transaction():
        with pytest.raises(RuntimeError):
            with database.transaction():
                pass


def test_get_user_by_email_is_case_insensitive(app_ctx, user):
    found = database.get_user_by_email(user["email"].upper())
    assert found is not None
    assert found["id"] == user["id"]


def test_get_user_by_id_returns_none_for_missing(app_ctx):
    assert database.get_user_by_id(99999) is None


def test_get_task_is_scoped_to_user(app_ctx, make_user, make_task):
    first = make_user()
    second = make_user()
    task_id = make_task(first["id"], title="Scoped")
    assert database.get_task(first["id"], task_id)["title"] == "Scoped"
    assert database.get_task(second["id"], task_id) is None


def test_project_progress_calculation(app_ctx, logged_in, make_project, make_task):
    project_id = make_project(logged_in["id"], name="Progress")
    make_task(logged_in["id"], project_id=project_id, status="completed")
    make_task(logged_in["id"], project_id=project_id, status="todo")
    project = database.get_project(logged_in["id"], project_id)
    assert project["task_count"] == 2
    assert project["completed_count"] == 1
    assert project["open_count"] == 1
    assert project["progress"] == 50


def test_list_projects_can_exclude_archived(app_ctx, logged_in, make_project):
    first = make_project(logged_in["id"], name="Active")
    second = make_project(logged_in["id"], name="Archived")
    database.set_project_archived(logged_in["id"], second, True)
    active = database.list_projects(logged_in["id"], include_archived=False)
    assert [project["id"] for project in active] == [first]


def test_utc_now_format(app_ctx):
    value = database.utc_now()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", value)


def test_format_local_datetime_handles_empty(app_ctx):
    assert database.format_local_datetime(None) == "—"
    assert database.format_local_datetime("not-a-date") == "—"


def test_format_local_datetime_formats_utc(app_ctx):
    value = database.format_local_datetime("2026-01-01 12:00:00")
    assert "Jan 2026" in value
    assert ":" in value


def test_format_local_date_accepts_date_and_string(app_ctx):
    assert database.format_local_date(date(2026, 1, 2)) == "02 Jan 2026"
    assert database.format_local_date("2026-01-02") == "02 Jan 2026"
    assert database.format_local_date(None) == "—"


def test_week_start_is_monday(app_ctx):
    assert database.week_start(date(2026, 1, 8)) == date(2026, 1, 5)
    assert database.week_start(date(2026, 1, 5)) == date(2026, 1, 5)


def test_local_date_conversion(app_ctx):
    assert database.local_date("2026-01-01 12:00:00") is not None
    assert database.local_date(None) is None
    assert database.local_date("bad") is None

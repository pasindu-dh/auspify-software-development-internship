"""Demo seed tests."""

from __future__ import annotations

import database
import seed_demo


def _count(app, table: str) -> int:
    with app.app_context():
        return int(
            database.get_db()
            .execute(f"SELECT COUNT(*) FROM {table}")
            .fetchone()[0]
        )


def test_app_starts_without_demo_data(app):
    assert _count(app, "users") == 0
    assert _count(app, "tasks") == 0


def test_seed_creates_demo_users_and_tasks(app):
    summary = seed_demo.seed(app=app)
    assert summary["demo_tasks"] == len(seed_demo.TASKS)
    assert summary["second_tasks"] == len(seed_demo.SECOND_TASKS)
    assert _count(app, "users") == 2
    assert _count(app, "projects") == 4
    assert _count(app, "tasks") == len(seed_demo.TASKS) + len(seed_demo.SECOND_TASKS)


def test_seed_is_idempotent(app):
    seed_demo.seed(app=app)
    first_users = _count(app, "users")
    first_tasks = _count(app, "tasks")
    summary = seed_demo.seed(app=app)
    assert summary["demo_tasks"] == 0
    assert summary["second_tasks"] == 0
    assert _count(app, "users") == first_users
    assert _count(app, "tasks") == first_tasks


def test_seed_reset_recreates_clean_data(app):
    seed_demo.seed(app=app)
    with app.app_context():
        database.create_task(
            database.get_user_by_email(seed_demo.DEMO_EMAIL)["id"],
            {"title": "Temporary task", "priority": "low", "status": "todo"},
        )
    assert _count(app, "tasks") == 31
    seed_demo.seed(app=app, reset=True)
    assert _count(app, "tasks") == len(seed_demo.TASKS) + len(seed_demo.SECOND_TASKS)
    with app.app_context():
        row = database.get_db().execute(
            "SELECT COUNT(*) FROM tasks WHERE title = 'Temporary task'"
        ).fetchone()
        assert row[0] == 0


def test_seed_demo_login_works(app, submit):
    seed_demo.seed(app=app)
    response = submit(
        "/login",
        {
            "email": seed_demo.DEMO_EMAIL,
            "password": seed_demo.DEMO_PASSWORD,
        },
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_seed_demo_user_sees_seeded_tasks(app, client, submit):
    seed_demo.seed(app=app)
    submit(
        "/login",
        {
            "email": seed_demo.DEMO_EMAIL,
            "password": seed_demo.DEMO_PASSWORD,
        },
    )
    body = client.get("/tasks").get_data(as_text=True)
    assert "Build the task list filters" in body


def test_seed_users_are_isolated(app, client, submit):
    seed_demo.seed(app=app)
    submit(
        "/login",
        {
            "email": seed_demo.DEMO_EMAIL,
            "password": seed_demo.DEMO_PASSWORD,
        },
    )
    body = client.get("/tasks").get_data(as_text=True)
    assert "Prepare quarterly report" not in body


def test_seed_includes_all_statuses_and_priorities(app):
    seed_demo.seed(app=app)
    with app.app_context():
        statuses = {
            row["status"]
            for row in database.get_db().execute(
                "SELECT DISTINCT status FROM tasks"
            ).fetchall()
        }
        priorities = {
            row["priority"]
            for row in database.get_db().execute(
                "SELECT DISTINCT priority FROM tasks"
            ).fetchall()
        }
    assert statuses == {"todo", "in_progress", "completed"}
    assert priorities == {"low", "medium", "high"}


def test_seed_completed_tasks_have_timestamps(app):
    seed_demo.seed(app=app)
    with app.app_context():
        invalid = database.get_db().execute(
            "SELECT COUNT(*) FROM tasks "
            "WHERE status = 'completed' AND completed_at IS NULL"
        ).fetchone()[0]
        open_with_timestamp = database.get_db().execute(
            "SELECT COUNT(*) FROM tasks "
            "WHERE status <> 'completed' AND completed_at IS NOT NULL"
        ).fetchone()[0]
    assert invalid == 0
    assert open_with_timestamp == 0


def test_seed_demo_projects(app):
    seed_demo.seed(app=app)
    with app.app_context():
        demo = database.get_user_by_email(seed_demo.DEMO_EMAIL)
        projects = database.list_projects(demo["id"], include_archived=True)
    names = {project["name"] for project in projects}
    assert names == {"Internship Portfolio", "Personal Admin", "Learning"}


def test_seed_does_not_create_admin_or_roles(app):
    seed_demo.seed(app=app)
    with app.app_context():
        columns = {
            row["name"]
            for row in database.get_db().execute("PRAGMA table_info(users)").fetchall()
        }
    assert "role" not in columns

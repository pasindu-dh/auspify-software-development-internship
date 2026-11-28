"""Task CRUD, ownership and lifecycle tests."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

import database


def task_payload(**overrides):
    payload = {
        "title": "Prepare the progress report",
        "description": "Summarise the week's work.",
        "project_id": "",
        "priority": "high",
        "status": "todo",
        "due_date": (date.today() + timedelta(days=3)).isoformat(),
    }
    payload.update(overrides)
    return payload


def test_create_task_via_form(logged_in, submit, fetchone, client):
    response = submit(
        "/tasks/add",
        task_payload(title="Write the QA report", priority="medium"),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Task created successfully." in response.get_data(as_text=True)

    row = fetchone("SELECT * FROM tasks WHERE title = ?", ("Write the QA report",))
    assert row is not None
    assert row["user_id"] == logged_in["id"]
    assert row["priority"] == "medium"
    assert row["status"] == "todo"
    assert row["completed_at"] is None
    assert row["due_date"]


def test_create_completed_task_sets_completed_at(logged_in, submit, fetchone):
    submit("/tasks/add", task_payload(status="completed"), follow_redirects=True)
    row = fetchone("SELECT * FROM tasks WHERE title = ?", ("Prepare the progress report",))
    assert row["status"] == "completed"
    assert row["completed_at"] is not None


def test_create_task_without_project(logged_in, submit, fetchone):
    submit("/tasks/add", task_payload(project_id=""), follow_redirects=True)
    row = fetchone("SELECT * FROM tasks WHERE title = ?", ("Prepare the progress report",))
    assert row["project_id"] is None


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"title": ""}, "Task title is required."),
        ({"title": "x" * 121}, "Task title must be 120 characters or fewer."),
        ({"description": "x" * 2001}, "Description must be 2,000 characters or fewer."),
        ({"priority": "urgent"}, "Choose a valid priority."),
        ({"status": "blocked"}, "Choose a valid status."),
        ({"due_date": "2026-13-40"}, "Enter a valid due date."),
        ({"project_id": "99999"}, "Choose one of your own projects."),
    ],
)
def test_task_validation_messages(logged_in, submit, overrides, message):
    response = submit("/tasks/add", task_payload(**overrides))
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)


def test_task_detail_shows_own_task(logged_in, make_task, client):
    task_id = make_task(logged_in["id"], title="Inspect the dashboard")
    response = client.get(f"/tasks/{task_id}")
    assert response.status_code == 200
    assert "Inspect the dashboard" in response.get_data(as_text=True)


def test_task_detail_other_user_is_404(logged_in, other_user, make_task, client):
    task_id = make_task(other_user["id"], title="Private task")
    response = client.get(f"/tasks/{task_id}")
    assert response.status_code == 404


def test_edit_task_updates_fields(logged_in, make_task, submit, fetchone):
    task_id = make_task(logged_in["id"], title="Old title")
    response = submit(
        f"/tasks/{task_id}/edit",
        task_payload(title="New title", priority="low", status="in_progress"),
        follow_redirects=True,
    )
    assert response.status_code == 200
    row = fetchone("SELECT * FROM tasks WHERE id = ?", (task_id,))
    assert row["title"] == "New title"
    assert row["priority"] == "low"
    assert row["status"] == "in_progress"
    assert row["completed_at"] is None


def test_edit_completed_task_preserves_completed_at(logged_in, make_task, submit, fetchone):
    task_id = make_task(logged_in["id"], status="completed", title="Completed task")
    before = fetchone("SELECT completed_at FROM tasks WHERE id = ?", (task_id,))[
        "completed_at"
    ]
    submit(
        f"/tasks/{task_id}/edit",
        task_payload(title="Completed task", status="completed"),
        follow_redirects=True,
    )
    after = fetchone("SELECT completed_at FROM tasks WHERE id = ?", (task_id,))[
        "completed_at"
    ]
    assert before == after


def test_edit_reopening_task_clears_completed_at(logged_in, make_task, submit, fetchone):
    task_id = make_task(logged_in["id"], status="completed")
    submit(
        f"/tasks/{task_id}/edit",
        task_payload(status="todo"),
        follow_redirects=True,
    )
    row = fetchone("SELECT * FROM tasks WHERE id = ?", (task_id,))
    assert row["status"] == "todo"
    assert row["completed_at"] is None


def test_complete_endpoint_sets_completed_at(logged_in, make_task, submit, fetchone):
    task_id = make_task(logged_in["id"])
    response = submit(f"/tasks/{task_id}/complete", follow_redirects=True)
    assert response.status_code == 200
    row = fetchone("SELECT * FROM tasks WHERE id = ?", (task_id,))
    assert row["status"] == "completed"
    assert row["completed_at"] is not None


def test_reopen_endpoint_clears_completed_at(logged_in, make_task, submit, fetchone):
    task_id = make_task(logged_in["id"], status="completed")
    response = submit(f"/tasks/{task_id}/reopen", follow_redirects=True)
    assert response.status_code == 200
    row = fetchone("SELECT * FROM tasks WHERE id = ?", (task_id,))
    assert row["status"] == "todo"
    assert row["completed_at"] is None


def test_complete_other_user_task_is_404(logged_in, other_user, make_task, submit):
    task_id = make_task(other_user["id"])
    response = submit(f"/tasks/{task_id}/complete")
    assert response.status_code == 404


def test_delete_task(logged_in, make_task, submit, fetchone):
    task_id = make_task(logged_in["id"], title="Delete me")
    response = submit(f"/tasks/{task_id}/delete", follow_redirects=True)
    assert response.status_code == 200
    assert "Task deleted." in response.get_data(as_text=True)
    assert fetchone("SELECT * FROM tasks WHERE id = ?", (task_id,)) is None


def test_delete_other_user_task_is_404(logged_in, other_user, make_task, submit):
    task_id = make_task(other_user["id"])
    response = submit(f"/tasks/{task_id}/delete")
    assert response.status_code == 404


def test_delete_requires_post(client, logged_in, make_task):
    task_id = make_task(logged_in["id"])
    response = client.get(f"/tasks/{task_id}/delete")
    assert response.status_code == 405


def test_task_list_only_shows_own_tasks(logged_in, other_user, make_task, client):
    make_task(logged_in["id"], title="Alpha own task")
    make_task(other_user["id"], title="Beta other task")
    response = client.get("/tasks")
    body = response.get_data(as_text=True)
    assert "Alpha own task" in body
    assert "Beta other task" not in body


def test_edit_task_rejects_another_users_project(
    logged_in, other_user, make_task, make_project, submit
):
    task_id = make_task(logged_in["id"])
    foreign_project = make_project(other_user["id"], name="Foreign project")
    response = submit(
        f"/tasks/{task_id}/edit",
        task_payload(project_id=str(foreign_project)),
    )
    assert response.status_code == 400
    assert "Choose one of your own projects." in response.get_data(as_text=True)


def test_add_task_rejects_another_users_project(
    logged_in, other_user, make_project, submit
):
    foreign_project = make_project(other_user["id"], name="Foreign project")
    response = submit("/tasks/add", task_payload(project_id=str(foreign_project)))
    assert response.status_code == 400
    assert "Choose one of your own projects." in response.get_data(as_text=True)


def test_task_add_get_renders_form(client, logged_in, make_project):
    make_project(logged_in["id"], name="Visible project")
    response = client.get("/tasks/add")
    assert response.status_code == 200
    assert "Create a task" in response.get_data(as_text=True)
    assert "Visible project" in response.get_data(as_text=True)


def test_task_edit_get_prefills_values(client, logged_in, make_task):
    task_id = make_task(
        logged_in["id"],
        title="Prefilled title",
        priority="high",
        status="in_progress",
        due_date="2026-12-31",
    )
    response = client.get(f"/tasks/{task_id}/edit")
    body = response.get_data(as_text=True)
    assert "Prefilled title" in body
    assert 'value="2026-12-31"' in body


def test_task_edit_form_selects_current_project(
    client, logged_in, make_project, make_task
):
    project_id = make_project(logged_in["id"], name="Selected project")
    task_id = make_task(logged_in["id"], project_id=project_id)
    body = client.get(f"/tasks/{task_id}/edit").get_data(as_text=True)
    assert f'<option value="{project_id}" selected>' in body


def test_task_title_is_trimmed_and_collapsed(logged_in, submit, fetchone):
    submit(
        "/tasks/add",
        task_payload(title="  Fix   the   layout  "),
        follow_redirects=True,
    )
    row = fetchone("SELECT * FROM tasks WHERE title = ?", ("Fix the layout",))
    assert row is not None


def test_task_description_newlines_are_preserved(logged_in, submit, fetchone):
    submit(
        "/tasks/add",
        task_payload(description="Line one\nLine two"),
        follow_redirects=True,
    )
    row = fetchone(
        "SELECT * FROM tasks WHERE title = ?",
        ("Prepare the progress report",),
    )
    assert row["description"] == "Line one\nLine two"


def test_task_due_date_is_optional(logged_in, submit, fetchone):
    submit("/tasks/add", task_payload(due_date=""), follow_redirects=True)
    row = fetchone(
        "SELECT * FROM tasks WHERE title = ?",
        ("Prepare the progress report",),
    )
    assert row["due_date"] is None


def test_task_created_and_updated_timestamps_are_set(logged_in, make_task, fetchone):
    task_id = make_task(logged_in["id"])
    row = fetchone("SELECT * FROM tasks WHERE id = ?", (task_id,))
    assert row["created_at"]
    assert row["updated_at"]


def test_complete_redirects_back_to_next(logged_in, make_task, submit):
    task_id = make_task(logged_in["id"])
    response = submit(
        f"/tasks/{task_id}/complete", data={"next": f"/tasks/{task_id}"}
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/tasks/{task_id}")


def test_complete_ignores_external_next(logged_in, make_task, submit):
    task_id = make_task(logged_in["id"])
    response = submit(
        f"/tasks/{task_id}/complete", data={"next": "//evil.example.com"}
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/tasks")


def test_task_detail_renders_description_and_metadata(logged_in, make_task, client):
    task_id = make_task(
        logged_in["id"],
        title="Metadata task",
        description="A detailed description.",
        priority="high",
        status="in_progress",
    )
    response = client.get(f"/tasks/{task_id}")
    body = response.get_data(as_text=True)
    assert "A detailed description." in body
    assert "In progress" in body
    assert "High" in body


def test_database_rejects_completed_task_without_timestamp(logged_in, app_ctx):
    with pytest.raises(Exception):
        database.get_db().execute(
            "INSERT INTO tasks (user_id, title, status) VALUES (?, ?, ?)",
            (logged_in["id"], "Invalid complete", "completed"),
        )
        database.get_db().commit()

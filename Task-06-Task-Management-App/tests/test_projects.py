"""Project CRUD, ownership and task-assignment tests."""

from __future__ import annotations

import pytest

import database


def project_payload(**overrides):
    payload = {
        "name": "Internship Portfolio",
        "description": "Task 06 work.",
        "color": "#2563eb",
    }
    payload.update(overrides)
    return payload


def test_create_project_via_form(logged_in, submit, fetchone):
    response = submit(
        "/projects/add", project_payload(), follow_redirects=True
    )
    assert response.status_code == 200
    assert "Project created successfully." in response.get_data(as_text=True)
    row = fetchone(
        "SELECT * FROM projects WHERE name = ?", ("Internship Portfolio",)
    )
    assert row is not None
    assert row["user_id"] == logged_in["id"]
    assert row["color"] == "#2563eb"
    assert row["is_archived"] == 0


def test_duplicate_project_name_is_case_insensitive(logged_in, submit, page_text):
    first = submit("/projects/add", project_payload(name="Portfolio"))
    assert first.status_code == 302
    second = submit("/projects/add", project_payload(name="portfolio"))
    assert second.status_code == 400
    assert "already have a project" in page_text(second)


def test_same_project_name_allowed_for_different_users(
    logged_in, other_user, make_project
):
    first = make_project(logged_in["id"], name="Shared name")
    second = make_project(other_user["id"], name="Shared name")
    assert first != second


def test_edit_project(logged_in, make_project, submit, fetchone):
    project_id = make_project(logged_in["id"], name="Old name")
    response = submit(
        f"/projects/{project_id}/edit",
        project_payload(name="New name", description="Updated", color="#12b76a"),
        follow_redirects=True,
    )
    assert response.status_code == 200
    row = fetchone("SELECT * FROM projects WHERE id = ?", (project_id,))
    assert row["name"] == "New name"
    assert row["description"] == "Updated"
    assert row["color"] == "#12b76a"


def test_edit_project_to_duplicate_name(logged_in, make_project, submit):
    make_project(logged_in["id"], name="First")
    second_id = make_project(logged_in["id"], name="Second")
    response = submit(
        f"/projects/{second_id}/edit", project_payload(name="first")
    )
    assert response.status_code == 400
    assert "already have a project" in response.get_data(as_text=True)


def test_edit_other_user_project_is_404(
    logged_in, other_user, make_project, submit
):
    project_id = make_project(other_user["id"], name="Other project")
    response = submit(f"/projects/{project_id}/edit", project_payload())
    assert response.status_code == 404


def test_archive_and_restore_project(logged_in, make_project, submit, fetchone):
    project_id = make_project(logged_in["id"], name="Archive me")
    submit(
        f"/projects/{project_id}/archive",
        data={"archived": "1"},
        follow_redirects=True,
    )
    assert fetchone("SELECT is_archived FROM projects WHERE id = ?", (project_id,))[
        "is_archived"
    ] == 1

    submit(
        f"/projects/{project_id}/archive",
        data={"archived": "0"},
        follow_redirects=True,
    )
    assert fetchone("SELECT is_archived FROM projects WHERE id = ?", (project_id,))[
        "is_archived"
    ] == 0


def test_delete_project_unassigns_tasks(logged_in, make_project, make_task, submit, fetchone):
    project_id = make_project(logged_in["id"], name="Delete project")
    task_id = make_task(logged_in["id"], project_id=project_id)
    response = submit(f"/projects/{project_id}/delete", follow_redirects=True)
    assert response.status_code == 200
    assert "now unassigned" in response.get_data(as_text=True)
    assert fetchone("SELECT * FROM projects WHERE id = ?", (project_id,)) is None
    task = fetchone("SELECT * FROM tasks WHERE id = ?", (task_id,))
    assert task is not None
    assert task["project_id"] is None


def test_delete_other_user_project_is_404(
    logged_in, other_user, make_project, submit
):
    project_id = make_project(other_user["id"], name="Other project")
    response = submit(f"/projects/{project_id}/delete")
    assert response.status_code == 404


def test_delete_project_requires_post(client, logged_in, make_project):
    project_id = make_project(logged_in["id"])
    response = client.get(f"/projects/{project_id}/delete")
    assert response.status_code == 405


def test_project_list_shows_counts(client, logged_in, make_project, make_task):
    project_id = make_project(logged_in["id"], name="Visible project")
    make_task(logged_in["id"], project_id=project_id, title="Open task")
    make_task(
        logged_in["id"], project_id=project_id, title="Done task", status="completed"
    )
    response = client.get("/projects")
    body = response.get_data(as_text=True)
    assert "Visible project" in body
    assert "2 tasks" in body
    assert "1 open" in body
    assert "1 completed" in body
    assert "50%" in body


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"name": ""}, "Project name is required."),
        ({"name": "x" * 61}, "Project name must be 60 characters or fewer."),
        ({"description": "x" * 501}, "Description must be 500 characters or fewer."),
        ({"color": "blue"}, "Choose a valid project colour."),
    ],
)
def test_project_validation_messages(logged_in, submit, overrides, message):
    response = submit("/projects/add", project_payload(**overrides))
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)


def test_project_add_get_renders(client, logged_in):
    response = client.get("/projects/add")
    assert response.status_code == 200
    assert "Create a project" in response.get_data(as_text=True)


def test_project_edit_get_prefills(client, logged_in, make_project):
    project_id = make_project(
        logged_in["id"], name="Prefilled project", color="#ef4444"
    )
    response = client.get(f"/projects/{project_id}/edit")
    body = response.get_data(as_text=True)
    assert "Prefilled project" in body
    assert 'value="#ef4444"' in body


def test_archived_projects_are_included_in_the_projects_page(
    client, logged_in, make_project
):
    project_id = make_project(logged_in["id"], name="Old project")
    database.set_project_archived(logged_in["id"], project_id, True)
    response = client.get("/projects")
    body = response.get_data(as_text=True)
    assert "Old project" in body
    assert "Archived" in body


def test_project_owner_can_create_task_in_project(
    logged_in, make_project, submit, fetchone
):
    project_id = make_project(logged_in["id"], name="Own project")
    response = submit(
        "/tasks/add",
        {
            "title": "Project task",
            "description": "",
            "project_id": str(project_id),
            "priority": "medium",
            "status": "todo",
            "due_date": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    row = fetchone("SELECT * FROM tasks WHERE title = ?", ("Project task",))
    assert row["project_id"] == project_id


def test_project_name_is_trimmed_and_collapsed(logged_in, submit, fetchone):
    submit(
        "/projects/add",
        project_payload(name="  My   Project  "),
        follow_redirects=True,
    )
    row = fetchone("SELECT * FROM projects WHERE name = ?", ("My Project",))
    assert row is not None


def test_project_color_is_normalised(logged_in, submit, fetchone):
    submit(
        "/projects/add",
        project_payload(color="#ABCDEF"),
        follow_redirects=True,
    )
    row = fetchone("SELECT * FROM projects WHERE name = ?", ("Internship Portfolio",))
    assert row["color"] == "#abcdef"

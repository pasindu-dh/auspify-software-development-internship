"""Security-focused tests: CSRF, XSS, SQL injection, IDOR and headers."""

from __future__ import annotations

from datetime import date

import pytest

import database


def test_security_headers_on_login(client):
    response = client.get("/login")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_authenticated_html_is_not_cached(client, logged_in):
    response = client.get("/")
    assert response.headers.get("Cache-Control") == "no-store"


def test_session_cookie_configuration(app):
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"


def test_login_form_contains_csrf_token(client):
    body = client.get("/login").get_data(as_text=True)
    assert 'name="csrf_token"' in body


def test_task_form_contains_csrf_token(client, logged_in):
    body = client.get("/tasks/add").get_data(as_text=True)
    assert 'name="csrf_token"' in body


def test_task_add_without_csrf_is_rejected(client, logged_in):
    response = client.post(
        "/tasks/add",
        data={
            "title": "No token",
            "priority": "medium",
            "status": "todo",
            "due_date": "",
        },
    )
    assert response.status_code == 400


def test_project_add_without_csrf_is_rejected(client, logged_in):
    response = client.post(
        "/projects/add", data={"name": "No token", "color": "#2563eb"}
    )
    assert response.status_code == 400


def test_complete_without_csrf_is_rejected(client, logged_in, make_task):
    task_id = make_task(logged_in["id"])
    response = client.post(f"/tasks/{task_id}/complete")
    assert response.status_code == 400


def test_delete_without_csrf_is_rejected(client, logged_in, make_task):
    task_id = make_task(logged_in["id"])
    response = client.post(f"/tasks/{task_id}/delete")
    assert response.status_code == 400


def test_project_archive_without_csrf_is_rejected(client, logged_in, make_project):
    project_id = make_project(logged_in["id"])
    response = client.post(f"/projects/{project_id}/archive", data={"archived": "1"})
    assert response.status_code == 400


def test_logout_without_csrf_is_rejected(client, logged_in):
    response = client.post("/logout")
    assert response.status_code == 400


def test_invalid_csrf_token_is_rejected(client, logged_in, make_task):
    task_id = make_task(logged_in["id"])
    response = client.post(
        f"/tasks/{task_id}/complete", data={"csrf_token": "invalid"}
    )
    assert response.status_code == 400


def test_task_title_is_html_escaped(client, logged_in, make_task):
    make_task(logged_in["id"], title='<script>alert("xss")</script>')
    body = client.get("/tasks").get_data(as_text=True)
    assert "<script>alert" not in body
    assert "&lt;script&gt;" in body


def test_task_description_is_html_escaped(client, logged_in, make_task):
    make_task(
        logged_in["id"],
        title="XSS description",
        description='<img src=x onerror="alert(1)">',
    )
    rows = database.list_tasks(logged_in["id"], {}, today=date.today())[0]
    task_id = rows[0]["id"]
    body = client.get(f"/tasks/{task_id}").get_data(as_text=True)
    assert "<img src=x" not in body
    assert "&lt;img" in body


def test_sql_injection_in_search_is_treated_literally(client, logged_in, make_task):
    make_task(logged_in["id"], title="Safe task")
    response = client.get("/tasks?q=%27%20OR%201%3D1%20--")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Safe task" not in body
    assert "Traceback" not in body


def test_cross_user_task_detail_is_404(client, logged_in, other_user, make_task):
    task_id = make_task(other_user["id"], title="Other private task")
    response = client.get(f"/tasks/{task_id}")
    assert response.status_code == 404


def test_cross_user_task_edit_is_404(client, logged_in, other_user, make_task, submit):
    task_id = make_task(other_user["id"], title="Other private task")
    response = submit(
        f"/tasks/{task_id}/edit",
        data={
            "title": "Hijacked",
            "description": "",
            "project_id": "",
            "priority": "medium",
            "status": "todo",
            "due_date": "",
        },
    )
    assert response.status_code == 404


def test_cross_user_task_delete_is_404(client, logged_in, other_user, make_task, submit):
    task_id = make_task(other_user["id"])
    response = submit(f"/tasks/{task_id}/delete")
    assert response.status_code == 404


def test_cross_user_task_complete_is_404(client, logged_in, other_user, make_task, submit):
    task_id = make_task(other_user["id"])
    response = submit(f"/tasks/{task_id}/complete")
    assert response.status_code == 404


def test_cross_user_project_edit_is_404(client, logged_in, other_user, make_project, submit):
    project_id = make_project(other_user["id"], name="Private project")
    response = submit(
        f"/projects/{project_id}/edit",
        data={"name": "Hijacked", "description": "", "color": "#2563eb"},
    )
    assert response.status_code == 404


def test_cross_user_project_archive_is_404(client, logged_in, other_user, make_project, submit):
    project_id = make_project(other_user["id"], name="Private project")
    response = submit(
        f"/projects/{project_id}/archive", data={"archived": "1"}
    )
    assert response.status_code == 404


def test_cross_user_project_delete_is_404(client, logged_in, other_user, make_project, submit):
    project_id = make_project(other_user["id"], name="Private project")
    response = submit(f"/projects/{project_id}/delete")
    assert response.status_code == 404


def test_cross_user_project_filter_does_not_leak_tasks(
    client, logged_in, other_user, make_project, make_task
):
    project_id = make_project(other_user["id"], name="Private project")
    make_task(
        other_user["id"],
        title="Leaked task",
        project_id=project_id,
    )
    body = client.get(f"/tasks?project_id={project_id}").get_data(as_text=True)
    assert "Leaked task" not in body


def test_password_hash_is_not_exposed_in_pages(client, logged_in):
    body = client.get("/").get_data(as_text=True)
    assert "scrypt:" not in body
    assert "pbkdf2:" not in body


def test_csv_export_is_attachment(client, logged_in, make_task):
    make_task(logged_in["id"], title="Attachment task")
    response = client.get("/reports/export.csv")
    assert "attachment" in response.headers["Content-Disposition"]
    assert response.headers["Content-Disposition"].endswith('.csv"')


@pytest.mark.parametrize(
    "path",
    ["/tasks/add", "/projects/add"],
)
def test_forms_use_post_method(client, logged_in, path):
    body = client.get(path).get_data(as_text=True)
    assert 'method="post"' in body.lower()


def test_error_pages_do_not_leak_tracebacks(client):
    body = client.get("/does-not-exist").get_data(as_text=True)
    assert "Traceback" not in body
    assert "sqlite3" not in body.lower()

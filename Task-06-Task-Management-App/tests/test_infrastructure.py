"""Infrastructure, presentation helpers and error-page tests."""

from __future__ import annotations

from datetime import date

import pytest

from app import (
    build_pagination,
    csv_safe,
    due_label,
    due_state,
    greeting_for,
    initials,
    percentage_display,
    priority_class,
    priority_label,
    qty,
    safe_next,
    task_status_class,
    task_status_label,
)


def test_404_page_is_branded(client):
    response = client.get("/missing-page")
    body = response.get_data(as_text=True)
    assert response.status_code == 404
    assert "Page not found" in body
    assert "404" in body
    assert "Auspify Tasks" in body


def test_405_page_is_branded(client, logged_in):
    response = client.get("/logout")
    body = response.get_data(as_text=True)
    assert response.status_code == 405
    assert "Method not allowed" in body


def test_400_page_is_branded(client):
    response = client.post("/login", data={})
    body = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Bad request" in body


def test_error_page_offers_dashboard_when_logged_in(client, logged_in):
    body = client.get("/missing-page").get_data(as_text=True)
    assert "Back to dashboard" in body


def test_error_page_offers_login_when_anonymous(client):
    body = client.get("/missing-page").get_data(as_text=True)
    assert "Sign in" in body


@pytest.mark.parametrize(
    "path",
    [
        "/static/css/style.css",
        "/static/css/tasks.css",
        "/static/js/script.js",
        "/static/js/tasks.js",
        "/static/images/favicon.svg",
    ],
)
def test_static_assets_are_served(client, path):
    response = client.get(path)
    assert response.status_code == 200


def test_expected_routes_are_registered(app):
    endpoints = {rule.endpoint for rule in app.url_map.iter_rules()}
    assert {
        "login",
        "register",
        "logout",
        "dashboard",
        "tasks",
        "task_add",
        "task_detail",
        "task_edit",
        "task_complete",
        "task_reopen",
        "task_delete",
        "projects",
        "project_add",
        "project_edit",
        "project_archive",
        "project_delete",
        "reports",
        "export_tasks",
    } <= endpoints


def test_test_config_overrides_database(app, tmp_path):
    assert "test_tasks.db" in app.config["DATABASE"]
    assert app.config["TESTING"] is True


def test_build_pagination_basic(app):
    with app.test_request_context("/tasks?status=todo"):
        pagination = build_pagination("tasks", 2, 10, 25)
    assert pagination["page"] == 2
    assert pagination["total_pages"] == 3
    assert pagination["start_index"] == 11
    assert pagination["end_index"] == 20
    assert pagination["has_previous"] is True
    assert pagination["has_next"] is True
    assert pagination["previous_url"]
    assert pagination["next_url"]


def test_build_pagination_empty(app):
    with app.test_request_context("/tasks"):
        pagination = build_pagination("tasks", 1, 10, 0)
    assert pagination["total_pages"] == 1
    assert pagination["start_index"] == 0
    assert pagination["end_index"] == 0
    assert pagination["has_previous"] is False
    assert pagination["has_next"] is False


def test_build_pagination_clamps_page(app):
    with app.test_request_context("/tasks"):
        pagination = build_pagination("tasks", 99, 10, 25)
    assert pagination["page"] == 3
    assert pagination["start_index"] == 21
    assert pagination["end_index"] == 25


def test_build_pagination_uses_ellipsis(app):
    with app.test_request_context("/tasks"):
        pagination = build_pagination("tasks", 5, 10, 100)
    labels = [link["label"] for link in pagination["page_links"]]
    assert labels == [1, "…", 4, 5, 6, "…", 10]


def test_build_pagination_preserves_query_arguments(app):
    with app.test_request_context("/tasks?status=todo&priority=high"):
        pagination = build_pagination("tasks", 1, 10, 25)
    assert "status=todo" in pagination["next_url"]
    assert "priority=high" in pagination["next_url"]


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("/tasks", "/tasks"),
        ("/tasks?status=todo", "/tasks?status=todo"),
        ("//evil.example.com", None),
        ("http://evil.example.com", None),
        ("https://evil.example.com", None),
        ("\\\\evil.example.com", None),
        ("/\\evil.example.com", None),
        ("", None),
        (None, None),
    ],
)
def test_safe_next(target, expected):
    assert safe_next(target) == expected


def test_due_state(app):
    today = date(2026, 1, 10)
    assert due_state({"status": "completed", "due_date": "2026-01-01"}, today) == "completed"
    assert due_state({"status": "todo", "due_date": None}, today) == "none"
    assert due_state({"status": "todo", "due_date": "2026-01-09"}, today) == "overdue"
    assert due_state({"status": "todo", "due_date": "2026-01-10"}, today) == "today"
    assert due_state({"status": "todo", "due_date": "2026-01-12"}, today) == "soon"
    assert due_state({"status": "todo", "due_date": "2026-01-20"}, today) == "later"


def test_due_label(app):
    today = date(2026, 1, 10)
    assert due_label({"status": "completed", "due_date": "2026-01-01"}, today) == "Completed"
    assert due_label({"status": "todo", "due_date": None}, today) == "No due date"
    assert due_label({"status": "todo", "due_date": "2026-01-10"}, today) == "Due today"
    assert due_label({"status": "todo", "due_date": "2026-01-11"}, today) == "Due tomorrow"
    assert due_label({"status": "todo", "due_date": "2026-01-09"}, today) == "Overdue by 1 day"
    assert due_label({"status": "todo", "due_date": "2026-01-08"}, today) == "Overdue by 2 days"
    assert due_label({"status": "todo", "due_date": "2026-01-20"}, today) == "Due 20 Jan 2026"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("=SUM(A1:A2)", "'=SUM(A1:A2)"),
        ("+1", "'+1"),
        ("-1", "'-1"),
        ("@cmd", "'@cmd"),
        ("normal", "normal"),
        (None, ""),
    ],
)
def test_csv_safe(value, expected):
    assert csv_safe(value) == expected


def test_presentation_helpers():
    assert initials("Alice Perera") == "AP"
    assert initials("") == "?"
    assert qty(12345) == "12,345"
    assert qty("bad") == "—"
    assert percentage_display(66.66) == "66.7"
    assert percentage_display(None) == "0.0"


def test_status_and_priority_helpers():
    assert task_status_label("todo") == "To do"
    assert task_status_label("in_progress") == "In progress"
    assert task_status_label("completed") == "Completed"
    assert task_status_class("in_progress") == "in-progress"
    assert priority_label("high") == "High"
    assert priority_class("low") == "low"
    assert priority_label("unknown") == "—"


def test_greeting_for():
    assert greeting_for(8) == "Good morning"
    assert greeting_for(13) == "Good afternoon"
    assert greeting_for(19) == "Good evening"

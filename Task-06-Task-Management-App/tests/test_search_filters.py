"""Search, filtering, sorting, pagination and CSV filter tests."""

from __future__ import annotations

from datetime import date, timedelta

import database
import validators


def test_search_matches_title(logged_in, make_task, client):
    make_task(logged_in["id"], title="Alpha report")
    make_task(logged_in["id"], title="Beta invoice")
    body = client.get("/tasks?q=Alpha").get_data(as_text=True)
    assert "Alpha report" in body
    assert "Beta invoice" not in body


def test_search_matches_description(logged_in, make_task, client):
    make_task(logged_in["id"], title="One", description="Contains a unique zebra")
    make_task(logged_in["id"], title="Two", description="Nothing special")
    body = client.get("/tasks?q=zebra").get_data(as_text=True)
    assert "One" in body
    assert "Two" not in body


def test_search_matches_project_name(logged_in, make_project, make_task, client):
    project_id = make_project(logged_in["id"], name="Phoenix")
    make_task(logged_in["id"], title="Project task", project_id=project_id)
    make_task(logged_in["id"], title="Unrelated task")
    body = client.get("/tasks?q=Phoenix").get_data(as_text=True)
    assert "Project task" in body
    assert "Unrelated task" not in body


def test_search_is_case_insensitive(logged_in, make_task, client):
    make_task(logged_in["id"], title="Mixed Case Title")
    body = client.get("/tasks?q=mixed case").get_data(as_text=True)
    assert "Mixed Case Title" in body


def test_search_escapes_percent_wildcard(app_ctx, logged_in, make_task):
    make_task(logged_in["id"], title="100% complete")
    make_task(logged_in["id"], title="100X complete")
    rows, total = database.list_tasks(
        logged_in["id"], {"q": "%"}, today=date.today()
    )
    assert total == 1
    assert rows[0]["title"] == "100% complete"


def test_search_escapes_underscore_wildcard(app_ctx, logged_in, make_task):
    make_task(logged_in["id"], title="a_b")
    make_task(logged_in["id"], title="axb")
    rows, total = database.list_tasks(
        logged_in["id"], {"q": "_"}, today=date.today()
    )
    assert total == 1
    assert rows[0]["title"] == "a_b"


def test_filter_by_status(logged_in, make_task, client):
    make_task(logged_in["id"], title="Todo task", status="todo")
    make_task(logged_in["id"], title="Progress task", status="in_progress")
    make_task(logged_in["id"], title="Done task", status="completed")
    body = client.get("/tasks?status=in_progress").get_data(as_text=True)
    assert "Progress task" in body
    assert "Todo task" not in body
    assert "Done task" not in body


def test_filter_by_priority(logged_in, make_task, client):
    make_task(logged_in["id"], title="High task", priority="high")
    make_task(logged_in["id"], title="Low task", priority="low")
    body = client.get("/tasks?priority=high").get_data(as_text=True)
    assert "High task" in body
    assert "Low task" not in body


def test_filter_by_project(logged_in, make_project, make_task, client):
    project_id = make_project(logged_in["id"], name="Focus")
    make_task(logged_in["id"], title="Inside project", project_id=project_id)
    make_task(logged_in["id"], title="Outside project")
    body = client.get(f"/tasks?project_id={project_id}").get_data(as_text=True)
    assert "Inside project" in body
    assert "Outside project" not in body


def test_filter_by_overdue(logged_in, make_task, client):
    make_task(
        logged_in["id"],
        title="Overdue task",
        due_date=(date.today() - timedelta(days=1)).isoformat(),
    )
    make_task(logged_in["id"], title="Future task",
              due_date=(date.today() + timedelta(days=2)).isoformat())
    body = client.get("/tasks?due=overdue").get_data(as_text=True)
    assert "Overdue task" in body
    assert "Future task" not in body


def test_filter_by_due_today(logged_in, make_task, client):
    make_task(logged_in["id"], title="Today task", due_date=date.today().isoformat())
    make_task(
        logged_in["id"],
        title="Tomorrow task",
        due_date=(date.today() + timedelta(days=1)).isoformat(),
    )
    body = client.get("/tasks?due=today").get_data(as_text=True)
    assert "Today task" in body
    assert "Tomorrow task" not in body


def test_filter_by_next_week(logged_in, make_task, client):
    make_task(
        logged_in["id"],
        title="Soon task",
        due_date=(date.today() + timedelta(days=3)).isoformat(),
    )
    make_task(
        logged_in["id"],
        title="Later task",
        due_date=(date.today() + timedelta(days=30)).isoformat(),
    )
    body = client.get("/tasks?due=week").get_data(as_text=True)
    assert "Soon task" in body
    assert "Later task" not in body


def test_filter_by_no_due_date(logged_in, make_task, client):
    make_task(logged_in["id"], title="Undated task")
    make_task(logged_in["id"], title="Dated task", due_date=date.today().isoformat())
    body = client.get("/tasks?due=none").get_data(as_text=True)
    assert "Undated task" in body
    assert "Dated task" not in body


def test_filter_by_has_due_date(logged_in, make_task, client):
    make_task(logged_in["id"], title="Undated task")
    make_task(logged_in["id"], title="Dated task", due_date=date.today().isoformat())
    body = client.get("/tasks?due=has").get_data(as_text=True)
    assert "Dated task" in body
    assert "Undated task" not in body


def test_combined_filters(logged_in, make_task, client):
    make_task(
        logged_in["id"],
        title="High overdue",
        priority="high",
        due_date=(date.today() - timedelta(days=1)).isoformat(),
    )
    make_task(
        logged_in["id"],
        title="Low overdue",
        priority="low",
        due_date=(date.today() - timedelta(days=1)).isoformat(),
    )
    body = client.get("/tasks?priority=high&due=overdue").get_data(as_text=True)
    assert "High overdue" in body
    assert "Low overdue" not in body


def test_sort_due_ascending_puts_undated_last(app_ctx, logged_in, make_task):
    make_task(logged_in["id"], title="Undated")
    make_task(logged_in["id"], title="Later",
              due_date=(date.today() + timedelta(days=5)).isoformat())
    make_task(logged_in["id"], title="Sooner",
              due_date=(date.today() + timedelta(days=1)).isoformat())
    rows, _ = database.list_tasks(
        logged_in["id"], {}, sort="due", direction="asc", today=date.today()
    )
    assert [row["title"] for row in rows] == ["Sooner", "Later", "Undated"]


def test_sort_due_descending_puts_undated_last(app_ctx, logged_in, make_task):
    make_task(logged_in["id"], title="Undated")
    make_task(logged_in["id"], title="Later",
              due_date=(date.today() + timedelta(days=5)).isoformat())
    make_task(logged_in["id"], title="Sooner",
              due_date=(date.today() + timedelta(days=1)).isoformat())
    rows, _ = database.list_tasks(
        logged_in["id"], {}, sort="due", direction="desc", today=date.today()
    )
    assert [row["title"] for row in rows] == ["Later", "Sooner", "Undated"]


def test_sort_priority_high_first(app_ctx, logged_in, make_task):
    make_task(logged_in["id"], title="Low", priority="low")
    make_task(logged_in["id"], title="High", priority="high")
    make_task(logged_in["id"], title="Medium", priority="medium")
    rows, _ = database.list_tasks(
        logged_in["id"], {}, sort="priority", direction="asc"
    )
    assert [row["title"] for row in rows] == ["High", "Medium", "Low"]


def test_sort_status_order(app_ctx, logged_in, make_task):
    make_task(logged_in["id"], title="Completed", status="completed")
    make_task(logged_in["id"], title="Progress", status="in_progress")
    make_task(logged_in["id"], title="Todo", status="todo")
    rows, _ = database.list_tasks(
        logged_in["id"], {}, sort="status", direction="asc"
    )
    assert [row["title"] for row in rows] == ["Todo", "Progress", "Completed"]


def test_sort_title_alphabetically(app_ctx, logged_in, make_task):
    make_task(logged_in["id"], title="Zebra")
    make_task(logged_in["id"], title="apple")
    make_task(logged_in["id"], title="Mango")
    rows, _ = database.list_tasks(
        logged_in["id"], {}, sort="title", direction="asc"
    )
    assert [row["title"] for row in rows] == ["apple", "Mango", "Zebra"]


def test_pagination_returns_requested_page(app_ctx, logged_in, make_task):
    for index in range(25):
        make_task(logged_in["id"], title=f"Task {index:02d}")
    rows, total = database.list_tasks(
        logged_in["id"], {}, page=1, per_page=10, sort="title"
    )
    assert total == 25
    assert len(rows) == 10
    assert rows[0]["title"] == "Task 00"


def test_pagination_page_two(app_ctx, logged_in, make_task):
    for index in range(25):
        make_task(logged_in["id"], title=f"Task {index:02d}")
    rows, _ = database.list_tasks(
        logged_in["id"], {}, page=2, per_page=10, sort="title"
    )
    assert len(rows) == 10
    assert rows[0]["title"] == "Task 10"


def test_pagination_beyond_last_page_clamps(app_ctx, logged_in, make_task):
    for index in range(12):
        make_task(logged_in["id"], title=f"Task {index:02d}")
    rows, _ = database.list_tasks(
        logged_in["id"], {}, page=99, per_page=10, sort="title"
    )
    assert len(rows) == 2


def test_invalid_filter_values_fall_back(client, logged_in):
    response = client.get(
        "/tasks?status=unknown&priority=urgent&due=whenever&sort=random"
        "&direction=sideways&per_page=999&page=-4"
    )
    assert response.status_code == 200


def test_parse_task_filters_defaults():
    parsed = validators.parse_task_filters({})
    assert parsed["filters"] == {
        "q": "",
        "status": "",
        "priority": "",
        "project_id": None,
        "due": "",
    }
    assert parsed["sort"] == "due"
    assert parsed["direction"] == "asc"
    assert parsed["page"] == 1
    assert parsed["per_page"] == 15


def test_parse_task_filters_sanitises_values():
    parsed = validators.parse_task_filters(
        {
            "q": "x" * 200,
            "status": "completed",
            "priority": "high",
            "project_id": "4",
            "due": "overdue",
            "sort": "priority",
            "direction": "desc",
            "page": "2",
            "per_page": "25",
        }
    )
    assert len(parsed["filters"]["q"]) == 100
    assert parsed["filters"]["status"] == "completed"
    assert parsed["filters"]["priority"] == "high"
    assert parsed["filters"]["project_id"] == 4
    assert parsed["filters"]["due"] == "overdue"
    assert parsed["sort"] == "priority"
    assert parsed["direction"] == "desc"
    assert parsed["page"] == 2
    assert parsed["per_page"] == 25


def test_has_active_filters():
    assert not validators.has_active_filters(
        {"q": "", "status": "", "priority": "", "project_id": None, "due": ""}
    )
    assert validators.has_active_filters(
        {"q": "", "status": "todo", "priority": "", "project_id": None, "due": ""}
    )


def test_csv_export_respects_filters(logged_in, make_task, client):
    make_task(logged_in["id"], title="Alpha export")
    make_task(logged_in["id"], title="Beta export")
    response = client.get("/reports/export.csv?q=Alpha")
    body = response.get_data(as_text=True)
    assert "Alpha export" in body
    assert "Beta export" not in body


def test_task_list_template_shows_active_filter_indicator(
    logged_in, make_task, client
):
    make_task(logged_in["id"], title="Visible")
    body = client.get("/tasks?status=todo").get_data(as_text=True)
    assert "Filters active" in body

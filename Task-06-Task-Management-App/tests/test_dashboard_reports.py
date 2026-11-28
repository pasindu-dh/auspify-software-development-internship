"""Dashboard statistics, report calculations and CSV export tests."""

from __future__ import annotations

from datetime import date, timedelta

import database


def test_dashboard_stats_counts(app_ctx, logged_in, make_task):
    today = date.today()
    make_task(logged_in["id"], title="Todo", status="todo")
    make_task(logged_in["id"], title="Progress", status="in_progress")
    make_task(logged_in["id"], title="Done", status="completed")
    make_task(
        logged_in["id"],
        title="Overdue",
        status="todo",
        due_date=(today - timedelta(days=1)).isoformat(),
    )
    make_task(
        logged_in["id"],
        title="Due today",
        status="todo",
        due_date=today.isoformat(),
    )
    stats = database.dashboard_stats(logged_in["id"], today)
    assert stats["total"] == 5
    assert stats["todo"] == 3
    assert stats["in_progress"] == 1
    assert stats["completed"] == 1
    assert stats["open"] == 4
    assert stats["overdue"] == 1
    assert stats["due_today"] == 1
    assert stats["completed_this_week"] == 1
    assert stats["completion_rate"] == 20.0


def test_dashboard_stats_empty(app_ctx, user):
    stats = database.dashboard_stats(user["id"], date.today())
    assert stats["total"] == 0
    assert stats["open"] == 0
    assert stats["completion_rate"] == 0.0


def test_dashboard_page_shows_counts(client, logged_in, make_task):
    make_task(
        logged_in["id"],
        title="Dashboard visible task",
        due_date=date.today().isoformat(),
    )
    response = client.get("/")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Dashboard visible task" in body
    assert "Due today" in body
    assert "Completion rate" in body


def test_upcoming_tasks_excludes_completed_and_far_dates(app_ctx, logged_in, make_task):
    today = date.today()
    make_task(
        logged_in["id"], title="Tomorrow",
        due_date=(today + timedelta(days=1)).isoformat(),
    )
    make_task(
        logged_in["id"], title="Next week",
        due_date=(today + timedelta(days=7)).isoformat(),
    )
    make_task(
        logged_in["id"], title="Too far",
        due_date=(today + timedelta(days=8)).isoformat(),
    )
    make_task(
        logged_in["id"], title="Completed soon",
        status="completed",
        due_date=(today + timedelta(days=2)).isoformat(),
    )
    rows = database.upcoming_tasks(logged_in["id"], today)
    titles = [row["title"] for row in rows]
    assert "Tomorrow" in titles
    assert "Next week" in titles
    assert "Too far" not in titles
    assert "Completed soon" not in titles


def test_overdue_tasks_excludes_completed(app_ctx, logged_in, make_task):
    today = date.today()
    make_task(
        logged_in["id"], title="Open overdue",
        due_date=(today - timedelta(days=2)).isoformat(),
    )
    make_task(
        logged_in["id"], title="Done overdue",
        status="completed",
        due_date=(today - timedelta(days=2)).isoformat(),
    )
    rows = database.overdue_tasks(logged_in["id"], today)
    assert [row["title"] for row in rows] == ["Open overdue"]


def test_due_today_tasks(app_ctx, logged_in, make_task):
    today = date.today()
    make_task(logged_in["id"], title="Today", due_date=today.isoformat())
    make_task(
        logged_in["id"], title="Tomorrow",
        due_date=(today + timedelta(days=1)).isoformat(),
    )
    rows = database.due_today_tasks(logged_in["id"], today)
    assert [row["title"] for row in rows] == ["Today"]


def test_recent_tasks_returns_latest(app_ctx, logged_in, make_task):
    make_task(logged_in["id"], title="Older")
    make_task(logged_in["id"], title="Newer")
    rows = database.recent_tasks(logged_in["id"], limit=5)
    assert len(rows) == 2
    assert {row["title"] for row in rows} == {"Older", "Newer"}


def test_report_stats_rates_and_breakdown(app_ctx, logged_in, make_task, make_project):
    today = date.today()
    project_id = make_project(logged_in["id"], name="Project A")
    make_task(
        logged_in["id"],
        title="On time",
        status="completed",
        due_date=(today + timedelta(days=1)).isoformat(),
        project_id=project_id,
        priority="high",
    )
    make_task(
        logged_in["id"],
        title="Late",
        status="completed",
        due_date=(today - timedelta(days=3)).isoformat(),
        priority="medium",
    )
    make_task(
        logged_in["id"],
        title="Open",
        status="todo",
        due_date=(today - timedelta(days=1)).isoformat(),
        project_id=project_id,
        priority="low",
    )
    stats = database.report_stats(logged_in["id"], today)
    assert stats["total"] == 3
    assert stats["completed"] == 2
    assert stats["open"] == 1
    assert stats["overdue"] == 1
    assert stats["completion_rate"] == 66.7
    assert stats["on_time_rate"] == 50.0
    assert stats["on_time_completed"] == 1
    assert stats["completed_with_due"] == 2
    assert stats["by_status"] == {"todo": 1, "in_progress": 0, "completed": 2}
    assert stats["by_priority"] == {"low": 1, "medium": 1, "high": 1}
    names = {item["name"] for item in stats["by_project"]}
    assert names == {"Project A", "No project"}
    assert len(stats["weekly"]) == 8
    assert stats["weekly"][-1]["count"] == 2


def test_report_stats_empty(app_ctx, user):
    stats = database.report_stats(user["id"], date.today())
    assert stats["total"] == 0
    assert stats["completion_rate"] == 0.0
    assert stats["on_time_rate"] == 0.0
    assert stats["average_days"] == 0.0
    assert stats["by_status"] == {"todo": 0, "in_progress": 0, "completed": 0}
    assert stats["by_priority"] == {"low": 0, "medium": 0, "high": 0}
    assert stats["by_project"] == []
    assert len(stats["weekly"]) == 8


def test_reports_page_renders_charts(client, logged_in, make_task):
    make_task(logged_in["id"], title="Report task", status="completed")
    response = client.get("/reports")
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Progress reports" in body
    assert "weeklyChart" in body
    assert "statusChart" in body
    assert "priorityChart" in body


def test_reports_empty_state(client, logged_in):
    response = client.get("/reports")
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "No report data yet" in body


def test_csv_export_headers_and_bom(client, logged_in, make_task):
    make_task(logged_in["id"], title="CSV task", description="CSV description")
    response = client.get("/reports/export.csv")
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert response.headers["Content-Type"].startswith("text/csv")
    assert "attachment" in response.headers["Content-Disposition"]
    assert body.startswith("﻿")
    assert "Task ID,Title,Project,Priority,Status,Due date" in body
    assert "CSV task" in body
    assert "CSV description" in body


def test_csv_export_neutralises_formulas(client, logged_in, make_task):
    make_task(logged_in["id"], title="=SUM(A1:A2)")
    body = client.get("/reports/export.csv").get_data(as_text=True)
    assert "'=SUM(A1:A2)" in body


def test_csv_export_contains_priority_and_status_labels(client, logged_in, make_task):
    make_task(
        logged_in["id"],
        title="Label task",
        priority="high",
        status="in_progress",
    )
    body = client.get("/reports/export.csv").get_data(as_text=True)
    assert "High" in body
    assert "In progress" in body


def test_dashboard_completion_rate_rounding(app_ctx, logged_in, make_task):
    make_task(logged_in["id"], title="One", status="completed")
    make_task(logged_in["id"], title="Two", status="completed")
    make_task(logged_in["id"], title="Three", status="todo")
    stats = database.dashboard_stats(logged_in["id"], date.today())
    assert stats["completion_rate"] == 66.7


def test_report_average_completion_days(app_ctx, logged_in, make_task, fetchall):
    task_id = make_task(logged_in["id"], title="Measured", status="completed")
    rows = fetchall("SELECT created_at, completed_at FROM tasks WHERE id = ?", (task_id,))
    assert rows[0]["created_at"]
    assert rows[0]["completed_at"]
    stats = database.report_stats(logged_in["id"], date.today())
    assert stats["average_days"] >= 0.0

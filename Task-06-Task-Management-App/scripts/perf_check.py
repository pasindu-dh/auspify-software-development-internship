r"""Measure DAO and route performance on a temporary seeded database.

This is a development/QA aid, not part of the application or test suite. It
never touches ``instance/task_management.db``.

Run from the project root:

    .\.venv\Scripts\python.exe scripts\perf_check.py
"""

from __future__ import annotations

import os
import statistics
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
import seed_demo  # noqa: E402
from app import create_app  # noqa: E402


def benchmark(callable_, iterations: int = 40) -> dict:
    timings: list[float] = []
    for _ in range(iterations):
        started = time.perf_counter()
        result = callable_()
        timings.append((time.perf_counter() - started) * 1000)
        if hasattr(result, "status_code") and result.status_code >= 500:
            raise RuntimeError(f"Benchmark call failed with {result.status_code}")
    ordered = sorted(timings)
    p95_index = max(0, min(len(ordered) - 1, int(len(ordered) * 0.95) - 1))
    return {
        "mean": statistics.mean(timings),
        "median": statistics.median(timings),
        "p95": ordered[p95_index],
        "min": min(timings),
        "max": max(timings),
        "iterations": iterations,
    }


def print_benchmark(label: str, result: dict) -> None:
    print(
        f"{label:<44} mean {result['mean']:7.3f} ms | "
        f"median {result['median']:7.3f} ms | "
        f"p95 {result['p95']:7.3f} ms | "
        f"min {result['min']:6.3f} | max {result['max']:7.3f} "
        f"({result['iterations']} runs)"
    )


def count_queries(db, callable_) -> int:
    statements: list[str] = []
    db.set_trace_callback(statements.append)
    try:
        callable_()
    finally:
        db.set_trace_callback(None)
    return len(statements)


def main() -> None:
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "performance-check",
            "DATABASE": os.path.join(
                tempfile.mkdtemp(prefix="tasks-perf-"), "perf.db"
            ),
        }
    )
    seed_demo.seed(app=app, reset=True)

    with app.app_context():
        demo = database.get_user_by_email(seed_demo.DEMO_EMAIL)
        user_id = int(demo["id"])
        today = date.today()
        db = database.get_db()
        tasks = db.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        projects = db.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        print(
            f"SQLite {db.execute('SELECT sqlite_version()').fetchone()[0]} | "
            f"users=2 | projects={projects} | tasks={tasks}"
        )
        print("-" * 110)

        print_benchmark(
            "list_tasks (default)",
            benchmark(lambda: database.list_tasks(user_id, {}, today=today)),
        )
        print_benchmark(
            "list_tasks (search + filters)",
            benchmark(
                lambda: database.list_tasks(
                    user_id,
                    {
                        "q": "task",
                        "status": "todo",
                        "priority": "high",
                        "due": "week",
                    },
                    sort="priority",
                    direction="desc",
                    today=today,
                )
            ),
        )
        print_benchmark(
            "list_tasks page 2",
            benchmark(
                lambda: database.list_tasks(
                    user_id, {}, page=2, per_page=10, today=today
                )
            ),
        )
        print_benchmark(
            "dashboard_stats",
            benchmark(lambda: database.dashboard_stats(user_id, today)),
        )
        print_benchmark(
            "report_stats",
            benchmark(lambda: database.report_stats(user_id, today)),
        )
        print_benchmark(
            "list_projects",
            benchmark(lambda: database.list_projects(user_id)),
        )
        print_benchmark(
            "upcoming_tasks",
            benchmark(lambda: database.upcoming_tasks(user_id, today)),
        )

        print("-" * 110)
        print(
            "Query counts: "
            f"list_tasks={count_queries(db, lambda: database.list_tasks(user_id, {}, today=today))} | "
            f"dashboard_stats={count_queries(db, lambda: database.dashboard_stats(user_id, today))} | "
            f"report_stats={count_queries(db, lambda: database.report_stats(user_id, today))} | "
            f"list_projects={count_queries(db, lambda: database.list_projects(user_id))}"
        )

        client = app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = user_id
            session["_csrf_token"] = "performance-token"

        print("-" * 110)
        print_benchmark(
            "GET / (dashboard)",
            benchmark(lambda: client.get("/")),
        )
        print_benchmark(
            "GET /tasks",
            benchmark(lambda: client.get("/tasks")),
        )
        print_benchmark(
            "GET /tasks?q=task&status=todo",
            benchmark(lambda: client.get("/tasks?q=task&status=todo")),
        )
        print_benchmark(
            "GET /reports",
            benchmark(lambda: client.get("/reports")),
        )
        print_benchmark(
            "GET /reports/export.csv",
            benchmark(lambda: client.get("/reports/export.csv")),
        )

        print("-" * 110)
        plan = db.execute(
            "EXPLAIN QUERY PLAN SELECT * FROM tasks "
            "WHERE user_id = ? AND status = ? ORDER BY due_date",
            (user_id, "todo"),
        ).fetchall()
        print("Query plan for tasks(user_id, status) + due_date order:")
        for row in plan:
            print(f"  {row['detail']}")


if __name__ == "__main__":
    main()

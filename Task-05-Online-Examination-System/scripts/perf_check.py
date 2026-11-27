r"""Measure real response and query performance on a temporary seeded database.

This is a development/QA aid, not part of the application or test suite.  It
never touches ``instance/online_examination.db``.

Run from the project root:

    .\.venv\Scripts\python.exe scripts\perf_check.py
"""

from __future__ import annotations

import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
from app import create_app  # noqa: E402
from seed_demo import seed_demo_data  # noqa: E402


def benchmark(callable_, iterations: int) -> dict:
    timings: list[float] = []
    for _ in range(iterations):
        started = time.perf_counter()
        callable_()
        timings.append((time.perf_counter() - started) * 1000)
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
                tempfile.mkdtemp(prefix="exam-perf-"), "perf.db"
            ),
        }
    )

    with app.app_context():
        seed_demo_data()
        db = database.get_db()
        admin = database.get_user_by_email("admin@auspify.test")
        student = database.get_user_by_email("nimal.perera@student.test")
        auto_student = database.get_user_by_email(
            "kasun.fernando@student.test"
        )
        python_exam = database.get_exam_by_title(
            "Python Programming Fundamentals"
        )
        web_exam = database.get_exam_by_title("Web Development Essentials")
        submitted_attempt = database.get_user_attempt(
            int(python_exam["id"]), int(student["id"])
        )
        in_progress_attempt, _ = database.start_attempt(
            int(web_exam["id"]), int(auto_student["id"])
        )

        print(
            f"SQLite {db.execute('SELECT sqlite_version()').fetchone()[0]} | "
            f"users={db.execute('SELECT COUNT(*) FROM users').fetchone()[0]} | "
            f"exams={db.execute('SELECT COUNT(*) FROM exams').fetchone()[0]} | "
            f"attempts={db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]}"
        )
        print()

        print("DAO timings")
        print_benchmark(
            "list_published_exams (10 rows)",
            benchmark(
                lambda: database.list_published_exams(
                    int(student["id"]), {}, page=1, per_page=10
                ),
                200,
            ),
        )
        print_benchmark(
            "list_exams (15 rows)",
            benchmark(
                lambda: database.list_exams({}, page=1, per_page=15), 200
            ),
        )
        print_benchmark(
            "list_all_attempts (15 rows)",
            benchmark(
                lambda: database.list_all_attempts({}, page=1, per_page=15),
                200,
            ),
        )
        print_benchmark(
            "admin_dashboard_stats()",
            benchmark(database.admin_dashboard_stats, 200),
        )
        print_benchmark(
            "student_dashboard_stats()",
            benchmark(
                lambda: database.student_dashboard_stats(int(student["id"])),
                200,
            ),
        )
        print_benchmark(
            "exam_performance()",
            benchmark(database.exam_performance, 200),
        )
        print_benchmark(
            "list_questions_for_attempt()",
            benchmark(
                lambda: database.list_questions_for_attempt(
                    in_progress_attempt, int(web_exam["id"])
                ),
                200,
            ),
        )
        print_benchmark(
            "get_attempt_review_rows()",
            benchmark(
                lambda: database.get_attempt_review_rows(
                    int(submitted_attempt["id"]), int(python_exam["id"])
                ),
                200,
            ),
        )
        print_benchmark(
            "export_attempt_rows()",
            benchmark(lambda: database.export_attempt_rows({}), 50),
        )

        print("\nQuery counts (DAO calls)")
        print(
            "list_published_exams:",
            count_queries(
                db,
                lambda: database.list_published_exams(
                    int(student["id"]), {}, page=1, per_page=10
                ),
            ),
        )
        print(
            "list_exams:",
            count_queries(
                db, lambda: database.list_exams({}, page=1, per_page=15)
            ),
        )
        print(
            "list_all_attempts:",
            count_queries(
                db, lambda: database.list_all_attempts({}, page=1, per_page=15)
            ),
        )
        print(
            "admin_dashboard_stats:",
            count_queries(db, database.admin_dashboard_stats),
        )
        print(
            "attempt review rows:",
            count_queries(
                db,
                lambda: database.get_attempt_review_rows(
                    int(submitted_attempt["id"]), int(python_exam["id"])
                ),
            ),
        )

        print("\nHTTP route timings (Flask test client)")
        client = app.test_client()

        def login_as(user_id: int) -> None:
            with client.session_transaction() as session:
                session["_user_id"] = user_id
                session["_csrf_token"] = "performance-token"

        login_as(int(admin["id"]))
        print_benchmark(
            "GET / (admin dashboard)",
            benchmark(lambda: client.get("/"), 30),
        )
        print_benchmark(
            "GET /admin/exams",
            benchmark(lambda: client.get("/admin/exams"), 30),
        )
        print_benchmark(
            "GET /admin/results",
            benchmark(lambda: client.get("/admin/results"), 30),
        )

        login_as(int(student["id"]))
        print_benchmark(
            "GET / (student dashboard)",
            benchmark(lambda: client.get("/"), 30),
        )
        print_benchmark(
            "GET /exams",
            benchmark(lambda: client.get("/exams"), 30),
        )
        print_benchmark(
            "GET /history",
            benchmark(lambda: client.get("/history"), 30),
        )
        print_benchmark(
            "GET /attempts/<result>",
            benchmark(
                lambda: client.get(
                    f"/attempts/{submitted_attempt['id']}/result"
                ),
                30,
            ),
        )

        login_as(int(auto_student["id"]))
        print_benchmark(
            "GET /attempts/<in-progress>",
            benchmark(
                lambda: client.get(f"/attempts/{in_progress_attempt}"),
                30,
            ),
        )

        print("\nQuery plans")
        plans = [
            (
                "published availability",
                """
                SELECT * FROM exams
                WHERE status = 'published'
                  AND available_from <= ? AND available_until > ?
                """,
                ("2026-01-01 00:00:00", "2026-12-31 23:59:59"),
            ),
            (
                "attempt by user/exam",
                "SELECT * FROM attempts WHERE user_id = ? AND exam_id = ?",
                (1, 1),
            ),
            (
                "questions by exam",
                "SELECT * FROM questions WHERE exam_id = ? ORDER BY position",
                (1,),
            ),
            (
                "expiry sweep",
                """
                SELECT id FROM attempts
                WHERE status = 'in_progress' AND expires_at < ?
                """,
                ("2026-12-31 23:59:59",),
            ),
            (
                "recent submitted results",
                """
                SELECT * FROM attempts
                WHERE status = 'submitted'
                ORDER BY submitted_at DESC
                """,
                (),
            ),
        ]
        for label, sql, params in plans:
            details = [
                str(dict(row)["detail"])
                for row in db.execute("EXPLAIN QUERY PLAN " + sql, params)
            ]
            print(f"  {label:<24} {' | '.join(details)}")


if __name__ == "__main__":
    main()

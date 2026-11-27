r"""Measure real query performance on a temporary 1,000-employee database.

This is a development/QA aid, not part of the application or test suite.  It
never touches ``instance/employee_management.db``.

Run from the project root:

    .\.venv\Scripts\python.exe scripts\perf_check.py
"""

from __future__ import annotations

import os
import statistics
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
from app import create_app  # noqa: E402

EMPLOYEE_COUNT = 1000


def build_dataset(department_ids: list[int]) -> None:
    statuses = ("Active", "Active", "Active", "On Leave", "Inactive")
    types = ("Full-Time", "Full-Time", "Full-Time", "Contract", "Part-Time")
    today = date.today()

    for index in range(EMPLOYEE_COUNT):
        database.create_employee(
            {
                "first_name": f"Employee{index:04d}",
                "last_name": f"Lastname{index % 250:03d}",
                "email": f"perf{index:04d}@example.com",
                "phone": f"+94 7{index % 10} {200 + index % 700:03d} {1000 + index % 8000:04d}",
                "gender": "Female" if index % 2 else "Male",
                "date_of_birth": "1990-01-15",
                "address": f"{index + 1} Performance Road, Colombo",
                "department_id": department_ids[index % len(department_ids)],
                "job_title": "Software Engineer",
                "employment_type": types[index % len(types)],
                "hire_date": (today - timedelta(days=30 + index % 2200)).isoformat(),
                "employment_status": statuses[index % len(statuses)],
                "emergency_contact": None,
                "emergency_phone": None,
                "notes": "",
            }
        )


def benchmark(callable_, iterations: int) -> dict:
    timings: list[float] = []
    for _ in range(iterations):
        started = time.perf_counter()
        callable_()
        timings.append((time.perf_counter() - started) * 1000)
    return {
        "mean": statistics.mean(timings),
        "median": statistics.median(timings),
        "min": min(timings),
        "max": max(timings),
        "iterations": iterations,
    }


def print_benchmark(label: str, result: dict) -> None:
    print(
        f"{label:<38} mean {result['mean']:7.3f} ms | "
        f"median {result['median']:7.3f} ms | "
        f"min {result['min']:6.3f} | max {result['max']:7.3f} "
        f"({result['iterations']} runs)"
    )


def main() -> None:
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "performance-check",
            "DATABASE": os.path.join(
                tempfile.mkdtemp(prefix="employee-perf-"), "perf.db"
            ),
        }
    )

    with app.app_context():
        department_ids = [
            database.create_department(code, name)
            for code, name in [
                ("HR", "Human Resources"),
                ("ENG", "Engineering"),
                ("FIN", "Finance"),
                ("SLS", "Sales"),
                ("MKT", "Marketing"),
                ("OPS", "Operations"),
            ]
        ]

        started = time.perf_counter()
        build_dataset(department_ids)
        insert_seconds = time.perf_counter() - started
        total = database.dashboard_stats()["total_employees"]
        print(f"SQLite {database.get_db().execute('SELECT sqlite_version()').fetchone()[0]}")
        print(f"Inserted {total} employees across {len(department_ids)} departments "
              f"in {insert_seconds:.2f} s\n")

        print_benchmark(
            "list_employees page 1 (15 rows)",
            benchmark(
                lambda: database.list_employees({}, page=1, per_page=15), 200
            ),
        )
        print_benchmark(
            "search q='Employee' (15 rows)",
            benchmark(
                lambda: database.list_employees(
                    {"q": "Employee"}, page=1, per_page=15
                ),
                100,
            ),
        )
        print_benchmark(
            "filter status=Active (15 rows)",
            benchmark(
                lambda: database.list_employees(
                    {"employment_status": "Active"}, page=1, per_page=15
                ),
                100,
            ),
        )
        print_benchmark(
            "filter department_id=2 (15 rows)",
            benchmark(
                lambda: database.list_employees(
                    {"department_id": department_ids[1]}, page=1, per_page=15
                ),
                100,
            ),
        )
        print_benchmark(
            "dashboard_stats()",
            benchmark(database.dashboard_stats, 200),
        )
        print_benchmark(
            "department_distribution()",
            benchmark(database.department_distribution, 200),
        )
        print_benchmark(
            "recent_hires(limit=6)",
            benchmark(lambda: database.recent_hires(limit=6), 200),
        )
        print_benchmark(
            "report_department_rows({})",
            benchmark(lambda: database.report_department_rows({}), 100),
        )
        print_benchmark(
            "report_employment_type_rows({})",
            benchmark(lambda: database.report_employment_type_rows({}), 100),
        )
        print_benchmark(
            "report_employee_rows({}) all 1000",
            benchmark(lambda: database.report_employee_rows({}), 20),
        )

        print("\nQuery plans")
        db = database.get_db()
        plans = [
            (
                "status filter",
                "SELECT * FROM employees WHERE employment_status = ?",
                ("Active",),
            ),
            (
                "department filter",
                "SELECT * FROM employees WHERE department_id = ?",
                (department_ids[1],),
            ),
            (
                "type filter",
                "SELECT * FROM employees WHERE employment_type = ?",
                ("Full-Time",),
            ),
            (
                "hire date range",
                "SELECT * FROM employees WHERE hire_date BETWEEN ? AND ?",
                ("2024-01-01", "2026-12-31"),
            ),
            (
                "default name sort",
                "SELECT * FROM employees ORDER BY last_name COLLATE NOCASE, "
                "first_name COLLATE NOCASE",
                (),
            ),
        ]
        for label, sql, params in plans:
            details = [
                str(dict(row)["detail"])
                for row in db.execute("EXPLAIN QUERY PLAN " + sql, params)
            ]
            print(f"  {label:<20} {' | '.join(details)}")


if __name__ == "__main__":
    main()

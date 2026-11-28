"""Deterministic demo data for the Auspify Task Management App.

Usage:
    python seed_demo.py
    python seed_demo.py --reset

The script is idempotent: rerunning it adds only missing demo records.
``--reset`` drops and recreates all tables first. Demo data is never inserted
automatically when the application starts.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

import database
from app import create_app

DEMO_EMAIL = "demo@auspify.test"
DEMO_PASSWORD = "Demo@12345"
DEMO_NAME = "Demo User"

SECOND_EMAIL = "nimal@auspify.test"
SECOND_NAME = "Nimal Perera"

PROJECTS = [
    ("Internship Portfolio", "Task 06 build, documentation and QA evidence.", "#2563eb"),
    ("Personal Admin", "Bills, appointments and personal errands.", "#0ea5e9"),
    ("Learning", "Courses, reading and deliberate practice.", "#8b5cf6"),
]

SECOND_PROJECTS = [
    ("Office Operations", "Routine team administration and office tasks.", "#12b76a"),
]

TASKS = [
    # title, project, priority, status, due offset, created days ago, completed days ago
    ("Complete Task 06 implementation plan", "Internship Portfolio", "high", "completed", -2, 10, 1),
    ("Build the task list filters", "Internship Portfolio", "high", "in_progress", 0, 4, None),
    ("Write pytest coverage for authentication", "Internship Portfolio", "high", "todo", 1, 3, None),
    ("Draft the QA report", "Internship Portfolio", "medium", "todo", 4, 2, None),
    ("Record the demo walkthrough", "Internship Portfolio", "low", "todo", 9, 1, None),
    ("Update README screenshots", "Internship Portfolio", "medium", "todo", 5, 2, None),
    ("Prepare monthly progress summary", "Internship Portfolio", "medium", "todo", 6, 1, None),
    ("Review weekly goals", "Personal Admin", "medium", "in_progress", 0, 3, None),
    ("Pay the internet bill", "Personal Admin", "high", "todo", -1, 5, None),
    ("Book the dentist appointment", "Personal Admin", "low", "todo", None, 4, None),
    ("Plan the weekend hike", "Personal Admin", "low", "completed", -5, 14, 6),
    ("Archive old project notes", "Personal Admin", "low", "completed", -10, 20, 9),
    ("Clean up the downloads folder", "Personal Admin", "low", "completed", -14, 25, 13),
    ("Set next week's priorities", "Personal Admin", "medium", "todo", 7, 1, None),
    ("Read Flask application factory notes", "Learning", "medium", "completed", -3, 12, 2),
    ("Practise SQL joins", "Learning", "medium", "in_progress", 3, 5, None),
    ("Complete the CSS grid exercise", "Learning", "low", "todo", 7, 3, None),
    ("Summarise the security chapter", "Learning", "high", "todo", 2, 2, None),
    ("Finish the Python testing module", "Learning", "medium", "completed", -9, 18, 8),
    ("Read two chapters of Clean Code", "Learning", "low", "completed", -16, 26, 15),
    ("Review HTTP caching notes", "Learning", "low", "completed", -23, 33, 22),
    ("Practise accessibility checks", "Learning", "medium", "completed", -30, 40, 29),
    ("Write a short reflection", "Learning", "low", "completed", -37, 47, 36),
    ("Plan the next learning sprint", "Learning", "medium", "completed", -44, 54, 43),
]

SECOND_TASKS = [
    ("Prepare quarterly report", "Office Operations", "high", "in_progress", 2, 6, None),
    ("Schedule team sync", "Office Operations", "medium", "todo", 0, 2, None),
    ("Order office supplies", "Office Operations", "low", "todo", 4, 3, None),
    ("Review budget spreadsheet", "Office Operations", "high", "completed", -3, 12, 2),
    ("Update employee handbook", "Office Operations", "medium", "todo", 10, 5, None),
    ("Plan onboarding session", "Office Operations", "medium", "completed", -8, 20, 7),
]

DESCRIPTIONS = {
    "Complete Task 06 implementation plan": "Document the approved scope, the PDF mismatch and the implementation stages.",
    "Build the task list filters": "Implement search, status, priority, project and deadline filters with sorting and pagination.",
    "Write pytest coverage for authentication": "Cover registration, login, logout, CSRF, safe redirects and session handling.",
    "Draft the QA report": "Record the automated suite, browser checks, screenshots and known limitations.",
    "Record the demo walkthrough": "Show the dashboard, task lifecycle, projects and reports in a short screen recording.",
    "Update README screenshots": "Capture fresh screenshots at desktop, tablet and mobile widths.",
    "Prepare monthly progress summary": "Summarise completed work, open risks and next month's priorities.",
    "Review weekly goals": "Check progress against the week's three main outcomes.",
    "Pay the internet bill": "Use the saved payment method and keep the receipt.",
    "Book the dentist appointment": "Call the clinic and confirm a morning slot.",
    "Plan the weekend hike": "Check the weather, route and transport.",
    "Archive old project notes": "Move finished notes into the archive folder.",
    "Clean up the downloads folder": "Remove installers and duplicate documents.",
    "Set next week's priorities": "Pick three outcomes and block focus time.",
    "Read Flask application factory notes": "Focus on configuration, teardown and testing hooks.",
    "Practise SQL joins": "Work through inner, left and self joins with small examples.",
    "Complete the CSS grid exercise": "Rebuild a dashboard layout using named grid areas.",
    "Summarise the security chapter": "Capture CSRF, XSS, SQL injection and session risks.",
    "Finish the Python testing module": "Complete the fixture and parametrisation exercises.",
    "Read two chapters of Clean Code": "Take notes on naming and small functions.",
    "Review HTTP caching notes": "Summarise Cache-Control, ETag and no-store behaviour.",
    "Practise accessibility checks": "Run keyboard and contrast checks on the task pages.",
    "Write a short reflection": "Record what worked and what to improve next sprint.",
    "Plan the next learning sprint": "Choose one backend and one front-end topic.",
    "Prepare quarterly report": "Collect the team's completed work and open items.",
    "Schedule team sync": "Find a slot that works for the whole team.",
    "Order office supplies": "Check stock levels before ordering.",
    "Review budget spreadsheet": "Confirm the monthly totals and flag variances.",
    "Update employee handbook": "Refresh the remote-work and leave sections.",
    "Plan onboarding session": "Prepare the agenda and welcome pack.",
}


def _ensure_user(email: str, name: str) -> int:
    existing = database.get_user_by_email(email)
    if existing:
        return int(existing["id"])
    return database.create_user(
        name, email, generate_password_hash(DEMO_PASSWORD)
    )


def _ensure_projects(user_id: int, projects: list[tuple[str, str, str]]) -> dict[str, int]:
    existing = {
        project["name"]: int(project["id"])
        for project in database.list_projects(user_id, include_archived=True)
    }
    mapping = dict(existing)
    for name, description, color in projects:
        if name in mapping:
            continue
        mapping[name] = database.create_project(
            user_id,
            {"name": name, "description": description, "color": color},
        )
    return mapping


def _seed_tasks(
    user_id: int,
    project_ids: dict[str, int],
    tasks: list[tuple],
) -> int:
    existing = database.get_db().execute(
        "SELECT COUNT(*) AS total FROM tasks WHERE user_id = ?", (user_id,)
    ).fetchone()
    if int(existing["total"]) > 0:
        return 0

    created = 0
    now = datetime.now(timezone.utc)
    for title, project_name, priority, status, due_offset, created_days, completed_days in tasks:
        due_date = (
            (date.today() + timedelta(days=due_offset)).isoformat()
            if due_offset is not None
            else None
        )
        task_id = database.create_task(
            user_id,
            {
                "title": title,
                "description": DESCRIPTIONS.get(title, ""),
                "project_id": project_ids.get(project_name),
                "priority": priority,
                "status": status,
                "due_date": due_date,
            },
        )
        created_at = now - timedelta(days=created_days)
        completed_at = (
            now - timedelta(days=completed_days)
            if completed_days is not None
            else None
        )
        updated_at = completed_at or now
        with database.transaction() as db:
            db.execute(
                "UPDATE tasks SET created_at = ?, updated_at = ?, completed_at = ? "
                "WHERE id = ? AND user_id = ?",
                (
                    created_at.strftime(database.DATETIME_FORMAT),
                    updated_at.strftime(database.DATETIME_FORMAT),
                    completed_at.strftime(database.DATETIME_FORMAT)
                    if completed_at is not None
                    else None,
                    task_id,
                    user_id,
                ),
            )
        created += 1
    return created


def seed(reset: bool = False, app=None) -> dict:
    app = app or create_app()
    with app.app_context():
        if reset:
            database.reset_database()

        demo_id = _ensure_user(DEMO_EMAIL, DEMO_NAME)
        demo_projects = _ensure_projects(demo_id, PROJECTS)
        demo_tasks = _seed_tasks(demo_id, demo_projects, TASKS)

        second_id = _ensure_user(SECOND_EMAIL, SECOND_NAME)
        second_projects = _ensure_projects(second_id, SECOND_PROJECTS)
        second_tasks = _seed_tasks(second_id, second_projects, SECOND_TASKS)

        return {
            "demo_user": demo_id,
            "demo_tasks": demo_tasks,
            "second_user": second_id,
            "second_tasks": second_tasks,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Auspify Tasks demo data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate all tables before seeding.",
    )
    args = parser.parse_args()
    summary = seed(reset=args.reset)
    print("Auspify Tasks demo data ready.")
    print(f"  Demo account: {DEMO_EMAIL} / {DEMO_PASSWORD}")
    print(f"  Second account: {SECOND_EMAIL} / {DEMO_PASSWORD}")
    print(
        "  Tasks created: "
        f"{summary['demo_tasks']} + {summary['second_tasks']} "
        "(existing data was left untouched for users who already had tasks)."
    )


if __name__ == "__main__":
    main()

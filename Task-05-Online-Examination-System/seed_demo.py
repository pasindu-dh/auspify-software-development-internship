"""Deterministic demo data for the Auspify Online Examination System.

Usage:
    python seed_demo.py
    python seed_demo.py --reset

The script is idempotent: rerunning it adds only missing demo records.  The
``--reset`` flag drops and recreates all application tables first.  Demo data
is never inserted automatically when the application starts.
"""

from __future__ import annotations

import argparse
from datetime import timedelta

from werkzeug.security import generate_password_hash

import database
from app import create_app

ADMIN_EMAIL = "admin@auspify.test"
ADMIN_PASSWORD = "Admin@12345"
ADMIN_NAME = "Auspify Administrator"
STUDENT_PASSWORD = "Student@12345"

STUDENTS = [
    ("Nimal Perera", "nimal.perera@student.test"),
    ("Sanduni Silva", "sanduni.silva@student.test"),
    ("Kasun Fernando", "kasun.fernando@student.test"),
    ("Amaya Jayasinghe", "amaya.jayasinghe@student.test"),
    ("Dilan Wickramasinghe", "dilan.wickramasinghe@student.test"),
    ("Ishara Senanayake", "ishara.senanayake@student.test"),
    ("Tharindu Bandara", "tharindu.bandara@student.test"),
    ("Nadeesha Weerasinghe", "nadeesha.weerasinghe@student.test"),
    ("Ruwan Pathirana", "ruwan.pathirana@student.test"),
    ("Hasini Karunaratne", "hasini.karunaratne@student.test"),
]

EXAMS = [
    {
        "key": "python",
        "title": "Python Programming Fundamentals",
        "description": (
            "Test your understanding of Python syntax, data types, control "
            "flow, functions and common built-in behaviour."
        ),
        "duration": 20,
        "pass_mark": 60,
        "from_days": -7,
        "until_days": 21,
        "status": "published",
        "questions": [
            ("Which keyword defines a function in Python?", "def", "func", "lambda", "define", "A", 2),
            ("Which type stores true or false values?", "int", "bool", "str", "list", "B", 2),
            ("What does len('Auspify') return?", "6", "7", "8", "5", "B", 2),
            ("Which symbol starts a single-line comment in Python?", "//", "#", "--", "/*", "B", 2),
            ("Which data structure is ordered and mutable?", "tuple", "set", "list", "frozenset", "C", 2),
            ("What is the result of 10 // 3?", "3", "3.33", "4", "1", "A", 2),
        ],
    },
    {
        "key": "web",
        "title": "Web Development Essentials",
        "description": (
            "A practical check of HTML structure, CSS layout, responsive "
            "design and basic HTTP concepts."
        ),
        "duration": 30,
        "pass_mark": 50,
        "from_days": -2,
        "until_days": 14,
        "status": "published",
        "questions": [
            ("Which HTML element contains the main page content?", "<main>", "<body>", "<section>", "<head>", "B", 2),
            ("Which CSS property controls text size?", "font-style", "font-size", "text-weight", "line-height", "B", 2),
            ("What does HTTP status 404 mean?", "Server error", "Not found", "Forbidden", "Redirect", "B", 2),
            ("Which Bootstrap class creates a responsive table wrapper?", "table-fluid", "table-responsive", "table-scroll", "table-wrap", "B", 2),
            ("Which CSS unit is relative to the root font size?", "px", "em", "rem", "vh", "C", 2),
            ("Which method sends form data without exposing it in the URL?", "GET", "POST", "HEAD", "TRACE", "B", 2),
        ],
    },
    {
        "key": "database",
        "title": "Database Design Concepts",
        "description": (
            "An upcoming examination covering tables, keys, relationships, "
            "normalisation and SQL query basics."
        ),
        "duration": 25,
        "pass_mark": 60,
        "from_days": 2,
        "until_days": 9,
        "status": "published",
        "questions": [
            ("Which key uniquely identifies a row?", "Foreign key", "Primary key", "Candidate index", "Check key", "B", 2),
            ("Which SQL command retrieves rows?", "SELECT", "INSERT", "UPDATE", "DELETE", "A", 2),
            ("What does a foreign key enforce?", "A unique column", "A relationship to another table", "A sorted result", "A password rule", "B", 2),
            ("Which normal form removes repeating groups?", "First normal form", "Second normal form", "Third normal form", "Fourth normal form", "A", 2),
            ("Which join returns only matching rows?", "LEFT JOIN", "RIGHT JOIN", "INNER JOIN", "FULL JOIN", "C", 2),
            ("What does an index primarily improve?", "Write safety", "Query speed", "Password length", "Table colour", "B", 2),
        ],
    },
    {
        "key": "security",
        "title": "Information Security Basics",
        "description": (
            "A closed examination on authentication, secure coding, CSRF, "
            "password storage and common web risks."
        ),
        "duration": 15,
        "pass_mark": 50,
        "from_days": -45,
        "until_days": -20,
        "status": "closed",
        "questions": [
            ("What should happen to passwords before storage?", "Encrypt with a reversible key", "Hash with a slow salted algorithm", "Store as plain text", "Base64 encode", "B", 2),
            ("Which attack tricks a logged-in user into sending a request?", "SQL injection", "CSRF", "XSS", "Clickjacking", "B", 2),
            ("Which practice prevents SQL injection?", "String concatenation", "Bound parameters", "Hiding the database name", "Disabling errors", "B", 2),
            ("What does HTTPS protect in transit?", "Only images", "Confidentiality and integrity", "Password length", "Database indexes", "B", 2),
            ("Which header helps stop MIME sniffing?", "X-Frame-Options", "X-Content-Type-Options", "Referrer-Policy", "Cache-Control", "B", 2),
            ("Why rotate a session identifier after login?", "To save memory", "To prevent session fixation", "To improve CSS", "To compress cookies", "B", 2),
        ],
    },
    {
        "key": "flask",
        "title": "Advanced Flask API Design",
        "description": (
            "A draft examination on Flask application factories, validation, "
            "transactions and API error handling."
        ),
        "duration": 40,
        "pass_mark": 70,
        "from_days": 10,
        "until_days": 17,
        "status": "draft",
        "questions": [
            ("Which function creates a Flask application?", "create_app()", "new Flask()", "Flask.start()", "app.init()", "A", 2),
            ("Where should database SQL live in this project?", "Templates", "Routes", "database.py", "CSS", "C", 2),
            ("Which response code means the client is not authorised?", "400", "401", "403", "404", "C", 2),
            ("Which context manager starts an immediate SQLite transaction?", "transaction()", "connect()", "commit()", "cursor()", "A", 2),
            ("Which file holds pure validation helpers?", "app.py", "validators.py", "seed_demo.py", "style.css", "B", 2),
            ("What does a 500 handler avoid exposing?", "The page title", "Internal tracebacks and paths", "CSS colours", "The login link", "B", 2),
        ],
    },
]

# (student index, exam key, correct answers, days ago, hours ago, submission type)
ATTEMPTS = [
    (0, "python", 6, 6, 2, "manual"),
    (1, "python", 5, 5, 3, "manual"),
    (2, "python", 4, 4, 4, "manual"),
    (3, "python", 3, 3, 1, "manual"),
    (4, "python", 5, 2, 5, "manual"),
    (5, "python", 6, 1, 2, "manual"),
    (0, "web", 4, 1, 20, "manual"),
    (1, "web", 2, 1, 15, "manual"),
    (6, "web", 5, 0, 10, "manual"),
    (7, "web", 3, 0, 6, "manual"),
    (8, "web", 6, 0, 3, "manual"),
    (0, "security", 4, 40, 3, "manual"),
    (2, "security", 2, 36, 4, "manual"),
    (3, "security", 5, 32, 2, "manual"),
    (4, "security", 3, 28, 5, "auto"),
    (5, "security", 6, 25, 1, "manual"),
]


def _format(value):
    return database.format_utc(value)


def _wrong_letter(correct: str) -> str:
    for letter in database.OPTION_LETTERS:
        if letter != correct:
            return letter
    return "A"


def _answers_for(questions: list[dict], correct_count: int) -> dict[int, str]:
    answers: dict[int, str] = {}
    for index, question in enumerate(questions):
        if index < correct_count:
            answers[int(question["id"])] = question["correct_option"]
        else:
            answers[int(question["id"])] = _wrong_letter(question["correct_option"])
    return answers


def _get_or_create_user(full_name: str, email: str, password: str, role: str) -> tuple[int, bool]:
    existing = database.get_user_by_email(email)
    if existing:
        return int(existing["id"]), False
    user_id = database.create_user(
        full_name,
        email,
        generate_password_hash(password),
        role=role,
    )
    return user_id, True


def seed_demo_data(reset: bool = False, now=None) -> dict:
    """Insert deterministic demo data and return added/skipped counts."""
    now = now or database.utc_now()
    if reset:
        database.reset_database()

    counts = {
        "users_added": 0,
        "users_skipped": 0,
        "exams_added": 0,
        "exams_skipped": 0,
        "questions_added": 0,
        "questions_skipped": 0,
        "attempts_added": 0,
        "attempts_skipped": 0,
    }

    admin_id, created = _get_or_create_user(
        ADMIN_NAME, ADMIN_EMAIL, ADMIN_PASSWORD, "admin"
    )
    if created:
        counts["users_added"] += 1
    else:
        counts["users_skipped"] += 1

    student_ids: list[int] = []
    for name, email in STUDENTS:
        user_id, created = _get_or_create_user(
            name, email, STUDENT_PASSWORD, "student"
        )
        student_ids.append(user_id)
        if created:
            counts["users_added"] += 1
        else:
            counts["users_skipped"] += 1

    exam_ids: dict[str, int] = {}
    for exam_def in EXAMS:
        existing = database.get_exam_by_title(exam_def["title"])
        if existing:
            exam_ids[exam_def["key"]] = int(existing["id"])
            counts["exams_skipped"] += 1
            counts["questions_skipped"] += len(exam_def["questions"])
            continue

        created_at = _format(
            now
            + timedelta(
                days=(exam_def["from_days"] - 3)
                if exam_def["from_days"] < 0
                else -1
            )
        )
        exam_id = database.create_exam(
            {
                "title": exam_def["title"],
                "description": exam_def["description"],
                "duration_minutes": exam_def["duration"],
                "pass_mark_percent": exam_def["pass_mark"],
                "available_from": _format(
                    now + timedelta(days=exam_def["from_days"])
                ),
                "available_until": _format(
                    now + timedelta(days=exam_def["until_days"])
                ),
            },
            admin_id,
            created_at=created_at,
        )
        exam_ids[exam_def["key"]] = exam_id
        counts["exams_added"] += 1

        for position, question in enumerate(exam_def["questions"], start=1):
            prompt, option_a, option_b, option_c, option_d, correct, marks = question
            database.create_question(
                exam_id,
                {
                    "question_text": prompt,
                    "option_a": option_a,
                    "option_b": option_b,
                    "option_c": option_c,
                    "option_d": option_d,
                    "correct_option": correct,
                    "marks": marks,
                    "position": position,
                },
            )
            counts["questions_added"] += 1

        if exam_def["status"] == "published":
            publish_time = (
                now + timedelta(days=exam_def["from_days"] - 1)
                if exam_def["from_days"] < 0
                else now
            )
            database.publish_exam(exam_id, now=publish_time)
        elif exam_def["status"] == "closed":
            publish_time = now + timedelta(days=exam_def["from_days"] - 1)
            database.publish_exam(exam_id, now=publish_time)

    # Historical attempts.  Exams are published before these are inserted.
    for student_index, exam_key, correct_count, days_ago, hours_ago, submission_type in ATTEMPTS:
        exam = database.get_exam_by_title(
            next(item["title"] for item in EXAMS if item["key"] == exam_key)
        )
        if not exam:
            continue
        user_id = student_ids[student_index]
        if database.get_user_attempt(int(exam["id"]), user_id):
            counts["attempts_skipped"] += 1
            continue
        questions = database.list_questions(int(exam["id"]))
        started = now - timedelta(days=days_ago, hours=hours_ago)
        duration = int(exam["duration_minutes"])
        submitted = started + timedelta(minutes=max(1, duration - 2))
        if submission_type == "auto":
            submitted = started + timedelta(minutes=duration)
        database.create_completed_attempt(
            int(exam["id"]),
            user_id,
            _answers_for(questions, correct_count),
            _format(started),
            _format(submitted),
            submission_type=submission_type,
        )
        counts["attempts_added"] += 1

    # Close the historical security examination after its attempts.
    security = database.get_exam_by_title("Information Security Basics")
    if security and security["status"] == "published":
        database.close_exam(
            int(security["id"]), now=now + timedelta(days=-19)
        )

    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Task 05 demo data.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate all tables before seeding.",
    )
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        counts = seed_demo_data(reset=args.reset)
        print("Auspify Exams demo data")
        print("-" * 48)
        print(f"Database: {app.config['DATABASE']}")
        for key, value in counts.items():
            print(f"{key:<20} {value}")
        print("-" * 48)
        print(f"Admin login:   {ADMIN_EMAIL} / {ADMIN_PASSWORD}")
        print(f"Student login: {STUDENTS[0][1]} / {STUDENT_PASSWORD}")
        print("All student accounts use the same demo password.")
        print("Demo credentials are for local demonstration only.")


if __name__ == "__main__":
    main()

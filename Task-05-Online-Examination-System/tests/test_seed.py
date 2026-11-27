from werkzeug.security import check_password_hash

import database
from seed_demo import (
    ADMIN_EMAIL,
    ADMIN_PASSWORD,
    STUDENT_PASSWORD,
    seed_demo_data,
)


def test_seed_does_not_run_on_application_startup(app_ctx, db):
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM exams").fetchone()[0] == 0


def test_seed_creates_expected_counts(app_ctx, db):
    counts = seed_demo_data()
    assert counts["users_added"] == 11
    assert counts["exams_added"] == 5
    assert counts["questions_added"] == 30
    assert counts["attempts_added"] == 16

    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 11
    assert db.execute("SELECT COUNT(*) FROM exams").fetchone()[0] == 5
    assert db.execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 30
    assert db.execute("SELECT COUNT(*) FROM attempts").fetchone()[0] == 16


def test_seed_is_idempotent(app_ctx, db):
    seed_demo_data()
    before = {
        table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("users", "exams", "questions", "attempts")
    }
    counts = seed_demo_data()
    assert counts["users_added"] == 0
    assert counts["exams_added"] == 0
    assert counts["questions_added"] == 0
    assert counts["attempts_added"] == 0
    after = {
        table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("users", "exams", "questions", "attempts")
    }
    assert before == after


def test_seed_reset_restores_clean_state(app_ctx, db):
    seed_demo_data()
    database.create_user("Extra User", "extra@example.com", "x" * 40)
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 12
    counts = seed_demo_data(reset=True)
    assert counts["users_added"] == 11
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 11
    assert db.execute(
        "SELECT COUNT(*) FROM users WHERE email = 'extra@example.com'"
    ).fetchone()[0] == 0


def test_demo_credentials_and_roles(app_ctx, db):
    seed_demo_data()
    admin = database.get_user_by_email(ADMIN_EMAIL)
    student = database.get_user_by_email("nimal.perera@student.test")
    assert admin["role"] == "admin"
    assert student["role"] == "student"
    assert check_password_hash(admin["password_hash"], ADMIN_PASSWORD)
    assert check_password_hash(student["password_hash"], STUDENT_PASSWORD)


def test_seed_contains_no_plaintext_passwords(app_ctx, db):
    seed_demo_data()
    rows = db.execute(
        "SELECT email, password_hash FROM users"
    ).fetchall()
    for row in rows:
        assert row["password_hash"] != ADMIN_PASSWORD
        assert row["password_hash"] != STUDENT_PASSWORD
        assert row["password_hash"].startswith(("scrypt:", "pbkdf2:"))


def test_seed_exam_statuses_and_questions(app_ctx, db):
    seed_demo_data()
    statuses = {
        row["title"]: row["status"]
        for row in db.execute("SELECT title, status FROM exams").fetchall()
    }
    assert statuses["Python Programming Fundamentals"] == "published"
    assert statuses["Web Development Essentials"] == "published"
    assert statuses["Database Design Concepts"] == "published"
    assert statuses["Information Security Basics"] == "closed"
    assert statuses["Advanced Flask API Design"] == "draft"

    for row in db.execute(
        "SELECT exam_id, COUNT(*) AS count FROM questions GROUP BY exam_id"
    ).fetchall():
        assert row["count"] == 6

    closed = database.get_exam_by_title("Information Security Basics")
    assert closed["closed_at"] is not None


def test_seed_contains_a_completed_auto_submission(app_ctx, db):
    seed_demo_data()
    row = db.execute(
        """
        SELECT COUNT(*) AS count FROM attempts
        WHERE submission_type = 'auto' AND status = 'submitted'
        """
    ).fetchone()
    assert row["count"] >= 1


def test_seed_scores_are_consistent(app_ctx, db):
    seed_demo_data()
    rows = db.execute(
        "SELECT * FROM attempts WHERE status = 'submitted'"
    ).fetchall()
    assert len(rows) == 16
    for row in rows:
        expected = database.decimal_percentage(row["score"], row["total_marks"])
        assert row["percentage"] == expected
        assert row["passed"] in (0, 1)
        assert row["score"] <= row["total_marks"]


def test_seeded_users_can_log_in(client, app_ctx, submit, page_text):
    seed_demo_data()
    response = submit(
        "/login",
        {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Examination control centre" in page_text(response)

    with client.session_transaction() as session:
        session.clear()
    response = submit(
        "/login",
        {
            "email": "nimal.perera@student.test",
            "password": STUDENT_PASSWORD,
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Student examination workspace" in page_text(response)


def test_seed_attempts_belong_to_their_exam_windows(app_ctx, db):
    seed_demo_data()
    rows = db.execute(
        """
        SELECT a.started_at, a.submitted_at, e.available_from,
               e.available_until
        FROM attempts a JOIN exams e ON e.id = a.exam_id
        """
    ).fetchall()
    for row in rows:
        if row["available_from"]:
            assert row["started_at"] >= row["available_from"]
        if row["available_until"]:
            assert row["started_at"] < row["available_until"]
        assert row["submitted_at"] >= row["started_at"]

import sqlite3
from datetime import timedelta

import pytest
from werkzeug.security import check_password_hash

import database

STUDENT_PASSWORD = "Student@12345"


def test_schema_creates_tables_indexes_and_foreign_keys(app_ctx, db):
    tables = {
        row["name"]
        for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }
    assert {"users", "exams", "questions", "attempts", "attempt_answers"} <= tables
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1

    indexes = {
        row["name"]
        for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index'"
        )
    }
    assert "idx_users_email_unique" in indexes
    assert "idx_attempts_user_exam_unique" in indexes
    assert "idx_questions_exam_position" in indexes

    database.init_db()
    assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def test_safe_user_lookup_hides_hash_but_credentials_include_it(student):
    safe = database.get_user_by_id(student["id"])
    assert "password_hash" not in safe

    credentials = database.get_user_by_email(student["email"])
    assert credentials["password_hash"] != STUDENT_PASSWORD
    assert check_password_hash(credentials["password_hash"], STUDENT_PASSWORD)


def test_duplicate_email_is_case_insensitive(make_user):
    make_user(email="Same.Person@Example.com")
    with pytest.raises(database.DuplicateRecordError) as error:
        make_user(email="same.person@example.com")
    assert error.value.field == "email"


def test_invalid_role_is_rejected(app_ctx, make_user):
    with pytest.raises(database.BusinessRuleError):
        database.create_user(
            "Bad Role",
            "bad.role@example.com",
            "x" * 30,
            role="superuser",
        )


def test_exam_schedule_requires_both_or_neither(admin):
    with pytest.raises(database.BusinessRuleError):
        database.create_exam(
            {
                "title": "Invalid Schedule",
                "description": "",
                "duration_minutes": 20,
                "pass_mark_percent": 50,
                "available_from": "2026-01-01 09:00:00",
                "available_until": None,
            },
            admin["id"],
        )


def test_exam_lifecycle_sets_status_timestamps(clock, make_exam):
    exam_id = make_exam(status="draft", questions=1)
    assert database.get_exam(exam_id)["status"] == "draft"

    database.publish_exam(exam_id, now=clock.now)
    published = database.get_exam(exam_id)
    assert published["status"] == "published"
    assert published["published_at"] == database.format_utc(clock.now)
    assert published["closed_at"] is None

    database.close_exam(exam_id, now=clock.now)
    closed = database.get_exam(exam_id)
    assert closed["status"] == "closed"
    assert closed["closed_at"] == database.format_utc(clock.now)


def test_publish_requires_at_least_one_question(make_exam):
    exam_id = make_exam(status="draft", questions=0)
    with pytest.raises(database.BusinessRuleError):
        database.publish_exam(exam_id)


def test_question_position_must_be_unique(make_exam):
    exam_id = make_exam(status="draft", questions=1)
    with pytest.raises(database.DuplicateRecordError) as error:
        database.create_question(
            exam_id,
            {
                "question_text": "Another question with the same position?",
                "option_a": "A",
                "option_b": "B",
                "option_c": "C",
                "option_d": "D",
                "correct_option": "A",
                "marks": 1,
                "position": 1,
            },
        )
    assert error.value.field == "position"


def test_question_options_must_be_distinct(make_exam):
    exam_id = make_exam(status="draft", questions=0)
    with pytest.raises(database.BusinessRuleError):
        database.create_question(
            exam_id,
            {
                "question_text": "Which repeated option will fail validation?",
                "option_a": "Same",
                "option_b": "Same",
                "option_c": "Other",
                "option_d": "Different",
                "correct_option": "A",
                "marks": 1,
                "position": 1,
            },
        )


def test_one_attempt_per_student_and_exam(published_exam, student):
    first, first_created = database.start_attempt(
        published_exam, student["id"]
    )
    second, second_created = database.start_attempt(
        published_exam, student["id"]
    )
    assert first == second
    assert first_created is True
    assert second_created is False


def test_cannot_start_draft_exam(draft_exam, student):
    with pytest.raises(database.BusinessRuleError):
        database.start_attempt(draft_exam, student["id"])


def test_start_attempt_clamps_to_window_end(
    clock, admin, student
):
    now = clock.now
    exam_id = database.create_exam(
        {
            "title": "Short Window Examination",
            "description": "",
            "duration_minutes": 60,
            "pass_mark_percent": 50,
            "available_from": database.format_utc(now - timedelta(minutes=5)),
            "available_until": database.format_utc(now + timedelta(minutes=10)),
        },
        admin["id"],
    )
    database.create_question(
        exam_id,
        {
            "question_text": "A question to make the examination valid?",
            "option_a": "A",
            "option_b": "B",
            "option_c": "C",
            "option_d": "D",
            "correct_option": "A",
            "marks": 1,
            "position": 1,
        },
    )
    database.publish_exam(exam_id, now=now)
    attempt_id, _ = database.start_attempt(exam_id, student["id"], now=now)
    attempt = database.get_attempt(attempt_id)
    assert attempt["expires_at"] == database.format_utc(now + timedelta(minutes=10))


def test_score_answers_all_correct_mixed_and_unanswered():
    questions = [
        {"id": 1, "correct_option": "A", "marks": 2},
        {"id": 2, "correct_option": "B", "marks": 3},
        {"id": 3, "correct_option": "C", "marks": 5},
    ]
    all_correct = database.score_answers(
        questions, {1: "A", 2: "B", 3: "C"}
    )
    assert all_correct["score"] == 10
    assert all_correct["correct_count"] == 3
    assert all_correct["percentage"] == 100.0

    mixed = database.score_answers(questions, {1: "A", 2: "D", 3: "C"})
    assert mixed["score"] == 7
    assert mixed["correct_count"] == 2
    assert mixed["percentage"] == 70.0

    unanswered = database.score_answers(questions, {1: "A"})
    assert unanswered["score"] == 2
    assert unanswered["correct_count"] == 1
    assert unanswered["total_questions"] == 3
    assert unanswered["percentage"] == 20.0


def test_score_answers_treats_invalid_option_as_unanswered():
    result = database.score_answers(
        [{"id": 1, "correct_option": "A", "marks": 5}],
        {1: "Z"},
    )
    assert result["score"] == 0
    assert result["correct_count"] == 0
    assert result["rows"][0]["selected_option"] is None


def test_decimal_percentage_rounding_half_up():
    assert database.decimal_percentage(2, 3) == 66.7
    assert database.decimal_percentage(1, 6) == 16.7
    assert database.decimal_percentage(1, 8) == 12.5
    assert database.decimal_percentage(1, 16) == 6.3
    assert database.decimal_percentage(0, 0) == 0.0


def test_pass_check_uses_exact_integer_arithmetic():
    assert database.is_passed(6, 10, 60) is True
    assert database.is_passed(5, 10, 60) is False
    assert database.is_passed(2, 3, 66) is True
    assert database.is_passed(2, 3, 67) is False


def test_transaction_rolls_back_on_exception(app_ctx):
    db = database.get_db()
    before = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    with pytest.raises(RuntimeError):
        with database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO users (full_name, email, password_hash)
                VALUES ('Rollback User', 'rollback@example.com', ?)
                """,
                ("x" * 40,),
            )
            raise RuntimeError("roll back")
    after = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assert before == after


def test_reset_database_clears_all_tables(app_ctx, make_user):
    make_user()
    database.reset_database()
    assert database.get_db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    assert database.get_db().execute("SELECT COUNT(*) FROM exams").fetchone()[0] == 0


def test_get_exam_by_title_is_case_insensitive(make_exam):
    exam_id = make_exam()
    found = database.get_exam_by_title(
        database.get_exam(exam_id)["title"].upper()
    )
    assert found["id"] == exam_id


def test_attempt_answers_cascade_when_attempt_deleted(
    published_exam, student, make_submitted_attempt, db
):
    attempt_id = make_submitted_attempt(published_exam, student["id"])
    assert db.execute(
        "SELECT COUNT(*) FROM attempt_answers WHERE attempt_id = ?",
        (attempt_id,),
    ).fetchone()[0] > 0
    db.execute("DELETE FROM attempts WHERE id = ?", (attempt_id,))
    assert db.execute(
        "SELECT COUNT(*) FROM attempt_answers WHERE attempt_id = ?",
        (attempt_id,),
    ).fetchone()[0] == 0


def test_question_with_answers_cannot_be_deleted_from_database(
    published_exam, student, make_submitted_attempt, db
):
    attempt_id = make_submitted_attempt(published_exam, student["id"])
    question_id = db.execute(
        "SELECT question_id FROM attempt_answers WHERE attempt_id = ? LIMIT 1",
        (attempt_id,),
    ).fetchone()[0]
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM questions WHERE id = ?", (question_id,))


def test_exam_with_attempt_cannot_be_deleted(
    published_exam, student, make_attempt
):
    make_attempt(published_exam, student["id"])
    with pytest.raises(database.BusinessRuleError):
        database.delete_exam(published_exam)


def test_edit_and_question_changes_are_locked_after_attempt(
    published_exam, student, make_attempt
):
    make_attempt(published_exam, student["id"])
    with pytest.raises(database.BusinessRuleError):
        database.update_exam(
            published_exam,
            {
                "title": "Changed after attempt",
                "description": "",
                "duration_minutes": 20,
                "pass_mark_percent": 50,
                "available_from": None,
                "available_until": None,
            },
        )
    with pytest.raises(database.BusinessRuleError):
        database.create_question(
            published_exam,
            {
                "question_text": "Late question after attempt?",
                "option_a": "A",
                "option_b": "B",
                "option_c": "C",
                "option_d": "D",
                "correct_option": "A",
                "marks": 1,
                "position": 3,
            },
        )


def test_finalize_expired_attempt_marks_auto_submission(
    clock, published_exam, student, make_attempt
):
    attempt_id = make_attempt(published_exam, student["id"], now=clock.now)
    clock.advance(minutes=21)
    assert database.finalize_expired_attempts(clock.now) == 1
    attempt = database.get_attempt(attempt_id)
    assert attempt["status"] == "submitted"
    assert attempt["submission_type"] == "auto"
    assert attempt["submitted_at"] == attempt["expires_at"]


def test_save_after_expiry_is_rejected(
    clock, published_exam, student, make_attempt
):
    attempt_id = make_attempt(published_exam, student["id"], now=clock.now)
    clock.advance(minutes=21)
    with pytest.raises(database.BusinessRuleError) as error:
        database.save_attempt_answers(
            attempt_id, student["id"], {}, now=clock.now
        )
    assert error.value.field == "expired"


def test_submit_within_grace_uses_posted_answers(
    clock, published_exam, student, make_attempt, answers_for
):
    attempt_id = make_attempt(published_exam, student["id"], now=clock.now)
    clock.advance(minutes=20, seconds=5)
    answers = answers_for(published_exam)
    result = database.submit_attempt(
        attempt_id, student["id"], answers=answers, now=clock.now
    )
    assert result["auto"] is False
    assert result["score"] == result["total_marks"]


def test_submit_after_grace_scores_persisted_answers_only(
    clock, published_exam, student, make_attempt, answers_for
):
    attempt_id = make_attempt(published_exam, student["id"], now=clock.now)
    questions = database.list_questions(published_exam)
    first_correct = {
        int(questions[0]["id"]): questions[0]["correct_option"]
    }
    database.save_attempt_answers(
        attempt_id, student["id"], first_correct, now=clock.now
    )
    clock.advance(minutes=20, seconds=30)
    all_correct = answers_for(published_exam)
    result = database.submit_attempt(
        attempt_id, student["id"], answers=all_correct, now=clock.now
    )
    assert result["auto"] is True
    assert result["score"] == int(questions[0]["marks"])
    assert result["score"] < result["total_marks"]


def test_user_attempt_stats_count_only_submitted(
    make_exam, student, make_submitted_attempt, make_attempt
):
    first_exam = make_exam(status="published", questions=2)
    second_exam = make_exam(status="published", questions=2)
    make_submitted_attempt(first_exam, student["id"])
    make_attempt(second_exam, student["id"])
    stats = database.get_user_attempt_stats(student["id"])
    assert stats["total_attempts"] == 1
    assert stats["passed_attempts"] == 1


def test_list_exams_search_status_sort_and_pagination(make_exam):
    make_exam(status="draft", questions=0)
    make_exam(status="published", questions=1)
    make_exam(status="published", questions=3)

    rows, total = database.list_exams(
        {"q": "Test Examination", "status": "published", "sort": "questions", "order": "desc"},
        page=1,
        per_page=1,
    )
    assert total == 2
    assert len(rows) == 1
    assert rows[0]["question_count"] == 3


def test_utc_to_local_input_round_trip():
    utc_value = "2026-11-27 12:30:00"
    local_input = database.utc_to_local_input(utc_value)
    converted = database.local_input_to_utc(local_input)
    assert converted == utc_value

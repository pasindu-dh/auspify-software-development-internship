import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

import database


def _attempt_id_from_response(response) -> int:
    location = response.headers["Location"]
    match = re.search(r"/attempts/(\d+)", location)
    assert match, location
    return int(match.group(1))


def test_student_exam_list_shows_published_and_attempt_state(
    client, login_student, published_exam, page_text
):
    login_student()
    text = page_text(client.get("/exams"))
    exam = database.get_exam(published_exam)
    assert exam["title"] in text
    assert "Start exam" in text


def test_start_attempt_creates_attempt_with_expiry(
    client, login_student, submit, published_exam, student, clock
):
    login_student()
    response = submit(f"/exams/{published_exam}/start")
    assert response.status_code == 302
    attempt_id = _attempt_id_from_response(response)
    attempt = database.get_attempt(attempt_id)
    assert attempt["user_id"] == student["id"]
    assert attempt["status"] == "in_progress"
    assert attempt["expires_at"] == database.format_utc(
        clock.now + timedelta(minutes=attempt["duration_minutes"])
    )


def test_duplicate_start_resumes_existing_attempt(
    client, login_student, submit, published_exam, student
):
    login_student()
    first = submit(f"/exams/{published_exam}/start")
    second = submit(f"/exams/{published_exam}/start")
    assert _attempt_id_from_response(first) == _attempt_id_from_response(second)
    attempt = database.get_user_attempt(published_exam, student["id"])
    assert attempt["status"] == "in_progress"


def test_admin_cannot_start_an_attempt(
    client, login_admin, submit, published_exam
):
    login_admin()
    response = submit(f"/exams/{published_exam}/start")
    assert response.status_code == 403


def test_start_is_blocked_for_draft_closed_upcoming_and_ended(
    client, login_student, submit, make_exam, clock, student
):
    login_student()
    draft = make_exam(status="draft", questions=1)
    closed = make_exam(status="closed", questions=1)
    upcoming = make_exam(
        status="published",
        questions=1,
        available_from=database.format_utc(clock.now + timedelta(days=2)),
        available_until=database.format_utc(clock.now + timedelta(days=3)),
    )
    ended = make_exam(
        status="published",
        questions=1,
        available_from=database.format_utc(clock.now - timedelta(days=3)),
        available_until=database.format_utc(clock.now - timedelta(days=2)),
        publish_now=clock.now - timedelta(days=4),
    )
    for exam_id in (draft, closed, upcoming, ended):
        response = submit(f"/exams/{exam_id}/start")
        assert response.status_code == 302
        assert database.get_user_attempt(exam_id, student["id"]) is None


def test_attempt_page_renders_questions_without_answer_key(
    client, login_student, submit, published_exam, page_text
):
    login_student()
    response = submit(
        f"/exams/{published_exam}/start", follow_redirects=True
    )
    text = page_text(response)
    assert response.status_code == 200
    assert "Question 1 of 2" in text
    assert "data-remaining-seconds" in text
    assert "correct_option" not in text.lower()


def test_autosave_stores_selection_without_correctness(
    client, login_student, submit, attempt, fetchone
):
    login_student()
    question = database.list_questions(
        database.get_attempt(attempt)["exam_id"]
    )[0]
    response = submit(
        f"/attempts/{attempt}/save",
        {f"answer_{question['id']}": question["correct_option"]},
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    row = fetchone(
        "SELECT selected_option, is_correct, awarded_marks FROM attempt_answers WHERE attempt_id = ? AND question_id = ?",
        (attempt, question["id"]),
    )
    assert row["selected_option"] == question["correct_option"]
    assert row["is_correct"] is None
    assert row["awarded_marks"] is None


def test_autosave_rejects_invalid_option_letters(
    client, login_student, submit, attempt, fetchone
):
    login_student()
    question = database.list_questions(
        database.get_attempt(attempt)["exam_id"]
    )[0]
    response = submit(
        f"/attempts/{attempt}/save",
        {f"answer_{question['id']}": "Z"},
    )
    assert response.status_code == 400
    assert response.get_json()["ok"] is False
    count = fetchone(
        "SELECT COUNT(*) AS count FROM attempt_answers WHERE attempt_id = ?",
        (attempt,),
    )["count"]
    assert count == 0


def test_autosave_ignores_unknown_question_ids(
    client, login_student, submit, attempt
):
    login_student()
    response = submit(
        f"/attempts/{attempt}/save", {"answer_999999": "A"}
    )
    assert response.status_code == 200
    assert response.get_json()["ok"] is True


def test_autosave_foreign_attempt_is_not_found(
    client, login, another_student, submit, attempt
):
    login(another_student["email"], another_student["password"])
    response = submit(
        f"/attempts/{attempt}/save", {"answer_1": "A"}
    )
    assert response.status_code == 404
    assert response.get_json()["ok"] is False


def test_autosave_submitted_attempt_returns_conflict(
    client, login_student, submit, published_exam, student, make_submitted_attempt
):
    login_student()
    attempt_id = make_submitted_attempt(published_exam, student["id"])
    response = submit(f"/attempts/{attempt_id}/save", {"answer_1": "A"})
    assert response.status_code == 409
    payload = response.get_json()
    assert payload["ok"] is False
    assert payload["redirect"].endswith(
        f"/attempts/{attempt_id}/result"
    )


def test_autosave_after_expiry_finalises_attempt(
    client, login_student, submit, published_exam, student, make_attempt, clock
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"], now=clock.now)
    clock.advance(minutes=21)
    response = submit(f"/attempts/{attempt_id}/save", {"answer_1": "A"})
    assert response.status_code == 409
    attempt = database.get_attempt(attempt_id)
    assert attempt["status"] == "submitted"
    assert attempt["submission_type"] == "auto"


def test_submit_all_correct_scores_full_marks(
    client, login_student, submit, published_exam, student, make_attempt, answers_for, attempt_form
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"])
    response = submit(
        f"/attempts/{attempt_id}/submit",
        attempt_form(answers_for(published_exam)),
    )
    assert response.status_code == 302
    attempt = database.get_attempt(attempt_id)
    assert attempt["status"] == "submitted"
    assert attempt["score"] == attempt["total_marks"]
    assert attempt["percentage"] == 100.0
    assert attempt["passed"] == 1


def test_submit_unanswered_scores_zero_and_fails(
    client, login_student, submit, published_exam, student, make_attempt
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"])
    response = submit(f"/attempts/{attempt_id}/submit", {})
    assert response.status_code == 302
    attempt = database.get_attempt(attempt_id)
    assert attempt["score"] == 0
    assert attempt["percentage"] == 0.0
    assert attempt["passed"] == 0


def test_submit_mixed_answers_and_exact_pass_boundary(
    client, login_student, submit, make_exam, student, make_attempt, answers_for, attempt_form
):
    login_student()
    exam_id = make_exam(
        status="published", questions=3, pass_mark=66, marks=2
    )
    attempt_id = make_attempt(exam_id, student["id"])
    # Two of three correct -> 66.7%, which meets a 66% pass mark.
    response = submit(
        f"/attempts/{attempt_id}/submit",
        attempt_form(answers_for(exam_id, correct=2)),
    )
    assert response.status_code == 302
    attempt = database.get_attempt(attempt_id)
    assert attempt["score"] == 4
    assert attempt["total_marks"] == 6
    assert attempt["percentage"] == 66.7
    assert attempt["passed"] == 1


def test_submit_invalid_answer_payload_leaves_attempt_open(
    client, login_student, submit, attempt, page_text
):
    login_student()
    question = database.list_questions(
        database.get_attempt(attempt)["exam_id"]
    )[0]
    response = submit(
        f"/attempts/{attempt}/submit", {f"answer_{question['id']}": "Z"}
    )
    assert response.status_code == 400
    assert database.get_attempt(attempt)["status"] == "in_progress"


def test_submit_tampered_question_id_is_ignored(
    client, login_student, submit, published_exam, student, make_attempt, answers_for, attempt_form
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"])
    answers = answers_for(published_exam)
    answers[999999] = "A"
    response = submit(
        f"/attempts/{attempt_id}/submit", attempt_form(answers)
    )
    assert response.status_code == 302
    assert database.get_attempt(attempt_id)["score"] == 4


def test_double_submit_is_idempotent(
    client, login_student, submit, published_exam, student, make_attempt, answers_for, attempt_form, fetchone
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"])
    first = submit(
        f"/attempts/{attempt_id}/submit",
        attempt_form(answers_for(published_exam)),
    )
    second = submit(
        f"/attempts/{attempt_id}/submit",
        attempt_form(answers_for(published_exam)),
    )
    assert first.status_code == 302
    assert second.status_code == 302
    assert second.headers["Location"].endswith(
        f"/attempts/{attempt_id}/result"
    )
    count = fetchone(
        "SELECT COUNT(*) AS count FROM attempt_answers WHERE attempt_id = ?",
        (attempt_id,),
    )["count"]
    assert count == 2


def test_foreign_student_cannot_submit_another_attempt(
    client, login, another_student, submit, published_exam, student, make_attempt
):
    attempt_id = make_attempt(published_exam, student["id"])
    login(another_student["email"], another_student["password"])
    response = submit(f"/attempts/{attempt_id}/submit", {})
    assert response.status_code == 404


def test_admin_cannot_submit_a_student_attempt(
    client, login_admin, submit, published_exam, student, make_attempt
):
    attempt_id = make_attempt(published_exam, student["id"])
    login_admin()
    response = submit(f"/attempts/{attempt_id}/submit", {})
    assert response.status_code == 403


def test_submit_within_grace_uses_posted_answers(
    client, login_student, submit, published_exam, student, make_attempt, clock, answers_for, attempt_form
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"], now=clock.now)
    clock.advance(minutes=20, seconds=5)
    response = submit(
        f"/attempts/{attempt_id}/submit",
        attempt_form(answers_for(published_exam)),
    )
    assert response.status_code == 302
    attempt = database.get_attempt(attempt_id)
    assert attempt["score"] == attempt["total_marks"]
    assert attempt["submission_type"] == "manual"


def test_submit_after_grace_uses_saved_answers_only(
    client, login_student, submit, published_exam, student, make_attempt, clock, answers_for, attempt_form
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"], now=clock.now)
    questions = database.list_questions(published_exam)
    first_correct = {
        int(questions[0]["id"]): questions[0]["correct_option"]
    }
    submit(
        f"/attempts/{attempt_id}/save", attempt_form(first_correct)
    )
    clock.advance(minutes=20, seconds=30)
    response = submit(
        f"/attempts/{attempt_id}/submit",
        attempt_form(answers_for(published_exam)),
    )
    assert response.status_code == 302
    attempt = database.get_attempt(attempt_id)
    assert attempt["score"] == int(questions[0]["marks"])
    assert attempt["submission_type"] == "auto"


def test_get_expired_attempt_finalises_and_redirects(
    client, login_student, published_exam, student, make_attempt, clock
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"], now=clock.now)
    clock.advance(minutes=21)
    response = client.get(f"/attempts/{attempt_id}")
    assert response.status_code == 302
    assert response.headers["Location"].endswith(
        f"/attempts/{attempt_id}/result"
    )
    attempt = database.get_attempt(attempt_id)
    assert attempt["status"] == "submitted"
    assert attempt["submission_type"] == "auto"


def test_closing_an_exam_does_not_cancel_an_active_attempt(
    client, login_student, published_exam, student, make_attempt, submit, answers_for, attempt_form
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"])
    database.close_exam(published_exam)
    response = submit(
        f"/attempts/{attempt_id}/submit",
        attempt_form(answers_for(published_exam)),
    )
    assert response.status_code == 302
    assert database.get_attempt(attempt_id)["status"] == "submitted"


def test_attempt_after_submission_redirects_to_result(
    client, login_student, published_exam, student, make_submitted_attempt
):
    login_student()
    attempt_id = make_submitted_attempt(published_exam, student["id"])
    response = client.get(f"/attempts/{attempt_id}")
    assert response.status_code == 302
    assert response.headers["Location"].endswith(
        f"/attempts/{attempt_id}/result"
    )


def test_foreign_attempt_page_is_404(
    client, login, another_student, published_exam, student, make_attempt
):
    attempt_id = make_attempt(published_exam, student["id"])
    login(another_student["email"], another_student["password"])
    assert client.get(f"/attempts/{attempt_id}").status_code == 404


def test_result_page_owner_and_admin_access(
    client, login_student, login_admin, published_exam, student, make_submitted_attempt, page_text
):
    login_student()
    attempt_id = make_submitted_attempt(published_exam, student["id"])
    response = client.get(f"/attempts/{attempt_id}/result")
    assert response.status_code == 200
    assert "Answer review" in page_text(response)

    with client.session_transaction() as session:
        token = session["_csrf_token"]
    client.post("/logout", data={"csrf_token": token})
    login_admin()
    response = client.get(f"/attempts/{attempt_id}/result")
    assert response.status_code == 200
    assert "Test Student" in page_text(response)


def test_owner_in_progress_result_redirects_to_attempt(
    client, login_student, published_exam, student, make_attempt
):
    login_student()
    in_progress = make_attempt(published_exam, student["id"])
    response = client.get(f"/attempts/{in_progress}/result")
    assert response.status_code == 302
    assert response.headers["Location"].endswith(
        f"/attempts/{in_progress}"
    )


def test_foreign_student_result_is_404(
    client, login, another_student, published_exam, student, make_submitted_attempt
):
    submitted = make_submitted_attempt(published_exam, student["id"])
    login(another_student["email"], another_student["password"])
    assert client.get(f"/attempts/{submitted}/result").status_code == 404


def test_result_review_shows_correct_incorrect_and_unanswered(
    client, login_student, submit, make_exam, student, make_attempt, attempt_form, page_text
):
    login_student()
    exam_id = make_exam(
        status="published", questions=3, pass_mark=50, marks=2
    )
    attempt_id = make_attempt(exam_id, student["id"])
    questions = database.list_questions(exam_id)
    answers = {
        int(questions[0]["id"]): questions[0]["correct_option"],
        int(questions[1]["id"]): next(
            letter
            for letter in database.OPTION_LETTERS
            if letter != questions[1]["correct_option"]
        ),
    }
    submit(
        f"/attempts/{attempt_id}/submit", attempt_form(answers)
    )
    text = page_text(client.get(f"/attempts/{attempt_id}/result"))
    assert "Correct" in text
    assert "Incorrect" in text
    assert "Unanswered" in text


def test_result_percentage_rounding(
    client, login_student, submit, make_exam, student, make_attempt, answers_for, attempt_form, page_text
):
    login_student()
    exam_id = make_exam(
        status="published", questions=3, pass_mark=50, marks=2
    )
    attempt_id = make_attempt(exam_id, student["id"])
    submit(
        f"/attempts/{attempt_id}/submit",
        attempt_form(answers_for(exam_id, correct=2)),
    )
    text = page_text(client.get(f"/attempts/{attempt_id}/result"))
    assert "66.7%" in text


def test_auto_submitted_label_and_history(
    client, login_student, submit, published_exam, student, make_attempt, clock, page_text
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"], now=clock.now)
    clock.advance(minutes=21)
    submit(f"/attempts/{attempt_id}/submit", {})
    result = page_text(client.get(f"/attempts/{attempt_id}/result"))
    assert "Auto-submitted" in result
    history = page_text(client.get("/history"))
    assert database.get_exam(published_exam)["title"] in history


def test_start_submitted_exam_redirects_to_result(
    client, login_student, submit, published_exam, student, make_submitted_attempt
):
    login_student()
    attempt_id = make_submitted_attempt(published_exam, student["id"])
    response = submit(f"/exams/{published_exam}/start")
    assert response.status_code == 302
    assert response.headers["Location"].endswith(
        f"/attempts/{attempt_id}/result"
    )


def test_concurrent_start_returns_exactly_one_attempt(
    app, published_exam, student
):
    barrier = threading.Barrier(2)

    def worker():
        with app.app_context():
            barrier.wait(timeout=10)
            return database.start_attempt(
                published_exam, student["id"]
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker), pool.submit(worker)]
        results = [future.result(timeout=20) for future in futures]

    attempt_ids = {attempt_id for attempt_id, _created in results}
    assert len(attempt_ids) == 1
    with app.app_context():
        count = database.get_db().execute(
            """
            SELECT COUNT(*) FROM attempts
            WHERE exam_id = ? AND user_id = ?
            """,
            (published_exam, student["id"]),
        ).fetchone()[0]
    assert count == 1

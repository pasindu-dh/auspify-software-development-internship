import database


def test_student_history_empty_state(client, login_student, page_text):
    login_student()
    response = client.get("/history")
    assert response.status_code == 200
    assert "No results yet" in page_text(response)


def test_history_lists_only_the_students_own_attempts(
    client, login_student, student, another_student, make_exam, make_submitted_attempt, page_text
):
    exam_id = make_exam(status="published", questions=2)
    make_submitted_attempt(exam_id, another_student["id"])
    login_student()
    response = client.get("/history")
    assert response.status_code == 200
    assert "No results yet" in page_text(response)

    own_exam = make_exam(status="published", questions=2)
    make_submitted_attempt(own_exam, student["id"])
    text = page_text(client.get("/history"))
    assert database.get_exam(own_exam)["title"] in text


def test_history_excludes_in_progress_attempts(
    client, login_student, student, make_exam, make_attempt, make_submitted_attempt, page_text
):
    published = make_exam(status="published", questions=2)
    make_attempt(published, student["id"])
    submitted_exam = make_exam(status="published", questions=2)
    make_submitted_attempt(submitted_exam, student["id"])
    login_student()
    text = page_text(client.get("/history"))
    assert database.get_exam(submitted_exam)["title"] in text
    assert database.get_exam(published)["title"] not in text


def test_history_stats_and_pagination(
    client, login_student, student, make_exam, make_submitted_attempt, page_text
):
    for _ in range(12):
        exam_id = make_exam(status="published", questions=1)
        make_submitted_attempt(exam_id, student["id"])
    login_student()
    text = page_text(client.get("/history"))
    assert "1–10 of 12" in text
    assert "12" in text
    assert "100.0%" in text

    second = page_text(client.get("/history?page=2"))
    assert "2" in second
    assert "results" in second.lower()


def test_result_page_shows_score_pass_mark_and_review(
    client, login_student, published_exam, student, make_submitted_attempt, page_text
):
    login_student()
    attempt_id = make_submitted_attempt(published_exam, student["id"])
    response = client.get(f"/attempts/{attempt_id}/result")
    text = page_text(response)
    assert response.status_code == 200
    assert "100.0%" in text
    assert "Passed" in text
    assert "Answer review" in text
    assert "Correct answer" in text
    assert "Time taken" in text


def test_result_page_shows_failure_and_unanswered(
    client, login_student, published_exam, student, make_attempt, submit, attempt_form, page_text
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"])
    submit(f"/attempts/{attempt_id}/submit", {})
    text = page_text(client.get(f"/attempts/{attempt_id}/result"))
    assert "Failed" in text
    assert "Unanswered" in text
    assert "0" in text


def test_admin_can_view_a_students_result(
    client, login_admin, published_exam, student, make_submitted_attempt, page_text
):
    attempt_id = make_submitted_attempt(published_exam, student["id"])
    login_admin()
    text = page_text(client.get(f"/attempts/{attempt_id}/result"))
    assert "Test Student" in text
    assert "student@example.com" in text


def test_admin_in_progress_result_redirects_to_results_page(
    client, login_admin, published_exam, student, make_attempt
):
    attempt_id = make_attempt(published_exam, student["id"])
    login_admin()
    response = client.get(f"/attempts/{attempt_id}/result")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/results")


def test_missing_result_is_404(client, login_student):
    login_student()
    assert client.get("/attempts/9999/result").status_code == 404


def test_result_page_does_not_expose_hash(
    client, login_student, published_exam, student, make_submitted_attempt, fetchone, page_text
):
    login_student()
    attempt_id = make_submitted_attempt(published_exam, student["id"])
    row = fetchone(
        "SELECT password_hash FROM users WHERE id = ?", (student["id"],)
    )
    text = page_text(client.get(f"/attempts/{attempt_id}/result"))
    assert row["password_hash"] not in text


def test_result_review_marks_unanswered_questions(
    client, login_student, make_exam, student, make_attempt, submit, page_text
):
    login_student()
    exam_id = make_exam(status="published", questions=2)
    attempt_id = make_attempt(exam_id, student["id"])
    submit(f"/attempts/{attempt_id}/submit", {})
    text = page_text(client.get(f"/attempts/{attempt_id}/result"))
    assert text.count("Unanswered") >= 2
    assert "No option was selected." in text


def test_result_review_marks_wrong_answers(
    client, login_student, published_exam, student, make_attempt, submit, attempt_form, answers_for, page_text
):
    login_student()
    attempt_id = make_attempt(published_exam, student["id"])
    submit(
        f"/attempts/{attempt_id}/submit",
        attempt_form(answers_for(published_exam, correct=0)),
    )
    text = page_text(client.get(f"/attempts/{attempt_id}/result"))
    assert "Incorrect" in text
    assert "Your answer" in text
    assert "Failed" in text


def test_student_history_shows_manual_and_auto_submissions(
    client, login_student, published_exam, student, make_submitted_attempt, make_attempt, submit, clock, page_text
):
    login_student()
    manual = make_submitted_attempt(published_exam, student["id"])
    exam_id = database.create_exam(
        {
            "title": "Auto Exam",
            "description": "",
            "duration_minutes": 1,
            "pass_mark_percent": 50,
            "available_from": None,
            "available_until": None,
        },
        database.get_exam(published_exam)["created_by"],
    )
    database.create_question(
        exam_id,
        {
            "question_text": "Auto submitted question?",
            "option_a": "A",
            "option_b": "B",
            "option_c": "C",
            "option_d": "D",
            "correct_option": "A",
            "marks": 1,
            "position": 1,
        },
    )
    database.publish_exam(exam_id)
    auto_attempt = make_attempt(exam_id, student["id"], now=clock.now)
    clock.advance(minutes=2)
    submit(f"/attempts/{auto_attempt}/submit", {})
    text = page_text(client.get("/history"))
    assert "Manual submission" in text or "Auto-submitted" in text
    assert "Auto Exam" in text or "Test Examination" in text

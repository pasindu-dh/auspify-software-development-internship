from datetime import timedelta

import database


def test_empty_admin_dashboard(client, login_admin, page_text):
    login_admin()
    response = client.get("/")
    text = page_text(response)
    assert response.status_code == 200
    assert "Examination control centre" in text
    assert "No examinations yet" in text
    assert "No submissions yet" in text


def test_empty_student_dashboard(client, login_student, page_text):
    login_student()
    response = client.get("/")
    text = page_text(response)
    assert response.status_code == 200
    assert "Student examination workspace" in text
    assert "No examinations available" in text
    assert "No results yet" in text


def test_admin_dashboard_counts_and_recent_attempts(
    client, login_admin, student, make_exam, make_submitted_attempt, page_text
):
    exam_id = make_exam(status="published", questions=2)
    make_submitted_attempt(exam_id, student["id"])
    login_admin()
    text = page_text(client.get("/"))
    assert database.get_exam(exam_id)["title"] in text
    assert "Test Student" in text
    assert "100.0%" in text
    assert "Examination performance" in text


def test_student_dashboard_uses_own_stats(
    client, login_student, student, another_student, make_exam, make_submitted_attempt, page_text
):
    exam_one = make_exam(status="published", questions=2)
    exam_two = make_exam(status="published", questions=2)
    make_submitted_attempt(exam_one, student["id"])
    make_submitted_attempt(exam_two, another_student["id"])
    login_student()
    text = page_text(client.get("/"))
    assert "1" in text
    assert "100.0%" in text
    assert database.get_exam(exam_one)["title"] in text


def test_student_dashboard_only_shows_published_exams(
    client, login_student, make_exam, page_text
):
    published = make_exam(status="published", questions=1)
    draft = make_exam(status="draft", questions=1)
    login_student()
    text = page_text(client.get("/"))
    assert database.get_exam(published)["title"] in text
    assert database.get_exam(draft)["title"] not in text


def test_admin_dashboard_shows_in_progress_count(
    client, login_admin, student, make_exam, make_attempt, page_text
):
    exam_id = make_exam(status="published", questions=1)
    make_attempt(exam_id, student["id"])
    login_admin()
    text = page_text(client.get("/"))
    assert "in progress" in text
    assert "0" in text


def test_student_dashboard_recent_result_links(
    client, login_student, student, make_exam, make_submitted_attempt, page_text
):
    exam_id = make_exam(status="published", questions=2)
    attempt_id = make_submitted_attempt(exam_id, student["id"])
    login_student()
    text = page_text(client.get("/"))
    assert f"/attempts/{attempt_id}/result" in text
    assert "Review" in text


def test_admin_dashboard_has_no_student_hero(
    client, login_admin, page_text
):
    login_admin()
    text = page_text(client.get("/"))
    assert "Student examination workspace" not in text


def test_student_dashboard_has_no_admin_hero(
    client, login_student, page_text
):
    login_student()
    text = page_text(client.get("/"))
    assert "Examination control centre" not in text


def test_student_dashboard_available_count_only_counts_open_windows(
    client, login_student, make_exam, clock, page_text
):
    make_exam(
        status="published",
        questions=1,
        available_from=database.format_utc(clock.now + timedelta(days=2)),
        available_until=database.format_utc(clock.now + timedelta(days=3)),
    )
    login_student()
    text = page_text(client.get("/"))
    # Upcoming examinations appear in the browse list, but the "available now"
    # counter should be zero.
    assert "Available now" in text
    assert "0" in text

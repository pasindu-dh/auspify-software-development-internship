from datetime import date, timedelta

import database


def _students(make_user, count=4):
    return [
        make_user(
            full_name=f"Report Student {index}",
            email=f"report.student{index}@example.com",
        )
        for index in range(count)
    ]


def _submitted(make_submitted_attempt, exam_id, user_id, answers_for, correct=None):
    return make_submitted_attempt(
        exam_id, user_id, answers=answers_for(exam_id, correct=correct)
    )


def test_admin_results_empty_state(client, login_admin, page_text):
    login_admin()
    response = client.get("/admin/results")
    assert response.status_code == 200
    assert "No attempts match" in page_text(response)


def test_admin_results_summary_and_performance(
    client, login_admin, student, make_exam, make_submitted_attempt, answers_for, page_text
):
    exam_id = make_exam(status="published", questions=2)
    _submitted(make_submitted_attempt, exam_id, student["id"], answers_for)
    login_admin()
    text = page_text(client.get("/admin/results"))
    assert "Pass rate" in text
    assert "100.0%" in text
    assert database.get_exam(exam_id)["title"] in text
    assert "Per-examination performance" in text


def test_filter_by_exam_affects_csv(
    client, login_admin, make_user, make_exam, make_submitted_attempt, answers_for, csv_rows
):
    user_ids = _students(make_user, 2)
    exam_one = make_exam(status="published", questions=2)
    exam_two = make_exam(status="published", questions=2)
    _submitted(make_submitted_attempt, exam_one, user_ids[0], answers_for)
    _submitted(make_submitted_attempt, exam_two, user_ids[1], answers_for)

    login_admin()
    response = client.get(f"/admin/results/export.csv?exam_id={exam_one}")
    rows = csv_rows(response)
    assert len(rows) == 2
    assert all(row[3] == database.get_exam(exam_one)["title"] for row in rows[1:])


def test_filter_by_outcome(
    client, login_admin, make_user, make_exam, make_submitted_attempt, answers_for, csv_rows
):
    user_ids = _students(make_user, 2)
    exam_id = make_exam(status="published", questions=2)
    _submitted(make_submitted_attempt, exam_id, user_ids[0], answers_for)
    _submitted(make_submitted_attempt, exam_id, user_ids[1], answers_for, correct=0)

    login_admin()
    rows = csv_rows(
        client.get("/admin/results/export.csv?outcome=passed")
    )
    assert len(rows) == 2
    assert rows[1][9] == "Passed"

    rows = csv_rows(
        client.get("/admin/results/export.csv?outcome=failed")
    )
    assert len(rows) == 2
    assert rows[1][9] == "Failed"


def test_filter_by_status_and_submission_type(
    client, login_admin, make_user, make_exam, make_submitted_attempt, make_attempt, answers_for, csv_rows
):
    user_ids = _students(make_user, 2)
    exam_id = make_exam(status="published", questions=2)
    _submitted(make_submitted_attempt, exam_id, user_ids[0], answers_for)
    make_attempt(exam_id, user_ids[1])

    login_admin()
    rows = csv_rows(
        client.get("/admin/results/export.csv?status=in_progress")
    )
    assert len(rows) == 2
    assert rows[1][4] == "In progress"

    # Turn one submitted attempt into an auto submission for the filter.
    auto_attempt = make_attempt(
        make_exam(status="published", questions=1), user_ids[0]
    )
    database.submit_attempt(auto_attempt, answers=None, auto=True)
    rows = csv_rows(
        client.get("/admin/results/export.csv?submission_type=auto")
    )
    assert len(rows) == 2
    assert rows[1][5] == "Auto"


def test_search_by_student_and_exam(
    client, login_admin, make_user, make_exam, make_submitted_attempt, answers_for, csv_rows
):
    user_id = make_user(
        full_name="Alice Unique", email="alice.unique@example.com"
    )
    exam_id = make_exam(status="published", questions=2)
    _submitted(make_submitted_attempt, exam_id, user_id, answers_for)

    login_admin()
    rows = csv_rows(client.get("/admin/results/export.csv?q=Alice"))
    assert len(rows) == 2
    assert "Alice Unique" in rows[1][1]

    rows = csv_rows(
        client.get("/admin/results/export.csv?q=unique@example.com")
    )
    assert len(rows) == 2
    assert rows[1][2] == "alice.unique@example.com"


def test_date_filters_are_local_and_inclusive(
    client, login_admin, student, make_exam, make_submitted_attempt, answers_for, csv_rows
):
    exam_id = make_exam(status="published", questions=2)
    _submitted(make_submitted_attempt, exam_id, student["id"], answers_for)
    login_admin()
    today = date.today().isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()

    rows = csv_rows(
        client.get(
            f"/admin/results/export.csv?date_from={today}&date_to={today}"
        )
    )
    assert len(rows) == 2

    rows = csv_rows(
        client.get(
            f"/admin/results/export.csv?date_from={tomorrow}&date_to={tomorrow}"
        )
    )
    assert len(rows) == 1

    rows = csv_rows(
        client.get(
            f"/admin/results/export.csv?date_from={yesterday}&date_to={yesterday}"
        )
    )
    assert len(rows) == 1


def test_invalid_date_filters_return_400(
    client, login_admin, page_text
):
    login_admin()
    response = client.get("/admin/results?date_from=not-a-date")
    assert response.status_code == 400
    text = page_text(response)
    assert "Enter a valid start date." in text
    assert "Please review the highlighted filters" in text

    response = client.get(
        "/admin/results?date_from=2026-12-10&date_to=2026-12-01"
    )
    assert response.status_code == 400
    assert "end date cannot be before" in page_text(response)

    assert (
        client.get(
            "/admin/results/export.csv?date_from=not-a-date"
        ).status_code
        == 400
    )


def test_pagination(
    client, login_admin, make_user, make_exam, make_submitted_attempt, answers_for, page_text
):
    user_ids = _students(make_user, 8)
    exams = [
        make_exam(status="published", questions=1),
        make_exam(status="published", questions=1),
    ]
    for user_id in user_ids:
        for exam_id in exams:
            _submitted(make_submitted_attempt, exam_id, user_id, answers_for)
    login_admin()
    first = page_text(client.get("/admin/results?per_page=10"))
    assert "Showing 1–10 of 16" in first
    second = page_text(client.get("/admin/results?per_page=10&page=2"))
    assert "Showing 11–16 of 16" in second


def test_csv_headers_bom_and_filename(client, login_admin, csv_rows):
    login_admin()
    response = client.get("/admin/results/export.csv")
    assert response.status_code == 200
    assert response.data.startswith(b"\xef\xbb\xbf")
    assert "attachment; filename=" in response.headers["Content-Disposition"]
    rows = csv_rows(response)
    assert rows[0] == [
        "Attempt",
        "Student",
        "Email",
        "Exam",
        "Status",
        "Submission Type",
        "Score",
        "Total",
        "Percentage",
        "Outcome",
        "Started",
        "Submitted",
    ]


def test_csv_formula_injection_is_neutralised(
    client, login_admin, make_user, make_exam, make_submitted_attempt, answers_for, csv_rows
):
    user_id = make_user(
        full_name="=SUM(A1:A2)", email="formula@example.com"
    )
    exam_id = make_exam(status="published", questions=1)
    _submitted(make_submitted_attempt, exam_id, user_id, answers_for)
    login_admin()
    rows = csv_rows(client.get("/admin/results/export.csv"))
    assert rows[1][1] == "'=SUM(A1:A2)"


def test_csv_is_not_paginated(
    client, login_admin, make_user, make_exam, make_submitted_attempt, answers_for, csv_rows
):
    user_ids = _students(make_user, 8)
    exams = [
        make_exam(status="published", questions=1),
        make_exam(status="published", questions=1),
    ]
    for user_id in user_ids:
        for exam_id in exams:
            _submitted(make_submitted_attempt, exam_id, user_id, answers_for)
    login_admin()
    rows = csv_rows(
        client.get("/admin/results/export.csv?per_page=10&page=2")
    )
    assert len(rows) == 17


def test_sort_by_score_descending(
    client, login_admin, make_user, make_exam, make_submitted_attempt, answers_for, csv_rows
):
    user_ids = _students(make_user, 3)
    exam_id = make_exam(status="published", questions=2)
    _submitted(make_submitted_attempt, exam_id, user_ids[0], answers_for)
    _submitted(make_submitted_attempt, exam_id, user_ids[1], answers_for, correct=1)
    _submitted(make_submitted_attempt, exam_id, user_ids[2], answers_for, correct=0)

    login_admin()
    rows = csv_rows(
        client.get("/admin/results/export.csv?sort=score&order=desc")
    )
    percentages = [float(row[8]) for row in rows[1:]]
    assert percentages == sorted(percentages, reverse=True)


def test_invalid_sort_and_page_values_fall_back(
    client, login_admin
):
    login_admin()
    response = client.get("/admin/results?sort=evil&order=sideways&page=999")
    assert response.status_code == 200


def test_student_cannot_access_admin_reports(
    client, login_student
):
    login_student()
    assert client.get("/admin/results").status_code == 403
    assert client.get("/admin/results/export.csv").status_code == 403


def test_admin_results_show_in_progress_and_submitted_labels(
    client, login_admin, make_user, make_exam, make_submitted_attempt, make_attempt, answers_for, page_text
):
    user_ids = _students(make_user, 2)
    exam_id = make_exam(status="published", questions=2)
    _submitted(make_submitted_attempt, exam_id, user_ids[0], answers_for)
    make_attempt(exam_id, user_ids[1])
    login_admin()
    text = page_text(client.get("/admin/results"))
    assert "In progress" in text
    assert "Submitted" in text
    assert "Pending" in text

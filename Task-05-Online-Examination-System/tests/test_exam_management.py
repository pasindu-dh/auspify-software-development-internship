from datetime import timedelta

import pytest

import database


def test_admin_exam_pages_render(client, login_admin):
    login_admin()
    for url in (
        "/admin/exams",
        "/admin/exams/add",
        "/admin/results",
    ):
        assert client.get(url).status_code == 200, url


def test_create_exam_route_creates_a_draft(
    client, login_admin, submit, exam_form, page_text
):
    login_admin()
    response = submit(
        "/admin/exams/add", exam_form(), follow_redirects=True
    )
    assert response.status_code == 200
    assert "created as a draft" in page_text(response)

    exam = database.get_exam_by_title("New Test Examination")
    assert exam is not None
    assert exam["status"] == "draft"
    assert database.get_exam(exam["id"])["question_count"] == 0


@pytest.mark.parametrize(
    "overrides,message",
    [
        ({"title": ""}, "Examination title is required."),
        ({"title": "AB"}, "at least 3 characters"),
        ({"duration_minutes": "0"}, "between 1 and 480"),
        ({"duration_minutes": "abc"}, "whole number"),
        ({"pass_mark_percent": "0"}, "between 1 and 100"),
        ({"pass_mark_percent": "101"}, "between 1 and 100"),
        (
            {"available_from": "2026-12-01T09:00"},
            "Set both the start and end",
        ),
        (
            {
                "available_from": "2026-12-01T10:00",
                "available_until": "2026-12-01T09:00",
            },
            "must be after the start",
        ),
    ],
)
def test_exam_form_validation(
    client, login_admin, submit, exam_form, page_text, overrides, message
):
    login_admin()
    response = submit("/admin/exams/add", exam_form(**overrides))
    assert response.status_code == 400
    assert message in page_text(response)
    assert database.get_exam_by_title("New Test Examination") is None


def test_exam_schedule_is_converted_between_local_and_utc(
    client, login_admin, submit, exam_form
):
    login_admin()
    submit(
        "/admin/exams/add",
        exam_form(
            available_from="2026-12-01T09:00",
            available_until="2026-12-01T10:30",
        ),
        follow_redirects=True,
    )
    exam = database.get_exam_by_title("New Test Examination")
    assert exam["available_from"] == database.local_input_to_utc(
        "2026-12-01T09:00"
    )
    assert exam["available_until"] == database.local_input_to_utc(
        "2026-12-01T10:30"
    )
    edit_page = client.get(f"/admin/exams/{exam['id']}/edit")
    text = edit_page.get_data(as_text=True)
    assert 'value="2026-12-01T09:00"' in text


def test_edit_draft_exam(
    client, login_admin, submit, make_exam, page_text
):
    login_admin()
    exam_id = make_exam(status="draft", questions=1)
    response = submit(
        f"/admin/exams/{exam_id}/edit",
        {
            "title": "Updated Examination Title",
            "description": "Updated description.",
            "duration_minutes": "45",
            "pass_mark_percent": "70",
            "available_from": "",
            "available_until": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "details updated" in page_text(response)
    exam = database.get_exam(exam_id)
    assert exam["title"] == "Updated Examination Title"
    assert exam["duration_minutes"] == 45
    assert exam["pass_mark_percent"] == 70


def test_published_exam_is_editable_before_any_attempt(
    client, login_admin, submit, make_exam
):
    login_admin()
    exam_id = make_exam(status="published", questions=1)
    response = submit(
        f"/admin/exams/{exam_id}/edit",
        {
            "title": "Published and Editable",
            "description": "",
            "duration_minutes": "20",
            "pass_mark_percent": "50",
            "available_from": "",
            "available_until": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert database.get_exam(exam_id)["title"] == "Published and Editable"


def test_edit_is_locked_after_first_attempt(
    client, login_admin, submit, make_exam, student, make_attempt, page_text
):
    login_admin()
    exam_id = make_exam(status="published", questions=2)
    make_attempt(exam_id, student["id"])
    response = submit(
        f"/admin/exams/{exam_id}/edit",
        {
            "title": "Should Not Change",
            "description": "",
            "duration_minutes": "20",
            "pass_mark_percent": "50",
            "available_from": "",
            "available_until": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "locked" in page_text(response).lower()
    assert database.get_exam(exam_id)["title"] != "Should Not Change"


def test_closed_exam_cannot_be_edited(
    client, login_admin, make_exam, page_text
):
    login_admin()
    exam_id = make_exam(status="closed", questions=1)
    response = client.get(
        f"/admin/exams/{exam_id}/edit", follow_redirects=True
    )
    assert response.status_code == 200
    assert "locked" in page_text(response).lower()


def test_publish_requires_questions(
    client, login_admin, submit, make_exam, page_text
):
    login_admin()
    exam_id = make_exam(status="draft", questions=0)
    response = submit(
        f"/admin/exams/{exam_id}/publish", follow_redirects=True
    )
    assert response.status_code == 200
    assert "at least one question" in page_text(response).lower()
    assert database.get_exam(exam_id)["status"] == "draft"


def test_publish_with_questions_sets_published_state(
    client, login_admin, submit, make_exam
):
    login_admin()
    exam_id = make_exam(status="draft", questions=2)
    submit(f"/admin/exams/{exam_id}/publish", follow_redirects=True)
    exam = database.get_exam(exam_id)
    assert exam["status"] == "published"
    assert exam["published_at"] is not None


def test_publish_rejects_a_window_that_has_ended(
    client, login_admin, submit, make_exam, clock, page_text
):
    login_admin()
    exam_id = make_exam(
        status="draft",
        questions=1,
        available_from=database.format_utc(clock.now - timedelta(days=3)),
        available_until=database.format_utc(clock.now - timedelta(days=2)),
    )
    response = submit(
        f"/admin/exams/{exam_id}/publish", follow_redirects=True
    )
    assert response.status_code == 200
    assert "end date and time has already passed" in page_text(response)
    assert database.get_exam(exam_id)["status"] == "draft"


def test_close_published_exam(
    client, login_admin, submit, make_exam
):
    login_admin()
    exam_id = make_exam(status="published", questions=1)
    submit(f"/admin/exams/{exam_id}/close", follow_redirects=True)
    exam = database.get_exam(exam_id)
    assert exam["status"] == "closed"
    assert exam["closed_at"] is not None


def test_invalid_status_transitions_are_rejected(
    client, login_admin, submit, make_exam, page_text
):
    login_admin()
    draft = make_exam(status="draft", questions=1)
    published = make_exam(status="published", questions=1)
    closed = make_exam(status="closed", questions=1)

    response = submit(f"/admin/exams/{draft}/close", follow_redirects=True)
    assert response.status_code == 200
    assert "only published" in page_text(response).lower()

    response = submit(
        f"/admin/exams/{published}/publish", follow_redirects=True
    )
    assert response.status_code == 200
    assert "only draft" in page_text(response).lower()

    response = submit(
        f"/admin/exams/{closed}/close", follow_redirects=True
    )
    assert response.status_code == 200
    assert "only published" in page_text(response).lower()


def test_delete_draft_exam_and_questions(
    client, login_admin, submit, make_exam
):
    login_admin()
    exam_id = make_exam(status="draft", questions=2)
    response = submit(
        f"/admin/exams/{exam_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert database.get_exam(exam_id) is None
    assert database.list_questions(exam_id) == []


def test_delete_published_exam_without_attempts_is_allowed(
    client, login_admin, submit, make_exam
):
    login_admin()
    exam_id = make_exam(status="published", questions=1)
    submit(f"/admin/exams/{exam_id}/delete", follow_redirects=True)
    assert database.get_exam(exam_id) is None


def test_delete_exam_with_attempts_is_blocked(
    client, login_admin, submit, make_exam, student, make_attempt, page_text
):
    login_admin()
    exam_id = make_exam(status="published", questions=1)
    make_attempt(exam_id, student["id"])
    response = submit(
        f"/admin/exams/{exam_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "cannot be deleted" in page_text(response)
    assert database.get_exam(exam_id) is not None


def test_admin_exam_list_filters_and_search(
    client, login_admin, make_exam, page_text
):
    login_admin()
    draft = make_exam(status="draft", questions=0)
    published = make_exam(status="published", questions=1)
    database.update_exam(
        draft,
        {
            "title": "Hidden Draft Examination",
            "description": "",
            "duration_minutes": 20,
            "pass_mark_percent": 50,
            "available_from": None,
            "available_until": None,
        },
    )
    text = page_text(client.get("/admin/exams?status=published"))
    assert "Hidden Draft Examination" not in text
    assert database.get_exam(published)["title"] in text

    text = page_text(client.get("/admin/exams?q=Hidden"))
    assert "Hidden Draft Examination" in text
    assert database.get_exam(published)["title"] not in text


def test_student_sees_only_published_exams(
    client, login_admin, login_student, make_exam, page_text
):
    login_admin()
    visible = make_exam(status="published", questions=1)
    hidden = make_exam(status="draft", questions=1)
    visible_title = database.get_exam(visible)["title"]
    hidden_title = database.get_exam(hidden)["title"]

    with client.session_transaction() as session:
        session.clear()
    login_student()
    text = page_text(client.get("/exams"))
    assert visible_title in text
    assert hidden_title not in text


def test_student_draft_exam_detail_is_404(
    client, login_student, make_exam
):
    login_student()
    draft = make_exam(status="draft", questions=1)
    assert client.get(f"/exams/{draft}").status_code == 404


def test_student_closed_exam_detail_requires_an_attempt(
    client, login_student, make_exam, student, make_attempt
):
    login_student()
    closed_without_attempt = make_exam(status="closed", questions=1)
    response = client.get(f"/exams/{closed_without_attempt}")
    assert response.status_code == 404, response.headers.get("Location")

    exam_id = make_exam(status="published", questions=1)
    make_attempt(exam_id, student["id"])
    database.close_exam(exam_id)
    assert client.get(f"/exams/{exam_id}").status_code == 200

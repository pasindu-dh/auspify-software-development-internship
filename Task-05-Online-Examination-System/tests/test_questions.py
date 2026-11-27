import pytest

import database


def _questions(exam_id):
    return database.list_questions(exam_id)


def test_admin_question_pages_render(client, login_admin, make_exam):
    login_admin()
    exam_id = make_exam(status="draft", questions=2)
    question_id = _questions(exam_id)[0]["id"]
    assert client.get(f"/admin/exams/{exam_id}/questions").status_code == 200
    assert (
        client.get(f"/admin/exams/{exam_id}/questions/add").status_code == 200
    )
    assert (
        client.get(
            f"/admin/exams/{exam_id}/questions/{question_id}/edit"
        ).status_code
        == 200
    )


def test_add_question_appends_and_redirects(
    client, login_admin, submit, make_exam, question_form, page_text
):
    login_admin()
    exam_id = make_exam(status="draft", questions=1)
    response = submit(
        f"/admin/exams/{exam_id}/questions/add",
        question_form(),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Question added" in page_text(response)
    questions = _questions(exam_id)
    assert len(questions) == 2
    assert questions[1]["position"] == 2


@pytest.mark.parametrize(
    "overrides,message",
    [
        ({"question_text": ""}, "Question text is required."),
        ({"question_text": "Abcd"}, "at least 5 characters"),
        ({"option_a": ""}, "Option A is required."),
        (
            {"option_a": "Same", "option_b": "Same"},
            "Options must be different",
        ),
        ({"correct_option": ""}, "Select the correct answer."),
        ({"marks": "0"}, "between 1 and 100"),
        ({"marks": "abc"}, "between 1 and 100"),
        ({"position": "0"}, "between 1 and 999"),
        ({"position": "1000"}, "between 1 and 999"),
    ],
)
def test_question_form_validation(
    client,
    login_admin,
    submit,
    make_exam,
    question_form,
    page_text,
    overrides,
    message,
):
    login_admin()
    exam_id = make_exam(status="draft", questions=1)
    before = len(_questions(exam_id))
    response = submit(
        f"/admin/exams/{exam_id}/questions/add",
        question_form(**overrides),
    )
    assert response.status_code == 400
    assert message in page_text(response)
    assert len(_questions(exam_id)) == before


def test_duplicate_position_is_rejected(
    client, login_admin, submit, make_exam, question_form, page_text
):
    login_admin()
    exam_id = make_exam(status="draft", questions=2)
    response = submit(
        f"/admin/exams/{exam_id}/questions/add",
        question_form(position="1"),
    )
    assert response.status_code == 400
    assert "already uses this position" in page_text(response)
    assert len(_questions(exam_id)) == 2


def test_edit_question(
    client, login_admin, submit, make_exam, page_text
):
    login_admin()
    exam_id = make_exam(status="draft", questions=1)
    question = _questions(exam_id)[0]
    response = submit(
        f"/admin/exams/{exam_id}/questions/{question['id']}/edit",
        {
            "question_text": "An updated question for the bank?",
            "option_a": "One",
            "option_b": "Two",
            "option_c": "Three",
            "option_d": "Four",
            "correct_option": "D",
            "marks": "7",
            "position": "",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Question updated" in page_text(response)
    updated = database.get_question(question["id"], exam_id)
    assert updated["question_text"] == "An updated question for the bank?"
    assert updated["correct_option"] == "D"
    assert updated["marks"] == 7
    assert updated["position"] == question["position"]


def test_edit_question_with_duplicate_position_is_rejected(
    client, login_admin, submit, make_exam, page_text
):
    login_admin()
    exam_id = make_exam(status="draft", questions=2)
    second = _questions(exam_id)[1]
    response = submit(
        f"/admin/exams/{exam_id}/questions/{second['id']}/edit",
        {
            "question_text": second["question_text"],
            "option_a": second["option_a"],
            "option_b": second["option_b"],
            "option_c": second["option_c"],
            "option_d": second["option_d"],
            "correct_option": second["correct_option"],
            "marks": second["marks"],
            "position": "1",
        },
    )
    assert response.status_code == 400
    assert "already uses this position" in page_text(response)
    assert database.get_question(second["id"], exam_id)["position"] == 2


def test_delete_question_from_draft_exam(
    client, login_admin, submit, make_exam
):
    login_admin()
    exam_id = make_exam(status="draft", questions=2)
    question = _questions(exam_id)[0]
    response = submit(
        f"/admin/exams/{exam_id}/questions/{question['id']}/delete",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert len(_questions(exam_id)) == 1


def test_published_exam_keeps_at_least_one_question(
    client, login_admin, submit, make_exam, page_text
):
    login_admin()
    exam_id = make_exam(status="published", questions=1)
    question = _questions(exam_id)[0]
    response = submit(
        f"/admin/exams/{exam_id}/questions/{question['id']}/delete",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "must keep at least one question" in page_text(response)
    assert len(_questions(exam_id)) == 1


def test_published_exam_can_add_questions_before_attempts(
    client, login_admin, submit, make_exam, question_form
):
    login_admin()
    exam_id = make_exam(status="published", questions=1)
    submit(
        f"/admin/exams/{exam_id}/questions/add",
        question_form(),
        follow_redirects=True,
    )
    assert len(_questions(exam_id)) == 2


def test_question_bank_is_locked_after_an_attempt(
    client, login_admin, submit, make_exam, student, make_attempt, question_form, page_text
):
    login_admin()
    exam_id = make_exam(status="published", questions=2)
    make_attempt(exam_id, student["id"])
    before = len(_questions(exam_id))
    question = _questions(exam_id)[0]

    assert client.get(
        f"/admin/exams/{exam_id}/questions/add", follow_redirects=True
    ).status_code == 200
    response = submit(
        f"/admin/exams/{exam_id}/questions/add",
        question_form(),
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "locked" in page_text(response).lower()
    assert len(_questions(exam_id)) == before

    response = submit(
        f"/admin/exams/{exam_id}/questions/{question['id']}/delete",
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert len(_questions(exam_id)) == before


def test_closed_exam_question_pages_are_locked(
    client, login_admin, make_exam, page_text
):
    login_admin()
    exam_id = make_exam(status="closed", questions=1)
    response = client.get(
        f"/admin/exams/{exam_id}/questions/add", follow_redirects=True
    )
    assert response.status_code == 200
    assert "locked" in page_text(response).lower()


def test_question_from_another_exam_is_not_accessible(
    client, login_admin, submit, make_exam
):
    login_admin()
    first = make_exam(status="draft", questions=1)
    second = make_exam(status="draft", questions=1)
    question = _questions(first)[0]
    response = client.get(
        f"/admin/exams/{second}/questions/{question['id']}/edit"
    )
    assert response.status_code == 404
    response = submit(
        f"/admin/exams/{second}/questions/{question['id']}/delete"
    )
    assert response.status_code == 404


def test_question_bank_order_and_answer_keys_are_visible_to_admin(
    client, login_admin, make_exam, page_text
):
    login_admin()
    exam_id = make_exam(status="draft", questions=3)
    text = page_text(client.get(f"/admin/exams/{exam_id}/questions"))
    assert text.index("Question 1 for test examination?") < text.index(
        "Question 2 for test examination?"
    )
    assert "Answer" in text
    assert "bi-check2" in text


def test_xss_shaped_question_is_escaped(
    client, login_admin, login_student, make_exam, submit, student, page_text
):
    login_admin()
    exam_id = make_exam(status="draft", questions=1)
    question = _questions(exam_id)[0]
    database.update_question(
        question["id"],
        exam_id,
        {
            "question_text": "<script>alert('question-xss')</script>",
            "option_a": "A",
            "option_b": "B",
            "option_c": "C",
            "option_d": "D",
            "correct_option": "A",
            "marks": 2,
            "position": question["position"],
        },
    )
    admin_text = page_text(client.get(f"/admin/exams/{exam_id}/questions"))
    assert "<script>alert('question-xss')</script>" not in admin_text
    assert "&lt;script&gt;" in admin_text

    database.publish_exam(exam_id)
    with client.session_transaction() as session:
        session.clear()
    login_student()
    submit(f"/exams/{exam_id}/start", follow_redirects=True)
    attempt = database.get_user_attempt(exam_id, student["id"])
    attempt_text = page_text(
        client.get(f"/attempts/{attempt['id']}")
    )
    assert "<script>alert('question-xss')</script>" not in attempt_text
    assert "&lt;script&gt;" in attempt_text


def test_student_cannot_access_question_bank(client, login_student, make_exam):
    login_student()
    exam_id = make_exam(status="draft", questions=1)
    assert client.get(f"/admin/exams/{exam_id}/questions").status_code == 403
    assert (
        client.get(f"/admin/exams/{exam_id}/questions/add").status_code == 403
    )


def test_question_form_displays_existing_values(
    client, login_admin, make_exam, page_text
):
    login_admin()
    exam_id = make_exam(status="draft", questions=1)
    question = _questions(exam_id)[0]
    text = page_text(
        client.get(
            f"/admin/exams/{exam_id}/questions/{question['id']}/edit"
        )
    )
    assert question["question_text"] in text
    assert question["option_a"] in text
    assert f'value="{question["marks"]}"' in text

import database


def _rename_exam(exam_id, title, description=""):
    database.update_exam(
        exam_id,
        {
            "title": title,
            "description": description,
            "duration_minutes": 20,
            "pass_mark_percent": 50,
            "available_from": None,
            "available_until": None,
        },
    )


def test_student_exam_search_by_title_and_description(
    client, login_student, make_exam, page_text
):
    first = make_exam(status="published", questions=1)
    second = make_exam(status="published", questions=1)
    _rename_exam(first, "Python Searchable Exam", "Alpha description")
    _rename_exam(second, "Web Searchable Exam", "Beta description")
    login_student()

    text = page_text(client.get("/exams?q=Python"))
    assert "Python Searchable Exam" in text
    assert "Web Searchable Exam" not in text

    text = page_text(client.get("/exams?q=Beta"))
    assert "Web Searchable Exam" in text
    assert "Python Searchable Exam" not in text


def test_student_exam_search_no_results_empty_state(
    client, login_student, make_exam, page_text
):
    exam_id = make_exam(status="published", questions=1)
    _rename_exam(exam_id, "Only Examination", "")
    login_student()
    text = page_text(client.get("/exams?q=does-not-exist"))
    assert "No matching examinations" in text


def test_admin_exam_search_and_status_filter(
    client, login_admin, make_exam, page_text
):
    draft = make_exam(status="draft", questions=0)
    published = make_exam(status="published", questions=1)
    _rename_exam(draft, "Hidden Draft Search", "")
    _rename_exam(published, "Visible Published Search", "")
    login_admin()

    text = page_text(client.get("/admin/exams?q=Hidden"))
    assert "Hidden Draft Search" in text
    assert "Visible Published Search" not in text

    text = page_text(client.get("/admin/exams?status=published"))
    assert "Visible Published Search" in text
    assert "Hidden Draft Search" not in text

    text = page_text(client.get("/admin/exams?status=draft"))
    assert "Hidden Draft Search" in text
    assert "Visible Published Search" not in text


def test_admin_exam_search_in_description(
    client, login_admin, make_exam, page_text
):
    exam_id = make_exam(status="draft", questions=0)
    _rename_exam(exam_id, "Description Search", "UniqueNeedle in description")
    login_admin()
    text = page_text(client.get("/admin/exams?q=UniqueNeedle"))
    assert "Description Search" in text


def test_student_exam_search_escapes_percent_wildcard(
    client, login_student, make_exam, page_text
):
    literal = make_exam(status="published", questions=1)
    other = make_exam(status="published", questions=1)
    _rename_exam(literal, "Score 100% in Python", "")
    _rename_exam(other, "Score 100 in Python", "")
    login_student()

    text = page_text(client.get("/exams?q=100%25"))
    assert "Score 100% in Python" in text
    assert "Score 100 in Python" not in text


def test_admin_search_escapes_underscore_wildcard(
    client, login_admin, make_exam, page_text
):
    literal = make_exam(status="draft", questions=0)
    other = make_exam(status="draft", questions=0)
    _rename_exam(literal, "Exam_One", "")
    _rename_exam(other, "ExamXOne", "")
    login_admin()

    text = page_text(client.get("/admin/exams?q=Exam_One"))
    assert "Exam_One" in text
    assert "ExamXOne" not in text


def test_admin_search_escapes_backslash(
    client, login_admin, make_exam, page_text
):
    exam_id = make_exam(status="draft", questions=0)
    _rename_exam(exam_id, "Back\\slash Exam", "")
    login_admin()
    text = page_text(client.get("/admin/exams?q=Back%5Cslash"))
    assert "Back\\slash Exam" in text


def test_exam_sort_whitelist_and_order(
    client, login_admin, make_exam, page_text
):
    first = make_exam(status="draft", questions=0)
    second = make_exam(status="draft", questions=0)
    _rename_exam(first, "AAA Sorted Exam", "")
    _rename_exam(second, "ZZZ Sorted Exam", "")
    login_admin()

    text = page_text(client.get("/admin/exams?sort=title&order=asc"))
    assert text.index("AAA Sorted Exam") < text.index("ZZZ Sorted Exam")

    text = page_text(client.get("/admin/exams?sort=title&order=desc"))
    assert text.index("ZZZ Sorted Exam") < text.index("AAA Sorted Exam")

    # Unknown sort/order values fall back without error.
    assert client.get("/admin/exams?sort=evil&order=sideways").status_code == 200


def test_student_pagination_and_page_clamp(
    client, login_student, make_exam, page_text
):
    for _ in range(12):
        make_exam(status="published", questions=1)
    login_student()

    first = page_text(client.get("/exams"))
    assert "Showing 1–10 of 12" in first
    second = page_text(client.get("/exams?page=2"))
    assert "Showing 11–12 of 12" in second
    clamped = page_text(client.get("/exams?page=999"))
    assert "Showing 11–12 of 12" in clamped


def test_admin_results_search_by_student_email_and_exam(
    client, login_admin, make_user, make_exam, make_submitted_attempt, answers_for, page_text
):
    user_id = make_user(
        full_name="Searchable Student", email="searchable@example.com"
    )
    exam_id = make_exam(status="published", questions=1)
    _rename_exam(exam_id, "Searchable Result Exam", "")
    make_submitted_attempt(
        exam_id, user_id, answers=answers_for(exam_id)
    )
    login_admin()

    for query in ("Searchable Student", "searchable@example.com", "Searchable Result Exam"):
        text = page_text(client.get(f"/admin/results?q={query}"))
        assert "Searchable Student" in text
        assert "Searchable Result Exam" in text


def test_admin_results_sort_by_student_and_exam(
    client, login_admin, make_user, make_exam, make_submitted_attempt, answers_for, page_text
):
    first_user = make_user(
        full_name="AAA Sorted Student", email="aaa.sorted@example.com"
    )
    second_user = make_user(
        full_name="ZZZ Sorted Student", email="zzz.sorted@example.com"
    )
    exam_id = make_exam(status="published", questions=1)
    _rename_exam(exam_id, "Result Sort Exam", "")
    make_submitted_attempt(
        exam_id, first_user, answers=answers_for(exam_id)
    )
    make_submitted_attempt(
        exam_id, second_user, answers=answers_for(exam_id)
    )
    login_admin()

    text = page_text(client.get("/admin/results?sort=student&order=asc"))
    assert text.index("AAA Sorted Student") < text.index("ZZZ Sorted Student")


def test_search_input_is_truncated_and_injection_shaped_input_is_safe(
    client, login_student, make_exam, fetchone, page_text
):
    make_exam(status="published", questions=1)
    login_student()
    before = fetchone("SELECT COUNT(*) AS count FROM exams")["count"]
    long_query = "a" * 500
    response = client.get(f"/exams?q={long_query}")
    after = fetchone("SELECT COUNT(*) AS count FROM exams")["count"]
    assert response.status_code == 200
    assert before == after

    response = client.get(
        "/exams?q=%27%20OR%201%3D1%20--"
    )
    assert response.status_code == 200
    assert before == fetchone("SELECT COUNT(*) AS count FROM exams")["count"]


def test_admin_results_no_match_empty_state(
    client, login_admin, page_text
):
    login_admin()
    text = page_text(client.get("/admin/results?q=no-such-student"))
    assert "No attempts match" in text

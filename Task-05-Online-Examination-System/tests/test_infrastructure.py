import pytest

import database


def test_security_headers_on_public_and_authenticated_pages(
    client, login_student
):
    public = client.get("/login")
    for response in (public,):
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
        assert (
            response.headers["Referrer-Policy"]
            == "strict-origin-when-cross-origin"
        )

    login_student()
    dashboard = client.get("/")
    assert dashboard.headers["X-Content-Type-Options"] == "nosniff"
    assert "no-store" in dashboard.headers.get("Cache-Control", "")


def test_session_cookie_is_httponly_and_lax(client):
    response = client.get("/login")
    cookie = response.headers.get("Set-Cookie", "").lower()
    assert "session=" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_csrf_token_is_stable_across_get_requests(client):
    assert client.get("/login").status_code == 200
    with client.session_transaction() as session:
        first = session["_csrf_token"]
    assert client.get("/register").status_code == 200
    with client.session_transaction() as session:
        second = session["_csrf_token"]
    assert first == second


def test_student_post_routes_reject_missing_csrf(
    client, login_student, published_exam, make_attempt
):
    login_student()
    student_id = database.get_user_by_email("student@example.com")["id"]
    attempt_id = make_attempt(published_exam, student_id)

    urls = [
        f"/exams/{published_exam}/start",
        f"/attempts/{attempt_id}/save",
        f"/attempts/{attempt_id}/submit",
        "/logout",
    ]
    for url in urls:
        response = client.post(url, data={})
        if url.endswith("/save"):
            assert response.status_code == 400, url
            assert response.is_json, url
        else:
            assert response.status_code == 400, url


def test_admin_post_routes_reject_missing_csrf(
    client, login_admin, make_exam
):
    login_admin()
    exam_id = make_exam(status="draft", questions=1)
    question_id = database.list_questions(exam_id)[0]["id"]

    urls = [
        "/admin/exams/add",
        f"/admin/exams/{exam_id}/edit",
        f"/admin/exams/{exam_id}/publish",
        f"/admin/exams/{exam_id}/close",
        f"/admin/exams/{exam_id}/delete",
        f"/admin/exams/{exam_id}/questions/add",
        f"/admin/exams/{exam_id}/questions/{question_id}/edit",
        f"/admin/exams/{exam_id}/questions/{question_id}/delete",
    ]
    for url in urls:
        assert client.post(url, data={}).status_code == 400, url


def test_wrong_csrf_token_is_rejected_without_data_change(
    client, login_admin, make_exam
):
    login_admin()
    exam_id = make_exam(status="draft", questions=1)
    before = database.list_exams({})[1]
    response = client.post(
        f"/admin/exams/{exam_id}/publish",
        data={"csrf_token": "wrong-token"},
    )
    assert response.status_code == 400
    after = database.list_exams({})[1]
    assert before == after
    assert database.get_exam(exam_id)["status"] == "draft"


def test_csrf_check_does_not_mask_404_or_405(client):
    assert client.post("/definitely-missing", data={}).status_code == 404
    assert client.post("/admin/results", data={}).status_code == 405
    assert client.get("/admin/exams/1/publish").status_code == 405


def test_branded_error_pages(client, login_student, login_admin, page_text):
    missing = client.get("/missing-page")
    assert missing.status_code == 404
    assert "Page not found" in page_text(missing)

    login_student()
    forbidden = client.get("/admin/exams")
    assert forbidden.status_code == 403
    assert "Access denied" in page_text(forbidden)

    bad = client.post("/logout", data={})
    assert bad.status_code == 400
    assert "Bad request" in page_text(bad)


def test_500_handler_is_safe(app, client, login_admin, monkeypatch, page_text):
    login_admin()
    app.config["PROPAGATE_EXCEPTIONS"] = False

    def explode():
        raise RuntimeError("internal database path should not leak")

    monkeypatch.setattr(database, "admin_dashboard_stats", explode)
    response = client.get("/")
    text = page_text(response)
    assert response.status_code == 500
    assert "Something went wrong" in text
    assert "RuntimeError" not in text
    assert "Traceback" not in text
    assert "test_exams.db" not in text
    assert "internal database path" not in text


def test_autosave_failure_is_json(app, client, login_student, published_exam, make_attempt, monkeypatch):
    login_student()
    student_id = database.get_user_by_email("student@example.com")["id"]
    attempt_id = make_attempt(published_exam, student_id)
    app.config["PROPAGATE_EXCEPTIONS"] = False

    def explode(*args, **kwargs):
        raise RuntimeError("autosave exploded")

    monkeypatch.setattr(database, "save_attempt_answers", explode)
    with client.session_transaction() as session:
        token = session["_csrf_token"]
    response = client.post(
        f"/attempts/{attempt_id}/save",
        data={"csrf_token": token, "answer_1": "A"},
    )
    assert response.status_code == 500
    assert response.is_json


def test_exam_page_has_no_answer_key(
    client, login_student, submit, published_exam
):
    login_student()
    response = submit(
        f"/exams/{published_exam}/start", follow_redirects=True
    )
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "correct_option" not in text.lower()
    assert "correct answer" not in text.lower()


def test_xss_shaped_exam_title_is_escaped(
    client, login_admin, login_student, published_exam, page_text
):
    login_admin()
    database.update_exam(
        published_exam,
        {
            "title": "<script>alert('xss')</script>",
            "description": "<img src=x onerror=alert(1)>",
            "duration_minutes": 20,
            "pass_mark_percent": 50,
            "available_from": None,
            "available_until": None,
        },
    )
    admin_page = page_text(client.get("/admin/exams"))
    assert "<script>alert('xss')</script>" not in admin_page
    assert "&lt;script&gt;" in admin_page

    with client.session_transaction() as session:
        session.clear()
    login_student()
    student_page = page_text(client.get("/exams"))
    assert "<script>alert('xss')</script>" not in student_page
    assert "&lt;script&gt;" in student_page


def test_sql_injection_shaped_search_does_not_change_data(
    client, login_student, published_exam, fetchone
):
    login_student()
    before = fetchone("SELECT COUNT(*) AS count FROM exams")["count"]
    response = client.get(
        "/exams?q=%27%3B%20DROP%20TABLE%20exams%3B%20--"
    )
    after = fetchone("SELECT COUNT(*) AS count FROM exams")["count"]
    assert response.status_code == 200
    assert before == after


def test_unknown_ids_return_safe_404(client, login_student, login_admin, page_text):
    login_student()
    for url in ("/exams/9999", "/attempts/9999", "/attempts/9999/result"):
        response = client.get(url)
        assert response.status_code == 404, url
        text = page_text(response)
        assert "could not find" in text.lower()
        assert "sqlite3" not in text.lower()
        assert "Traceback" not in text
        assert "test_exams.db" not in text

    with client.session_transaction() as session:
        session.clear()
    login_admin()
    for url in ("/admin/exams/9999", "/admin/exams/9999/questions"):
        assert client.get(url).status_code == 404, url


def test_empty_pages_render_for_admin_and_student(
    client, login_admin, login_student
):
    login_admin()
    for url in ("/", "/admin/exams", "/admin/results", "/admin/exams/add"):
        assert client.get(url).status_code == 200, url

    with client.session_transaction() as session:
        session.clear()
    login_student()
    for url in ("/", "/exams", "/history"):
        assert client.get(url).status_code == 200, url


def test_static_assets_are_served(client):
    assert client.get("/static/css/style.css").status_code == 200
    assert client.get("/static/css/exam.css").status_code == 200
    assert client.get("/static/js/script.js").status_code == 200
    assert client.get("/static/js/exam.js").status_code == 200
    assert client.get("/static/images/favicon.svg").status_code == 200


def test_authenticated_pages_disable_caching(
    client, login_admin, login_student
):
    login_admin()
    assert "no-store" in client.get("/").headers.get("Cache-Control", "")
    assert "no-store" in client.get("/admin/results").headers.get(
        "Cache-Control", ""
    )
    with client.session_transaction() as session:
        session.clear()
    login_student()
    assert "no-store" in client.get("/history").headers.get(
        "Cache-Control", ""
    )

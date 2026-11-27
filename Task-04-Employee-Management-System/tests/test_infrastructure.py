import pytest

import database


def test_security_headers_are_present(client):
    response = client.get("/")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "SAMEORIGIN"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_session_cookie_uses_httponly_and_lax(client):
    response = client.get("/")
    cookie = response.headers.get("Set-Cookie", "").lower()
    assert "session=" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_csrf_token_is_stable_across_requests(client):
    assert client.get("/").status_code == 200
    with client.session_transaction() as session:
        first = session["_csrf_token"]
    assert client.get("/employees/add").status_code == 200
    with client.session_transaction() as session:
        second = session["_csrf_token"]
    assert first == second


def test_missing_csrf_token_is_rejected_on_every_post_route(
    client, employee_form, department_form, make_employee, department_id, fetchone
):
    employee = make_employee(department_id=department_id)
    employee_data = dict(employee_form())
    employee_data.pop("csrf_token")

    department_data = dict(department_form())
    department_data.pop("csrf_token")

    requests = [
        ("/employees/add", employee_data),
        (f"/employees/{employee}/edit", employee_data),
        (f"/employees/{employee}/delete", {}),
        ("/departments/add", department_data),
        (f"/departments/{department_id}/edit", department_data),
        (f"/departments/{department_id}/delete", {}),
    ]
    for url, data in requests:
        response = client.post(url, data=data)
        assert response.status_code == 400, url

    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 1
    assert fetchone("SELECT COUNT(*) AS count FROM departments")["count"] == 1


def test_invalid_csrf_token_is_rejected(
    client, employee_form, page_text, fetchone
):
    data = dict(employee_form())
    data["csrf_token"] = "definitely-not-the-session-token"
    response = client.post("/employees/add", data=data)

    assert response.status_code == 400
    assert "Bad request" in page_text(response)
    assert fetchone("SELECT COUNT(*) AS count FROM employees")["count"] == 0


def test_csrf_check_does_not_mask_404_or_405(client):
    assert client.post("/does-not-exist", data={}).status_code == 404
    assert client.post("/reports", data={}).status_code == 405
    assert client.get("/employees/1/delete").status_code == 405


def test_error_pages_are_branded(client):
    not_found = client.get("/missing-page")
    assert not_found.status_code == 404
    assert "Page not found" in not_found.get_data(as_text=True)

    method_not_allowed = client.get("/departments/add")
    assert method_not_allowed.status_code == 405
    assert "Method not allowed" in method_not_allowed.get_data(as_text=True)


def test_csrf_failure_renders_branded_400(client):
    response = client.post("/departments/add", data={})
    text = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Bad request" in text
    assert "Error 400" in text


def test_500_handler_returns_a_safe_page(app, monkeypatch):
    app.config["PROPAGATE_EXCEPTIONS"] = False

    def explode():
        raise RuntimeError("internal database path should not leak")

    monkeypatch.setattr(database, "dashboard_stats", explode)
    client = app.test_client()
    response = client.get("/")
    text = response.get_data(as_text=True)

    assert response.status_code == 500
    assert "Something went wrong" in text
    assert "RuntimeError" not in text
    assert "Traceback" not in text
    assert "internal database path" not in text
    assert "test_employees.db" not in text


def test_empty_database_pages_render(client):
    urls = [
        "/",
        "/employees",
        "/departments",
        "/employees/add",
        "/reports",
        "/reports?report=department",
        "/reports?report=employment_type",
        "/reports?report=recently_joined",
    ]
    for url in urls:
        assert client.get(url).status_code == 200, url


def test_sql_injection_shaped_search_does_not_change_data(
    client, make_employee, fetchone
):
    make_employee()
    before = fetchone("SELECT COUNT(*) AS count FROM employees")["count"]
    response = client.get("/employees?q=%27%3B%20DROP%20TABLE%20employees%3B%20--")
    after = fetchone("SELECT COUNT(*) AS count FROM employees")["count"]

    assert response.status_code == 200
    assert before == after == 1


def test_unknown_employee_and_department_ids_show_safe_404(client):
    for url in ("/employees/999", "/employees/999/edit"):
        response = client.get(url)
        text = response.get_data(as_text=True)
        assert response.status_code == 404
        assert "could not find" in text.lower()
        assert "sqlite3" not in text.lower()
        assert "Traceback" not in text
        assert "test_employees.db" not in text


def test_employee_delete_endpoint_rejects_get(client):
    assert client.get("/employees/1/delete").status_code == 405

import pytest
from werkzeug.security import check_password_hash

import database
from app import CSRF_SESSION_KEY, SESSION_USER_KEY

from tests.conftest import STUDENT_PASSWORD


def test_login_and_register_pages_render(client, page_text):
    login = client.get("/login")
    assert login.status_code == 200
    assert "Welcome back" in page_text(login)
    assert 'name="csrf_token"' in page_text(login)

    register = client.get("/register")
    assert register.status_code == 200
    assert "Create your student account" in page_text(register)
    assert 'name="csrf_token"' in page_text(register)


def test_registration_creates_hashed_student_and_redirects(
    client, submit, registration_form, fetchone, page_text
):
    response = submit(
        "/register", registration_form(), follow_redirects=True
    )
    assert response.status_code == 200
    assert "account was created" in page_text(response)

    row = fetchone(
        "SELECT role, password_hash FROM users WHERE email = ?",
        ("new.student@example.com",),
    )
    assert row["role"] == "student"
    assert row["password_hash"] != "NewStudent123"
    assert check_password_hash(row["password_hash"], "NewStudent123")

    with client.session_transaction() as session:
        assert SESSION_USER_KEY not in session


def test_registration_ignores_submitted_admin_role(
    submit, registration_form, fetchone
):
    submit(
        "/register",
        registration_form(role="admin"),
        follow_redirects=True,
    )
    row = fetchone(
        "SELECT role FROM users WHERE email = ?",
        ("new.student@example.com",),
    )
    assert row["role"] == "student"


def test_duplicate_email_registration_is_case_insensitive(
    make_user, submit, registration_form, page_text
):
    make_user(email="Existing.User@Example.com")
    response = submit(
        "/register",
        registration_form(email="existing.user@example.com"),
    )
    assert response.status_code == 400
    assert "already exists" in page_text(response)


@pytest.mark.parametrize(
    "overrides,message",
    [
        ({"full_name": ""}, "Full name is required."),
        ({"full_name": "A"}, "Full name must be between 2 and 100"),
        ({"email": ""}, "Email address is required."),
        ({"email": "not-an-email"}, "Enter a valid email address."),
        ({"password": ""}, "Password is required."),
        ({"password": "short1"}, "at least 8 characters"),
        ({"password": "onlyletters"}, "at least one letter and one number"),
        ({"confirm_password": ""}, "Please confirm your password."),
        ({"confirm_password": "Different1"}, "Passwords do not match."),
    ],
)
def test_registration_validation_messages(
    submit, registration_form, page_text, overrides, message
):
    response = submit(
        "/register", registration_form(**overrides)
    )
    assert response.status_code == 400
    assert message in page_text(response)


def test_password_values_are_not_rendered_on_error(
    submit, registration_form, page_text
):
    secret = "SecretOnly123"
    response = submit(
        "/register",
        registration_form(password=secret, confirm_password="Different1"),
    )
    assert response.status_code == 400
    assert secret not in page_text(response)


def test_login_success_for_student_and_admin(
    login_student, login_admin, client, page_text
):
    response = login_student()
    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    dashboard = client.get("/", follow_redirects=True)
    assert "Student examination workspace" in page_text(dashboard)

    with client.session_transaction() as session:
        session.clear()
    response = login_admin()
    assert response.status_code == 302
    dashboard = client.get("/", follow_redirects=True)
    assert "Examination control centre" in page_text(dashboard)


def test_login_is_case_insensitive_for_email(
    make_user, login, client
):
    make_user(email="Case.User@Example.com", password="CaseUser123")
    response = login("CASE.USER@EXAMPLE.COM", "CaseUser123")
    assert response.status_code == 302
    assert response.headers["Location"] == "/"


@pytest.mark.parametrize(
    "email,password",
    [
        ("student@example.com", "WrongPassword1"),
        ("missing@example.com", "WrongPassword1"),
    ],
)
def test_login_failure_is_generic(
    student, submit, page_text, email, password
):
    response = submit("/login", {"email": email, "password": password})
    assert response.status_code == 400
    text = page_text(response)
    assert "Invalid email address or password." in text
    assert "password_hash" not in text


def test_login_validation_requires_email_and_password(
    submit, page_text
):
    response = submit("/login", {"email": "", "password": ""})
    assert response.status_code == 400
    text = page_text(response)
    assert "Email address is required." in text
    assert "Password is required." in text


def test_login_rotates_csrf_and_clears_old_session(
    client, submit, student, csrf_token
):
    with client.session_transaction() as session:
        before = session[CSRF_SESSION_KEY]
        session["marker"] = "old"
    response = submit(
        "/login",
        {"email": student["email"], "password": STUDENT_PASSWORD},
    )
    assert response.status_code == 302
    with client.session_transaction() as session:
        after = session.get(CSRF_SESSION_KEY)
        assert after and after != before
        assert session.get(SESSION_USER_KEY) == student["id"]
        assert "marker" not in session


def test_login_does_not_store_password_or_hash_in_session(
    client, login_student, student, fetchone
):
    login_student()
    row = fetchone(
        "SELECT password_hash FROM users WHERE id = ?", (student["id"],)
    )
    with client.session_transaction() as session:
        serialised = str(dict(session))
    assert STUDENT_PASSWORD not in serialised
    assert row["password_hash"] not in serialised


@pytest.mark.parametrize(
    "next_value,expected",
    [
        ("/history", "/history"),
        ("/history?filter=passed", "/history?filter=passed"),
        ("/", "/"),
        ("//evil.example", "/"),
        ("https://evil.example", "/"),
        ("\\\\evil.example", "/"),
        ("", "/"),
    ],
)
def test_login_next_is_safe(
    submit, student, next_value, expected
):
    response = submit(
        "/login",
        {
            "email": student["email"],
            "password": STUDENT_PASSWORD,
            "next": next_value,
        },
    )
    assert response.status_code == 302
    assert response.headers["Location"] == expected


def test_logout_is_post_only_and_clears_session(
    client, login_student
):
    login_student()
    response = client.get("/logout")
    assert response.status_code == 405

    response = client.post("/logout")
    # No CSRF token was supplied, so the global check rejects it.
    assert response.status_code == 400

    with client.session_transaction() as session:
        token = session[CSRF_SESSION_KEY]
    response = client.post("/logout", data={"csrf_token": token})
    assert response.status_code == 302
    assert response.headers["Location"] == "/login"
    with client.session_transaction() as session:
        assert SESSION_USER_KEY not in session

    dashboard = client.get("/")
    assert dashboard.status_code == 302
    assert "/login" in dashboard.headers["Location"]


@pytest.mark.parametrize(
    "path",
    ["/", "/exams", "/history", "/admin/exams", "/admin/results", "/attempts/1", "/attempts/1/result"],
)
def test_anonymous_protected_routes_redirect_to_login(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert response.headers["Location"].startswith("/login")


def test_student_cannot_access_admin_routes(client, login_student):
    login_student()
    for path in ("/admin/exams", "/admin/results", "/admin/exams/add"):
        response = client.get(path)
        assert response.status_code == 403, path


def test_admin_is_redirected_from_student_pages(client, login_admin):
    login_admin()
    assert client.get("/exams").headers["Location"] == "/admin/exams"
    assert client.get("/history").headers["Location"] == "/admin/results"


def test_logged_in_users_are_redirected_from_auth_pages(
    client, login_student
):
    login_student()
    assert client.get("/login").status_code == 302
    assert client.get("/register").status_code == 302


def test_deleted_user_session_is_invalidated(
    client, login_student, student, db
):
    login_student()
    db.execute("DELETE FROM users WHERE id = ?", (student["id"],))
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    with client.session_transaction() as session:
        assert SESSION_USER_KEY not in session


def test_missing_or_wrong_csrf_on_auth_posts_is_rejected(client, page_text):
    response = client.post(
        "/login",
        data={"email": "student@example.com", "password": "Student@12345"},
    )
    assert response.status_code == 400
    assert "Bad request" in page_text(response)

    response = client.post(
        "/register",
        data={
            "full_name": "No Token",
            "email": "no.token@example.com",
            "password": "NoToken123",
            "confirm_password": "NoToken123",
        },
    )
    assert response.status_code == 400

    response = client.post(
        "/login",
        data={
            "email": "student@example.com",
            "password": "Student@12345",
            "csrf_token": "wrong-token",
        },
    )
    assert response.status_code == 400


def test_registration_and_login_do_not_render_hashes(
    client, login_student, student, fetchone, page_text
):
    login_student()
    row = fetchone(
        "SELECT password_hash FROM users WHERE id = ?", (student["id"],)
    )
    dashboard = page_text(client.get("/", follow_redirects=True))
    assert row["password_hash"] not in dashboard


def test_registration_name_is_escaped_on_dashboard(
    client, submit, registration_form, page_text
):
    payload = registration_form(
        full_name="<script>alert('xss')</script> Person",
        email="xss.student@example.com",
    )
    submit("/register", payload, follow_redirects=True)
    with client.session_transaction() as session:
        token = session.get(CSRF_SESSION_KEY)
    response = client.post(
        "/login",
        data={
            "email": "xss.student@example.com",
            "password": "NewStudent123",
            "csrf_token": token,
        },
        follow_redirects=True,
    )
    text = page_text(response)
    assert "<script>alert" not in text
    assert "&lt;script&gt;" in text

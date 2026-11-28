"""Authentication, session and CSRF tests."""

from __future__ import annotations

import pytest
from werkzeug.security import check_password_hash

import database


def test_login_page_renders(client):
    response = client.get("/login")
    assert response.status_code == 200
    assert "Welcome back" in response.get_data(as_text=True)


def test_register_page_renders(client):
    response = client.get("/register")
    assert response.status_code == 200
    assert "Create your account" in response.get_data(as_text=True)


def test_register_creates_user_with_hashed_password(register, fetchone):
    response = register(email="alice@example.com", full_name="Alice Perera")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")

    row = fetchone("SELECT * FROM users WHERE email = ?", ("alice@example.com",))
    assert row is not None
    assert row["full_name"] == "Alice Perera"
    assert row["password_hash"] != "Password1"
    assert check_password_hash(row["password_hash"], "Password1")


def test_register_duplicate_email_is_case_insensitive(register, page_text):
    first = register(email="alice@example.com")
    assert first.status_code == 302

    second = register(email="ALICE@example.com")
    assert second.status_code == 400
    assert "already exists" in page_text(second).lower()


def test_register_does_not_log_the_user_in(register, client):
    register(email="alice@example.com")
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"full_name": ""}, "Full name is required."),
        ({"full_name": "A"}, "Full name must be at least 2 characters."),
        ({"email": ""}, "Email address is required."),
        ({"email": "not-an-email"}, "Enter a valid email address."),
        ({"password": ""}, "Password is required."),
        ({"password": "Ab1"}, "Password must be at least 8 characters."),
        ({"password": "abcdefgh", "confirm_password": "abcdefgh"},
         "Password must include at least one letter and one number."),
        ({"confirm_password": "Different1"}, "Passwords do not match."),
        ({"confirm_password": ""}, "Please confirm your password."),
    ],
)
def test_register_validation_messages(submit, overrides, message):
    payload = {
        "full_name": "Alice Perera",
        "email": "alice@example.com",
        "password": "Password1",
        "confirm_password": "Password1",
    }
    payload.update(overrides)
    response = submit("/register", payload)
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)


def test_register_normalises_email_and_name(register, fetchone):
    response = register(email="  ALICE@Example.COM  ", full_name="  Alice   Perera  ")
    assert response.status_code == 302
    row = fetchone("SELECT * FROM users WHERE email = ?", ("alice@example.com",))
    assert row is not None
    assert row["full_name"] == "Alice Perera"


def test_login_success_sets_session(client, user, login):
    response = login(user["email"])
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    with client.session_transaction() as session:
        assert session.get("_user_id") == user["id"]


def test_login_wrong_password_generic_error(user, login, page_text):
    response = login(user["email"], "WrongPassword1")
    assert response.status_code == 400
    body = page_text(response)
    assert "Invalid email address or password." in body
    assert "Password is correct" not in body


def test_login_unknown_email_uses_same_error(user, login, page_text):
    known = login(user["email"], "WrongPassword1")
    unknown = login("missing@example.com", "WrongPassword1")
    assert known.status_code == unknown.status_code == 400
    assert "Invalid email address or password." in page_text(known)
    assert "Invalid email address or password." in page_text(unknown)


def test_login_rotates_csrf_token(client, user, csrf_token, login):
    with client.session_transaction() as session:
        before = session.get("_csrf_token")
    login(user["email"])
    with client.session_transaction() as session:
        after = session.get("_csrf_token")
    assert before
    assert after
    assert before != after


@pytest.mark.parametrize(
    "target",
    [
        "//evil.example.com",
        "http://evil.example.com/tasks",
        "https://evil.example.com",
        "\\\\evil.example.com",
        "/\\evil.example.com",
    ],
)
def test_login_ignores_external_redirects(user, login, target):
    response = login(user["email"], next_url=target)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_login_honours_local_next(user, login):
    response = login(user["email"], next_url="/tasks?status=todo")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/tasks?status=todo")


def test_logout_clears_session(client, user, login, submit):
    login(user["email"])
    response = submit("/logout")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    with client.session_transaction() as session:
        assert "_user_id" not in session


def test_logout_requires_post(client, logged_in):
    response = client.get("/logout")
    assert response.status_code == 405


@pytest.mark.parametrize(
    "path",
    ["/", "/tasks", "/tasks/add", "/projects", "/projects/add", "/reports"],
)
def test_protected_pages_redirect_to_login(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert "/login?next=" in response.headers["Location"]


def test_login_redirect_preserves_destination(client):
    response = client.get("/tasks")
    assert response.status_code == 302
    assert "next=/" in response.headers["Location"]


def test_csrf_missing_is_rejected(client):
    response = client.post(
        "/login", data={"email": "a@example.com", "password": "Password1"}
    )
    assert response.status_code == 400


def test_csrf_invalid_is_rejected(client, csrf_token):
    response = client.post(
        "/login",
        data={
            "email": "a@example.com",
            "password": "Password1",
            "csrf_token": "wrong-token",
        },
    )
    assert response.status_code == 400


def test_stale_session_is_cleared(app, client, user, login):
    login(user["email"])
    with app.app_context():
        database.get_db().execute("DELETE FROM users WHERE id = ?", (user["id"],))
    response = client.get("/")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_authenticated_user_is_redirected_away_from_login(client, logged_in):
    response = client.get("/login")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_authenticated_user_is_redirected_away_from_register(client, logged_in):
    response = client.get("/register")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_password_never_appears_in_response(user, login):
    response = login(user["email"])
    assert "Password1" not in response.get_data(as_text=True)


def test_registration_requires_matching_confirmation(register, page_text):
    response = register(password="Password1", confirm_password="Password2")
    assert response.status_code == 400
    assert "Passwords do not match." in page_text(response)

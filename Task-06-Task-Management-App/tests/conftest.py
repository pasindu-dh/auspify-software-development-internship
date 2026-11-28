"""Shared pytest fixtures for the Auspify Task Management App.

Every test receives a brand-new SQLite file in pytest's temporary directory,
so the real instance database is never touched.
"""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
from app import CSRF_SESSION_KEY, create_app  # noqa: E402

DEFAULT_PASSWORD = "Password1"
_HASH_CACHE: dict[str, str] = {}


def hash_for(password: str) -> str:
    if password not in _HASH_CACHE:
        _HASH_CACHE[password] = generate_password_hash(password)
    return _HASH_CACHE[password]


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE": str(tmp_path / "test_tasks.db"),
        }
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def app_ctx(app):
    with app.app_context():
        yield app


@pytest.fixture()
def db(app_ctx):
    return database.get_db()


@pytest.fixture()
def fetchone(app):
    def _fetchone(sql: str, parameters: tuple = ()):
        with app.app_context():
            row = database.get_db().execute(sql, parameters).fetchone()
            return dict(row) if row is not None else None

    return _fetchone


@pytest.fixture()
def fetchall(app):
    def _fetchall(sql: str, parameters: tuple = ()):
        with app.app_context():
            rows = database.get_db().execute(sql, parameters).fetchall()
            return [dict(row) for row in rows]

    return _fetchall


@pytest.fixture()
def page_text():
    def _page_text(response) -> str:
        return response.get_data(as_text=True)

    return _page_text


@pytest.fixture()
def csrf_token(client):
    token = secrets.token_urlsafe(32)
    with client.session_transaction() as session:
        session[CSRF_SESSION_KEY] = token
    return token


@pytest.fixture()
def submit(client):
    def _submit(url: str, data: dict | None = None, **kwargs):
        with client.session_transaction() as session:
            token = session.get(CSRF_SESSION_KEY)
            if not token:
                token = secrets.token_urlsafe(32)
                session[CSRF_SESSION_KEY] = token
        payload = dict(data or {})
        payload.setdefault("csrf_token", token)
        return client.post(url, data=payload, **kwargs)

    return _submit


@pytest.fixture()
def make_user(app_ctx):
    counter = {"value": 0}

    def _make(
        full_name: str | None = None,
        email: str | None = None,
        password: str = DEFAULT_PASSWORD,
    ) -> dict:
        counter["value"] += 1
        full_name = full_name or f"Test User {counter['value']}"
        email = email or f"user{counter['value']}@example.com"
        user_id = database.create_user(
            full_name, email, hash_for(password)
        )
        return database.get_user_by_id(user_id)

    return _make


@pytest.fixture()
def user(make_user):
    return make_user()


@pytest.fixture()
def other_user(make_user):
    return make_user(full_name="Other User", email="other@example.com")


@pytest.fixture()
def login(submit):
    def _login(
        email: str,
        password: str = DEFAULT_PASSWORD,
        next_url: str | None = None,
        **kwargs,
    ):
        payload = {"email": email, "password": password}
        if next_url is not None:
            payload["next"] = next_url
        return submit("/login", payload, **kwargs)

    return _login


@pytest.fixture()
def register(submit):
    def _register(
        email: str = "new@example.com",
        password: str = DEFAULT_PASSWORD,
        full_name: str = "New User",
        confirm_password: str | None = None,
        **kwargs,
    ):
        confirm = password if confirm_password is None else confirm_password
        return submit(
            "/register",
            {
                "full_name": full_name,
                "email": email,
                "password": password,
                "confirm_password": confirm,
            },
            **kwargs,
        )

    return _register


@pytest.fixture()
def logged_in(client, user, login):
    response = login(user["email"])
    assert response.status_code == 302
    return user


@pytest.fixture()
def make_project(app_ctx):
    def _make(user_id: int, name: str = "Project", **overrides) -> int:
        data = {
            "name": name,
            "description": overrides.pop("description", ""),
            "color": overrides.pop("color", "#2563eb"),
        }
        data.update(overrides)
        return database.create_project(user_id, data)

    return _make


@pytest.fixture()
def make_task(app_ctx):
    counter = {"value": 0}

    def _make(user_id: int, **overrides) -> int:
        counter["value"] += 1
        data = {
            "title": f"Task {counter['value']}",
            "description": "",
            "project_id": None,
            "priority": "medium",
            "status": "todo",
            "due_date": None,
        }
        data.update(overrides)
        return database.create_task(user_id, data)

    return _make

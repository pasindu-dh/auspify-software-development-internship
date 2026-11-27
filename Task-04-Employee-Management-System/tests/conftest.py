"""Shared pytest fixtures for the Employee Management System.

Every test receives a brand-new SQLite file in pytest's temporary directory,
so the real instance database is never touched.
"""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
from app import CSRF_SESSION_KEY, create_app  # noqa: E402

VALID_DEPARTMENT = {
    "department_code": "ENG",
    "department_name": "Engineering",
    "description": "Software engineering and technology.",
}

VALID_EMPLOYEE_FORM = {
    "first_name": "Nimal",
    "last_name": "Perera",
    "email": "nimal.perera@example.com",
    "phone": "+94 71 234 5678",
    "gender": "Male",
    "date_of_birth": "1990-05-14",
    "address": "12 Galle Road, Colombo 03",
    "department_id": "",
    "job_title": "Software Engineer",
    "employment_type": "Full-Time",
    "hire_date": "2024-01-15",
    "employment_status": "Active",
    "emergency_contact": "Sunil Perera (Father)",
    "emergency_phone": "+94 77 765 4321",
    "notes": "Test employee",
}

VALID_EMPLOYEE_DATA = {
    "first_name": "Nimal",
    "last_name": "Perera",
    "email": "nimal.perera@example.com",
    "phone": "+94 71 234 5678",
    "gender": "Male",
    "date_of_birth": "1990-05-14",
    "address": "12 Galle Road, Colombo 03",
    "department_id": None,
    "job_title": "Software Engineer",
    "employment_type": "Full-Time",
    "hire_date": "2024-01-15",
    "employment_status": "Active",
    "emergency_contact": "Sunil Perera (Father)",
    "emergency_phone": "+94 77 765 4321",
    "notes": "Test employee",
}


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE": str(tmp_path / "test_employees.db"),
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
    """A direct connection for constraint and invariant checks."""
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
    """Place a known CSRF token in the test client's signed session."""
    token = secrets.token_urlsafe(32)
    with client.session_transaction() as session:
        session[CSRF_SESSION_KEY] = token
    return token


@pytest.fixture()
def submit(client, csrf_token):
    """POST helper that injects the CSRF token into every submission."""

    def _submit(url: str, data: dict | None = None, **kwargs):
        payload = dict(data or {})
        payload.setdefault("csrf_token", csrf_token)
        return client.post(url, data=payload, **kwargs)

    return _submit


@pytest.fixture()
def make_department(app_ctx):
    counter = {"value": 0}

    def _make(**overrides) -> int:
        counter["value"] += 1
        data = {
            "department_code": f"T{counter['value']:02d}",
            "department_name": f"Test Department {counter['value']}",
            "description": "A test department.",
        }
        data.update(overrides)
        return database.create_department(**data)

    return _make


@pytest.fixture()
def department_id(make_department):
    return make_department(
        department_code="ENG",
        department_name="Engineering",
        description="Software engineering and technology.",
    )


@pytest.fixture()
def make_employee(app_ctx, make_department):
    counter = {"value": 0}
    default_department = {"id": None}

    def _make(**overrides) -> int:
        counter["value"] += 1
        if "department_id" in overrides:
            department = overrides["department_id"]
        else:
            if default_department["id"] is None:
                default_department["id"] = make_department()
            department = default_department["id"]

        data = dict(VALID_EMPLOYEE_DATA)
        data["email"] = f"employee{counter['value']}@example.com"
        data["department_id"] = department
        data.update(overrides)
        return database.create_employee(data)

    return _make


@pytest.fixture()
def employee_id(make_employee):
    return make_employee()


@pytest.fixture()
def employee_form(department_id, csrf_token):
    def _form(**overrides) -> dict[str, str]:
        data = {
            **VALID_EMPLOYEE_FORM,
            "department_id": str(department_id),
            "csrf_token": csrf_token,
        }
        for key, value in overrides.items():
            data[key] = "" if value is None else str(value)
        return data

    return _form


@pytest.fixture()
def department_form(csrf_token):
    def _form(**overrides) -> dict[str, str]:
        data = {**VALID_DEPARTMENT, "csrf_token": csrf_token}
        for key, value in overrides.items():
            data[key] = "" if value is None else str(value)
        return data

    return _form


@pytest.fixture()
def employee_row_payload():
    """Convert a database employee row back into an update payload."""

    def _payload(employee: dict, **overrides) -> dict:
        keys = (
            "first_name",
            "last_name",
            "email",
            "phone",
            "gender",
            "date_of_birth",
            "address",
            "department_id",
            "job_title",
            "employment_type",
            "hire_date",
            "employment_status",
            "emergency_contact",
            "emergency_phone",
            "notes",
        )
        data = {key: employee.get(key) for key in keys}
        data.update(overrides)
        return data

    return _payload

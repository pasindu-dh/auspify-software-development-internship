"""Shared pytest fixtures.

Every test gets a brand-new SQLite file in pytest's temporary directory, so the
real instance database is never touched.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
from app import create_app  # noqa: E402

VALID_BOOK = {
    "isbn": "9780132350884",
    "title": "Clean Code",
    "author": "Robert C. Martin",
    "publisher": "Prentice Hall",
    "publication_year": "2008",
    "category": "Technology",
    "quantity": "3",
    "description": "A handbook of agile software craftsmanship.",
}

VALID_MEMBER = {
    "full_name": "Amara Perera",
    "email": "amara@example.com",
    "phone": "+94 71 234 5678",
    "address": "12 Galle Road, Colombo",
}


@pytest.fixture()
def app(tmp_path):
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE": str(tmp_path / "test_library.db"),
        }
    )
    yield application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def book_payload():
    return dict(VALID_BOOK)


@pytest.fixture()
def member_payload():
    return dict(VALID_MEMBER)


@pytest.fixture()
def page_text():
    def _page_text(response) -> str:
        return response.get_data(as_text=True)

    return _page_text


@pytest.fixture()
def db(app):
    """A direct connection for constraint and invariant checks."""
    with app.app_context():
        connection = database.get_db()
        yield connection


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
def create_book(client, fetchone):
    def _create(**overrides):
        payload = {**VALID_BOOK, **overrides}
        response = client.post("/books/add", data=payload)
        assert response.status_code == 302, response.get_data(as_text=True)
        row = fetchone(
            "SELECT id FROM books WHERE title = ? ORDER BY id DESC LIMIT 1",
            (payload["title"],),
        )
        assert row is not None
        return row["id"]

    return _create


@pytest.fixture()
def create_member(client, fetchone):
    def _create(**overrides):
        payload = {**VALID_MEMBER, **overrides}
        payload["email"] = payload["email"].lower()
        response = client.post("/members/add", data=payload)
        assert response.status_code == 302, response.get_data(as_text=True)
        row = fetchone(
            "SELECT id FROM members WHERE email = ?", (payload["email"],)
        )
        assert row is not None
        return row["id"]

    return _create


@pytest.fixture()
def issue_loan(client, fetchone):
    def _issue(
        book_id: int,
        member_id: int,
        issue_date: str | None = None,
        due_date: str | None = None,
    ) -> int:
        start = issue_date or date.today().isoformat()
        due = due_date or (
            date.fromisoformat(start) + timedelta(days=14)
        ).isoformat()
        response = client.post(
            "/loans/issue",
            data={
                "book_id": str(book_id),
                "member_id": str(member_id),
                "issue_date": start,
                "due_date": due,
            },
        )
        assert response.status_code == 302, response.get_data(as_text=True)
        row = fetchone(
            "SELECT id FROM transactions ORDER BY id DESC LIMIT 1"
        )
        assert row is not None
        return row["id"]

    return _issue


@pytest.fixture()
def return_loan(client):
    def _return(
        transaction_id: int, return_date: str | None = None
    ):
        return client.post(
            f"/loans/{transaction_id}/return",
            data={"return_date": return_date or date.today().isoformat()},
        )

    return _return

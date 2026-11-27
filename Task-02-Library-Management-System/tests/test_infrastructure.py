"""Database, persistence, security and error-handling tests."""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta

import pytest

import database
from app import create_app


def _today() -> str:
    return date.today().isoformat()


def test_database_starts_clean(fetchone):
    for table in ("books", "members", "transactions"):
        assert fetchone(f"SELECT COUNT(*) AS total FROM {table}")["total"] == 0


def test_dashboard_empty_state(client, page_text):
    response = client.get("/")
    assert response.status_code == 200
    text = page_text(response)
    assert "No transactions yet" in text
    assert "Total Books" in text
    assert "0 catalogue titles" in text


def test_dashboard_statistics_are_calculated_live(
    app,
    client,
    page_text,
    create_book,
    create_member,
    issue_loan,
):
    first_book = create_book(quantity="2")
    create_book(title="Second Book", isbn="", quantity="1")
    member_id = create_member()
    issue_loan(first_book, member_id)

    with app.app_context():
        stats = database.dashboard_stats()

    assert stats["total_books"] == 3
    assert stats["total_titles"] == 2
    assert stats["available_books"] == 2
    assert stats["issued_books"] == 1
    assert stats["total_members"] == 1
    assert stats["overdue_books"] == 0

    response = client.get("/")
    text = page_text(response)
    assert "Clean Code" in text
    assert "Amara Perera" in text


def test_foreign_key_enforcement(app, db, create_book, create_member):
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1

    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """
            INSERT INTO transactions (book_id, member_id, issue_date, due_date)
            VALUES (9999, 9999, ?, ?)
            """,
            (_today(), _today()),
        )
    db.rollback()

    book_id = create_book(quantity="1")
    member_id = create_member()

    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """
            INSERT INTO transactions (book_id, member_id, issue_date, due_date)
            VALUES (?, ?, ?, ?)
            """,
            (
                book_id,
                member_id,
                date.today().isoformat(),
                (date.today() - timedelta(days=1)).isoformat(),
            ),
        )
    db.rollback()

    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """
            INSERT INTO transactions
                (book_id, member_id, issue_date, due_date, status, return_date)
            VALUES (?, ?, ?, ?, 'returned', NULL)
            """,
            (book_id, member_id, _today(), _today()),
        )
    db.rollback()


def test_active_loan_uniqueness_is_enforced_in_database(
    db, create_book, create_member
):
    book_id = create_book(quantity="2")
    member_id = create_member()

    db.execute(
        """
        INSERT INTO transactions (book_id, member_id, issue_date, due_date)
        VALUES (?, ?, ?, ?)
        """,
        (book_id, member_id, _today(), _today()),
    )
    db.commit()

    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            """
            INSERT INTO transactions (book_id, member_id, issue_date, due_date)
            VALUES (?, ?, ?, ?)
            """,
            (book_id, member_id, _today(), _today()),
        )
    db.rollback()


def test_data_persists_across_app_restarts(tmp_path, book_payload, member_payload):
    database_path = str(tmp_path / "persistent_library.db")

    first_app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE": database_path,
        }
    )
    first_client = first_app.test_client()
    assert (
        first_client.post("/books/add", data=book_payload).status_code == 302
    )
    assert (
        first_client.post("/members/add", data=member_payload).status_code
        == 302
    )

    second_app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key",
            "DATABASE": database_path,
        }
    )
    second_client = second_app.test_client()
    assert "Clean Code" in second_client.get("/books").get_data(as_text=True)
    assert "Amara Perera" in second_client.get("/members").get_data(
        as_text=True
    )


def test_sql_injection_shaped_search_is_safe(
    client, fetchone, page_text, create_book
):
    create_book()
    response = client.get(
        "/books", query_string={"q": "' OR 1=1 --"}
    )
    assert response.status_code == 200
    text = page_text(response)
    assert "No matching books" in text
    assert "Clean Code" not in text
    assert fetchone("SELECT COUNT(*) AS total FROM books")["total"] == 1


def test_user_content_is_html_escaped(client, page_text, book_payload):
    payload = dict(book_payload)
    payload.update(
        {
            "title": "<script>alert(1)</script>",
            "isbn": "",
            "category": "Reference",
        }
    )
    assert client.post("/books/add", data=payload).status_code == 302

    text = page_text(client.get("/books"))
    assert "<script>alert(1)</script>" not in text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in text


def test_invalid_form_submission_preserves_values(
    client, page_text, book_payload
):
    payload = dict(book_payload)
    payload.update(
        {
            "title": "",
            "author": "Author To Preserve",
            "publisher": "Publisher To Preserve",
        }
    )
    response = client.post("/books/add", data=payload)
    assert response.status_code == 400
    text = page_text(response)
    assert "Author To Preserve" in text
    assert "Publisher To Preserve" in text


def test_error_pages(client, page_text):
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert "404" in page_text(response)

    response = client.get("/books/1/delete")
    assert response.status_code == 405
    assert "405" in page_text(response)

    response = client.get("/members/1/delete")
    assert response.status_code == 405
    assert "405" in page_text(response)


def test_500_error_page(app, page_text):
    app.config["PROPAGATE_EXCEPTIONS"] = False

    @app.get("/boom")
    def boom():
        raise RuntimeError("intentional test error")

    response = app.test_client().get("/boom")
    assert response.status_code == 500
    assert "Something went wrong" in page_text(response)

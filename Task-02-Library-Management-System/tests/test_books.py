"""Book management tests."""

from __future__ import annotations

import pytest


def test_add_book(client, fetchone, page_text, book_payload):
    response = client.post(
        "/books/add", data=book_payload, follow_redirects=True
    )
    assert response.status_code == 200
    text = page_text(response)
    assert "was added to the catalogue" in text
    assert "Clean Code" in text

    row = fetchone("SELECT * FROM books WHERE title = ?", ("Clean Code",))
    assert row is not None
    assert row["isbn"] == "9780132350884"
    assert row["quantity"] == 3
    assert row["available_quantity"] == 3
    assert row["category"] == "Technology"


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("title", "", "Book title is required"),
        ("quantity", "0", "Quantity must be at least 1"),
        ("quantity", "abc", "Quantity must be a whole number"),
        ("isbn", "9780132350885", "valid ISBN"),
        ("publication_year", "3000", "Publication year must be between"),
    ],
)
def test_invalid_book_fields_are_rejected(
    client, fetchone, page_text, book_payload, field, value, message
):
    payload = dict(book_payload)
    payload[field] = value
    response = client.post("/books/add", data=payload)
    assert response.status_code == 400
    assert message.lower() in page_text(response).lower()
    assert fetchone("SELECT COUNT(*) AS total FROM books")["total"] == 0


def test_isbn_is_normalised_and_check_digit_enforced(
    client, fetchone, page_text, book_payload
):
    payload = dict(book_payload)
    payload.update(
        {
            "isbn": "0-13-235088-2",
            "title": "Clean Code (ISBN-10 edition)",
        }
    )
    response = client.post("/books/add", data=payload)
    assert response.status_code == 302
    row = fetchone(
        "SELECT * FROM books WHERE title = ?",
        ("Clean Code (ISBN-10 edition)",),
    )
    assert row["isbn"] == "0132350882"

    invalid = dict(book_payload)
    invalid.update({"isbn": "1234567890", "title": "Invalid ISBN"})
    response = client.post("/books/add", data=invalid)
    assert response.status_code == 400
    assert "check digit" in page_text(response).lower()


def test_duplicate_isbn_is_rejected(
    client, fetchone, page_text, book_payload, create_book
):
    create_book()
    duplicate = dict(book_payload)
    duplicate["title"] = "Another Clean Code"
    response = client.post("/books/add", data=duplicate)
    assert response.status_code == 400
    assert "isbn already exists" in page_text(response).lower()
    assert fetchone("SELECT COUNT(*) AS total FROM books")["total"] == 1


def test_duplicate_isbn_on_edit_is_rejected(
    client, page_text, book_payload, create_book, fetchone
):
    create_book()
    second = dict(book_payload)
    second.update({"title": "Refactoring", "isbn": ""})
    assert client.post("/books/add", data=second).status_code == 302
    second_row = fetchone(
        "SELECT id FROM books WHERE title = ?", ("Refactoring",)
    )

    duplicate = dict(second)
    duplicate["isbn"] = book_payload["isbn"]
    response = client.post(
        f"/books/{second_row['id']}/edit", data=duplicate
    )
    assert response.status_code == 400
    assert "already uses this isbn" in page_text(response).lower()


def test_book_search_and_category_filter(
    client, page_text, create_book, fetchone
):
    first_id = create_book()
    create_book(
        title="The Hobbit",
        author="J. R. R. Tolkien",
        isbn="",
        category="Fiction",
        quantity="2",
    )
    create_book(
        title="Refactoring",
        author="Martin Fowler",
        isbn="",
        category="Technology",
        quantity="1",
    )

    response = client.get("/books?q=Hobbit")
    text = page_text(response)
    assert "The Hobbit" in text
    assert "Refactoring" not in text

    response = client.get("/books?q=9780132350884")
    assert "Clean Code" in page_text(response)

    response = client.get(f"/books?q=BK-{first_id:04d}")
    text = page_text(response)
    assert "Clean Code" in text
    assert "The Hobbit" not in text

    response = client.get("/books?q=Fowler")
    assert "Refactoring" in page_text(response)

    response = client.get("/books?category=Technology")
    text = page_text(response)
    assert "Clean Code" in text
    assert "Refactoring" in text
    assert "The Hobbit" not in text

    response = client.get("/books?q=NoSuchBook")
    assert "No matching books" in page_text(response)


def test_edit_book_updates_fields_and_stock(
    client, fetchone, page_text, book_payload, create_book
):
    book_id = create_book()
    response = client.get(f"/books/{book_id}/edit")
    assert response.status_code == 200
    assert "Clean Code" in page_text(response)

    updated = dict(book_payload)
    updated.update(
        {
            "title": "Clean Code (Second Edition)",
            "publisher": "Pearson",
            "quantity": "5",
        }
    )
    response = client.post(f"/books/{book_id}/edit", data=updated)
    assert response.status_code == 302

    row = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert row["title"] == "Clean Code (Second Edition)"
    assert row["publisher"] == "Pearson"
    assert row["quantity"] == 5
    assert row["available_quantity"] == 5


def test_edit_quantity_cannot_drop_below_active_loans(
    client,
    fetchone,
    page_text,
    book_payload,
    create_book,
    create_member,
    issue_loan,
):
    book_id = create_book(quantity="2")
    member_a = create_member(email="a@example.com", full_name="Member A")
    member_b = create_member(email="b@example.com", full_name="Member B")
    issue_loan(book_id, member_a)
    issue_loan(book_id, member_b)

    row = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert row["available_quantity"] == 0
    assert row["quantity"] == 2

    too_small = dict(book_payload)
    too_small["quantity"] = "1"
    response = client.post(f"/books/{book_id}/edit", data=too_small)
    assert response.status_code == 400
    assert "on loan" in page_text(response).lower()

    row = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert row["quantity"] == 2
    assert row["available_quantity"] == 0

    larger = dict(book_payload)
    larger["quantity"] = "3"
    response = client.post(f"/books/{book_id}/edit", data=larger)
    assert response.status_code == 302
    row = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert row["quantity"] == 3
    assert row["available_quantity"] == 1


def test_delete_book_without_history(
    client, fetchone, page_text, create_book
):
    book_id = create_book()
    response = client.post(
        f"/books/{book_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "was deleted" in page_text(response)
    assert fetchone("SELECT * FROM books WHERE id = ?", (book_id,)) is None

    assert client.get(f"/books/{book_id}/delete").status_code == 405
    assert client.post("/books/9999/delete").status_code == 404


def test_delete_book_blocked_by_loans_and_history(
    client,
    fetchone,
    page_text,
    create_book,
    create_member,
    issue_loan,
    return_loan,
):
    book_id = create_book(quantity="1")
    member_id = create_member()
    transaction_id = issue_loan(book_id, member_id)

    response = client.post(
        f"/books/{book_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "active loans" in page_text(response).lower()
    assert fetchone("SELECT * FROM books WHERE id = ?", (book_id,)) is not None

    return_loan(transaction_id)
    response = client.post(
        f"/books/{book_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "transaction history" in page_text(response).lower()
    assert fetchone("SELECT * FROM books WHERE id = ?", (book_id,)) is not None


def test_edit_nonexistent_book_returns_404(client):
    assert client.get("/books/9999/edit").status_code == 404
    assert client.post("/books/9999/edit", data={}).status_code == 404

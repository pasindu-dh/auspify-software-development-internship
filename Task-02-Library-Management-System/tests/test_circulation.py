"""Issue, return, availability and overdue tests."""

from __future__ import annotations

from datetime import date, timedelta


def _today() -> str:
    return date.today().isoformat()


def _days_ago(days: int) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


def _days_ahead(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def test_issue_book_success(
    client, fetchone, page_text, create_book, create_member
):
    book_id = create_book(quantity="2")
    member_id = create_member()

    response = client.post(
        "/loans/issue",
        data={
            "book_id": str(book_id),
            "member_id": str(member_id),
            "issue_date": _today(),
            "due_date": _days_ahead(14),
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    text = page_text(response)
    assert "created" in text
    assert "Clean Code" in text

    transaction = fetchone(
        "SELECT * FROM transactions WHERE book_id = ? AND member_id = ?",
        (book_id, member_id),
    )
    assert transaction["status"] == "issued"
    assert transaction["return_date"] is None
    assert transaction["issue_date"] == _today()
    assert transaction["due_date"] == _days_ahead(14)

    book = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert book["available_quantity"] == 1
    assert book["quantity"] == 2


def test_issue_requires_member_and_book(client, page_text):
    response = client.post(
        "/loans/issue",
        data={
            "member_id": "",
            "book_id": "",
            "issue_date": _today(),
            "due_date": _days_ahead(14),
        },
    )
    assert response.status_code == 400
    text = page_text(response)
    assert "Select a member" in text
    assert "Select a book" in text


def test_unavailable_book_cannot_be_issued(
    client, fetchone, page_text, create_book, create_member, issue_loan
):
    book_id = create_book(quantity="1")
    first_member = create_member(email="first@example.com", full_name="First")
    second_member = create_member(
        email="second@example.com", full_name="Second"
    )
    issue_loan(book_id, first_member)

    response = client.post(
        "/loans/issue",
        data={
            "book_id": str(book_id),
            "member_id": str(second_member),
            "issue_date": _today(),
            "due_date": _days_ahead(14),
        },
    )
    assert response.status_code == 400
    assert "No copies" in page_text(response)
    assert fetchone("SELECT COUNT(*) AS total FROM transactions")["total"] == 1
    book = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert book["available_quantity"] == 0


def test_duplicate_active_loan_for_same_member_and_book(
    client, fetchone, page_text, create_book, create_member, issue_loan
):
    book_id = create_book(quantity="2")
    member_id = create_member()
    issue_loan(book_id, member_id)

    response = client.post(
        "/loans/issue",
        data={
            "book_id": str(book_id),
            "member_id": str(member_id),
            "issue_date": _today(),
            "due_date": _days_ahead(14),
        },
    )
    assert response.status_code == 400
    assert "already has an active loan" in page_text(response)
    assert fetchone("SELECT COUNT(*) AS total FROM transactions")["total"] == 1
    book = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert book["available_quantity"] == 1


def test_issue_rejects_invalid_dates_and_records(
    client, fetchone, page_text, create_book, create_member
):
    book_id = create_book(quantity="1")
    member_id = create_member()

    future = client.post(
        "/loans/issue",
        data={
            "book_id": str(book_id),
            "member_id": str(member_id),
            "issue_date": _days_ahead(1),
            "due_date": _days_ahead(15),
        },
    )
    assert future.status_code == 400
    assert "future" in page_text(future).lower()

    backwards = client.post(
        "/loans/issue",
        data={
            "book_id": str(book_id),
            "member_id": str(member_id),
            "issue_date": _today(),
            "due_date": _days_ago(1),
        },
    )
    assert backwards.status_code == 400
    assert "cannot be before" in page_text(backwards).lower()

    missing_member = client.post(
        "/loans/issue",
        data={
            "book_id": str(book_id),
            "member_id": "9999",
            "issue_date": _today(),
            "due_date": _days_ahead(14),
        },
    )
    assert missing_member.status_code == 400
    assert "not registered" in page_text(missing_member).lower()

    missing_book = client.post(
        "/loans/issue",
        data={
            "book_id": "9999",
            "member_id": str(member_id),
            "issue_date": _today(),
            "due_date": _days_ahead(14),
        },
    )
    assert missing_book.status_code == 400
    assert "no longer exists" in page_text(missing_book).lower()

    assert fetchone("SELECT COUNT(*) AS total FROM transactions")["total"] == 0


def test_backdated_loan_is_overdue_everywhere(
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
    transaction_id = issue_loan(
        book_id,
        member_id,
        issue_date=_days_ago(20),
        due_date=_days_ago(6),
    )

    response = client.get("/")
    assert response.status_code == 200
    assert "overdue loan needs attention" in page_text(response).lower()

    response = client.get("/loans")
    text = page_text(response)
    assert "Overdue" in text
    assert "6 days overdue" in text

    response = client.get("/reports?report=overdue")
    text = page_text(response)
    assert "Clean Code" in text
    assert "Overdue" in text

    return_loan(transaction_id)
    transaction = fetchone(
        "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
    )
    assert transaction["status"] == "returned"
    assert transaction["return_date"] == _today()

    response = client.get("/reports?report=returned")
    text = page_text(response)
    assert "Clean Code" in text
    assert "Returned Late" in text

    overdue_active = fetchone(
        """
        SELECT COUNT(*) AS total FROM transactions
        WHERE status = 'issued' AND due_date < date('now')
        """
    )["total"]
    assert overdue_active == 0
    response = client.get("/")
    assert "needs attention" not in page_text(response).lower()


def test_return_book_success(
    client,
    fetchone,
    page_text,
    create_book,
    create_member,
    issue_loan,
):
    book_id = create_book(quantity="1")
    member_id = create_member()
    transaction_id = issue_loan(book_id, member_id)

    response = client.post(
        f"/loans/{transaction_id}/return",
        data={"return_date": _today()},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "was returned" in page_text(response)

    transaction = fetchone(
        "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
    )
    assert transaction["status"] == "returned"
    assert transaction["return_date"] == _today()

    book = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert book["available_quantity"] == book["quantity"]

    response = client.get("/loans")
    assert "No books are on loan" in page_text(response)

    response = client.get("/reports?report=returned")
    assert "Clean Code" in page_text(response)


def test_duplicate_return_is_rejected(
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
    return_loan(transaction_id)

    response = client.post(
        f"/loans/{transaction_id}/return",
        data={"return_date": _today()},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "already been returned" in page_text(response)

    book = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert book["available_quantity"] == book["quantity"]


def test_invalid_return_dates_are_rejected(
    client,
    fetchone,
    page_text,
    create_book,
    create_member,
    issue_loan,
):
    book_id = create_book(quantity="1")
    member_id = create_member()
    transaction_id = issue_loan(
        book_id,
        member_id,
        issue_date=_days_ago(10),
        due_date=_days_ahead(4),
    )

    before_issue = client.post(
        f"/loans/{transaction_id}/return",
        data={"return_date": _days_ago(20)},
        follow_redirects=True,
    )
    assert "earlier than the issue date" in page_text(before_issue).lower()

    future = client.post(
        f"/loans/{transaction_id}/return",
        data={"return_date": _days_ahead(1)},
        follow_redirects=True,
    )
    assert "future" in page_text(future).lower()

    empty = client.post(
        f"/loans/{transaction_id}/return",
        data={"return_date": ""},
        follow_redirects=True,
    )
    assert "valid return date" in page_text(empty).lower()

    transaction = fetchone(
        "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
    )
    assert transaction["status"] == "issued"
    assert transaction["return_date"] is None


def test_return_nonexistent_transaction_returns_404(client):
    response = client.post(
        "/loans/9999/return", data={"return_date": _today()}
    )
    assert response.status_code == 404


def test_return_cannot_push_availability_above_quantity(
    client, db, fetchone, page_text, create_book, create_member, issue_loan
):
    book_id = create_book(quantity="1")
    member_id = create_member()
    transaction_id = issue_loan(book_id, member_id)

    db.execute(
        "UPDATE books SET available_quantity = quantity WHERE id = ?",
        (book_id,),
    )
    db.commit()

    response = client.post(
        f"/loans/{transaction_id}/return",
        data={"return_date": _today()},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "cannot exceed" in page_text(response).lower()

    transaction = fetchone(
        "SELECT * FROM transactions WHERE id = ?", (transaction_id,)
    )
    assert transaction["status"] == "issued"
    book = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert book["available_quantity"] == book["quantity"]


def test_availability_stays_bounded_across_many_loans(
    client,
    fetchone,
    page_text,
    create_book,
    create_member,
    issue_loan,
    return_loan,
):
    book_id = create_book(quantity="3")
    members = [
        create_member(email=f"member{i}@example.com", full_name=f"Member {i}")
        for i in range(1, 5)
    ]

    transaction_one = issue_loan(book_id, members[0])
    issue_loan(book_id, members[1])
    issue_loan(book_id, members[2])

    book = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert book["available_quantity"] == 0

    response = client.post(
        "/loans/issue",
        data={
            "book_id": str(book_id),
            "member_id": str(members[3]),
            "issue_date": _today(),
            "due_date": _days_ahead(14),
        },
    )
    assert response.status_code == 400
    assert "No copies" in page_text(response)

    return_loan(transaction_one)
    book = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert book["available_quantity"] == 1

    issue_loan(book_id, members[3])
    book = fetchone("SELECT * FROM books WHERE id = ?", (book_id,))
    assert book["available_quantity"] == 0
    assert book["available_quantity"] <= book["quantity"]
    assert (
        fetchone(
            "SELECT COUNT(*) AS total FROM transactions WHERE status = 'issued'"
        )["total"]
        == 3
    )

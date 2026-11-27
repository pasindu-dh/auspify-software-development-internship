"""Report generation and CSV export tests."""

from __future__ import annotations

from datetime import date, timedelta

REPORT_KEYS = [
    "inventory",
    "available",
    "issued",
    "returned",
    "overdue",
    "members",
    "transactions",
]

EXPECTED_FIRST_COLUMN = {
    "inventory": "Book ID",
    "available": "Book ID",
    "issued": "Transaction",
    "returned": "Transaction",
    "overdue": "Transaction",
    "members": "Member ID",
    "transactions": "Transaction",
}


def _today() -> str:
    return date.today().isoformat()


def _days_ago(days: int) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


def _days_ahead(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def test_all_reports_render(
    client, page_text, create_book, create_member, issue_loan
):
    book_id = create_book(quantity="2")
    member_id = create_member()
    issue_loan(book_id, member_id)

    for key in REPORT_KEYS:
        response = client.get(f"/reports?report={key}")
        assert response.status_code == 200, key
        text = page_text(response)
        assert "Library reports" in text
        assert "Report" in text or "Inventory" in text


def test_unknown_report_falls_back_to_inventory(client, page_text):
    response = client.get("/reports?report=does-not-exist")
    assert response.status_code == 200
    assert "Book Inventory" in page_text(response)


def test_inventory_report_search_and_category_filter(
    client, page_text, create_book
):
    create_book()
    create_book(
        title="The Hobbit",
        author="J. R. R. Tolkien",
        isbn="",
        category="Fiction",
        quantity="2",
    )

    response = client.get("/reports?report=inventory")
    text = page_text(response)
    assert "Book Inventory" in text
    assert "Clean Code" in text
    assert "The Hobbit" in text
    assert "Total copies" in text

    response = client.get("/reports?report=inventory&category=Technology")
    text = page_text(response)
    assert "Clean Code" in text
    assert "The Hobbit" not in text

    response = client.get("/reports?report=inventory&q=Hobbit")
    text = page_text(response)
    assert "The Hobbit" in text
    assert "Clean Code" not in text


def test_available_report_excludes_fully_loaned_books(
    client, page_text, create_book, create_member, issue_loan
):
    book_id = create_book(quantity="1")
    member_id = create_member()
    issue_loan(book_id, member_id)

    response = client.get("/reports?report=available")
    text = page_text(response)
    assert "Clean Code" not in text
    assert "No report data" in text

    response = client.get("/reports?report=inventory")
    assert "Clean Code" in page_text(response)


def test_issued_overdue_and_returned_reports(
    client,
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
        due_date=_days_ago(3),
    )

    response = client.get("/reports?report=issued")
    text = page_text(response)
    assert "Clean Code" in text
    assert "Overdue" in text

    response = client.get("/reports?report=overdue")
    text = page_text(response)
    assert "Clean Code" in text
    assert "Days overdue" in text

    response = client.get("/reports?report=returned")
    assert "Clean Code" not in page_text(response)

    return_loan(transaction_id)

    response = client.get("/reports?report=returned")
    text = page_text(response)
    assert "Clean Code" in text
    assert "Returned Late" in text

    response = client.get("/reports?report=overdue")
    assert "Clean Code" not in page_text(response)

    response = client.get("/reports?report=issued")
    assert "Clean Code" not in page_text(response)


def test_member_report_and_search(
    client, page_text, create_member, create_book, issue_loan
):
    book_id = create_book(quantity="1")
    amara = create_member()
    create_member(full_name="Nimal Silva", email="nimal@example.com")
    issue_loan(book_id, amara)

    response = client.get("/reports?report=members")
    text = page_text(response)
    assert "Amara Perera" in text
    assert "Nimal Silva" in text
    assert "Active loans" in text

    response = client.get("/reports?report=members&q=Amara")
    text = page_text(response)
    assert "Amara Perera" in text
    assert "Nimal Silva" not in text


def test_transaction_history_status_filter(
    client,
    page_text,
    create_book,
    create_member,
    issue_loan,
    return_loan,
):
    member_id = create_member()
    overdue_book = create_book(
        title="Overdue Book", isbn="", quantity="1"
    )
    returned_book = create_book(
        title="Returned Book", isbn="", quantity="1"
    )

    issue_loan(
        overdue_book,
        member_id,
        issue_date=_days_ago(20),
        due_date=_days_ago(5),
    )
    returned_transaction = issue_loan(returned_book, member_id)
    return_loan(returned_transaction)

    response = client.get("/reports?report=transactions")
    text = page_text(response)
    assert "Overdue Book" in text
    assert "Returned Book" in text

    response = client.get("/reports?report=transactions&status=returned")
    text = page_text(response)
    assert "Returned Book" in text
    assert "Overdue Book" not in text

    response = client.get("/reports?report=transactions&status=overdue")
    text = page_text(response)
    assert "Overdue Book" in text
    assert "Returned Book" not in text

    response = client.get("/reports?report=transactions&status=issued")
    text = page_text(response)
    assert "Overdue Book" in text
    assert "Returned Book" not in text


def test_date_filters(
    client,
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

    today = _today()
    tomorrow = _days_ahead(1)
    yesterday = _days_ago(1)

    response = client.get(
        f"/reports?report=returned&date_from={today}&date_to={today}"
    )
    assert "Clean Code" in page_text(response)

    response = client.get(
        f"/reports?report=returned&date_from={tomorrow}"
    )
    assert "Clean Code" not in page_text(response)

    response = client.get(
        f"/reports?report=members&date_to={yesterday}"
    )
    text = page_text(response)
    assert "Amara Perera" not in text
    assert "No report data" in text

    response = client.get(
        f"/reports?report=members&date_from={today}&date_to={today}"
    )
    assert "Amara Perera" in page_text(response)


def test_csv_export_for_every_report(
    client, create_book, create_member, issue_loan
):
    book_id = create_book(quantity="2")
    member_id = create_member()
    issue_loan(book_id, member_id)

    for key in REPORT_KEYS:
        response = client.get(f"/reports/export?report={key}")
        assert response.status_code == 200, key
        assert response.content_type.startswith("text/csv"), key
        disposition = response.headers.get("Content-Disposition", "")
        assert "attachment" in disposition
        assert f"library_{key}_" in disposition
        text = response.get_data(as_text=True)
        first_line = text.splitlines()[0]
        assert EXPECTED_FIRST_COLUMN[key] in first_line


def test_csv_export_respects_filters(client, create_book):
    create_book()
    create_book(
        title="The Hobbit",
        author="J. R. R. Tolkien",
        isbn="",
        category="Fiction",
        quantity="2",
    )

    response = client.get(
        "/reports/export?report=inventory&category=Technology"
    )
    text = response.get_data(as_text=True)
    assert "Clean Code" in text
    assert "The Hobbit" not in text

    response = client.get("/reports/export?report=inventory&q=Hobbit")
    text = response.get_data(as_text=True)
    assert "The Hobbit" in text
    assert "Clean Code" not in text


def test_csv_export_neutralises_formula_values(client, book_payload):
    payload = dict(book_payload)
    payload.update(
        {
            "title": "=1+1",
            "isbn": "",
            "category": "Reference",
        }
    )
    assert client.post("/books/add", data=payload).status_code == 302

    response = client.get("/reports/export?report=inventory")
    text = response.get_data(as_text=True)
    assert "'=1+1" in text


def test_report_filters_ignore_invalid_values(client, page_text):
    response = client.get(
        "/reports?report=nonsense&date_from=not-a-date&date_to=also-bad&status=wrong"
    )
    assert response.status_code == 200
    assert "Book Inventory" in page_text(response)

    response = client.get(
        "/reports/export?report=nonsense&date_from=bad&date_to=bad"
    )
    assert response.status_code == 200
    assert "library_inventory_" in response.headers.get(
        "Content-Disposition", ""
    )

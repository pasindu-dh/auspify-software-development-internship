"""Library member management tests."""

from __future__ import annotations

from datetime import date

import pytest


def test_register_member(client, fetchone, page_text, member_payload):
    response = client.post(
        "/members/add", data=member_payload, follow_redirects=True
    )
    assert response.status_code == 200
    text = page_text(response)
    assert "was registered" in text
    assert "Amara Perera" in text
    assert "amara@example.com" in text

    row = fetchone(
        "SELECT * FROM members WHERE email = ?", ("amara@example.com",)
    )
    assert row["full_name"] == "Amara Perera"
    assert row["registration_date"] == date.today().isoformat()


def test_duplicate_member_email_is_case_insensitive(
    client, fetchone, page_text, member_payload, create_member
):
    create_member()
    duplicate = dict(member_payload)
    duplicate.update(
        {
            "full_name": "Another Amara",
            "email": "AMARA@EXAMPLE.COM",
        }
    )
    response = client.post("/members/add", data=duplicate)
    assert response.status_code == 400
    assert "already exists" in page_text(response).lower()
    assert fetchone("SELECT COUNT(*) AS total FROM members")["total"] == 1


@pytest.mark.parametrize(
    "field,value,message",
    [
        ("full_name", "", "Full name is required"),
        ("email", "not-an-email", "valid email"),
        ("phone", "abc", "valid phone"),
        ("address", "x" * 300, "255 characters"),
    ],
)
def test_invalid_member_fields_are_rejected(
    client, fetchone, page_text, member_payload, field, value, message
):
    payload = dict(member_payload)
    payload[field] = value
    response = client.post("/members/add", data=payload)
    assert response.status_code == 400
    assert message.lower() in page_text(response).lower()
    assert fetchone("SELECT COUNT(*) AS total FROM members")["total"] == 0


def test_member_search(client, page_text, create_member):
    first_id = create_member()
    create_member(
        full_name="Nimal Silva",
        email="nimal@example.com",
        phone="+94 77 111 2222",
    )

    response = client.get("/members?q=Nimal")
    text = page_text(response)
    assert "Nimal Silva" in text
    assert "Amara Perera" not in text

    response = client.get("/members?q=amara@example.com")
    assert "Amara Perera" in page_text(response)

    response = client.get(f"/members?q=MB-{first_id:04d}")
    text = page_text(response)
    assert "Amara Perera" in text
    assert "Nimal Silva" not in text

    response = client.get("/members?q=Nobody")
    assert "No matching members" in page_text(response)


def test_edit_member(
    client, fetchone, page_text, member_payload, create_member
):
    member_id = create_member()
    response = client.get(f"/members/{member_id}/edit")
    assert response.status_code == 200
    assert "Amara Perera" in page_text(response)

    updated = dict(member_payload)
    updated.update(
        {
            "full_name": "Amara J. Perera",
            "phone": "+94 71 999 8888",
            "address": "New address, Kandy",
        }
    )
    response = client.post(f"/members/{member_id}/edit", data=updated)
    assert response.status_code == 302

    row = fetchone("SELECT * FROM members WHERE id = ?", (member_id,))
    assert row["full_name"] == "Amara J. Perera"
    assert row["phone"] == "+94 71 999 8888"
    assert row["address"] == "New address, Kandy"


def test_edit_member_to_duplicate_email_is_rejected(
    client, page_text, member_payload, create_member, fetchone
):
    create_member()
    create_member(full_name="Nimal Silva", email="nimal@example.com")
    second = fetchone(
        "SELECT id FROM members WHERE email = ?", ("nimal@example.com",)
    )

    duplicate = dict(member_payload)
    duplicate.update(
        {
            "full_name": "Nimal Silva",
            "email": "AMARA@EXAMPLE.COM",
        }
    )
    response = client.post(
        f"/members/{second['id']}/edit", data=duplicate
    )
    assert response.status_code == 400
    assert "already uses this email" in page_text(response).lower()


def test_delete_member_without_history(
    client, fetchone, page_text, create_member
):
    member_id = create_member()
    response = client.post(
        f"/members/{member_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "was deleted" in page_text(response)
    assert (
        fetchone("SELECT * FROM members WHERE id = ?", (member_id,)) is None
    )

    assert client.get(f"/members/{member_id}/delete").status_code == 405
    assert client.post("/members/9999/delete").status_code == 404


def test_delete_member_blocked_by_loans_and_history(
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
        f"/members/{member_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "books on loan" in page_text(response).lower()
    assert (
        fetchone("SELECT * FROM members WHERE id = ?", (member_id,))
        is not None
    )

    return_loan(transaction_id)
    response = client.post(
        f"/members/{member_id}/delete", follow_redirects=True
    )
    assert response.status_code == 200
    assert "transaction history" in page_text(response).lower()
    assert (
        fetchone("SELECT * FROM members WHERE id = ?", (member_id,))
        is not None
    )


def test_edit_nonexistent_member_returns_404(client):
    assert client.get("/members/9999/edit").status_code == 404
    assert client.post("/members/9999/edit", data={}).status_code == 404

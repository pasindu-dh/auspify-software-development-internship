"""Pure validation helpers for the Library Management System.

Nothing in this module imports Flask or SQLite, which keeps the rules easy to
unit-test and reusable from the seed script.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+?[0-9 ()\-.]{7,20}$")
ISBN_ALLOWED_PATTERN = re.compile(r"^[0-9Xx\-\s]+$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")

BOOK_FORM_FIELDS = (
    "isbn",
    "title",
    "author",
    "publisher",
    "publication_year",
    "category",
    "quantity",
    "description",
)
MEMBER_FORM_FIELDS = ("full_name", "email", "phone", "address")
ISSUE_FORM_FIELDS = ("member_id", "book_id", "issue_date", "due_date")

MAX_QUANTITY = 10_000
DEFAULT_LOAN_DAYS = 14


def collapse_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip())


def normalise_isbn(value: str) -> str:
    """Remove the separators people commonly type in ISBNs."""
    return re.sub(r"[\s-]", "", value.strip()).upper()


def is_valid_isbn(isbn: str) -> bool:
    """Validate an ISBN-10 or ISBN-13, including its check digit."""
    normalised = normalise_isbn(isbn)
    if len(normalised) == 10:
        if not re.fullmatch(r"\d{9}[\dX]", normalised):
            return False
        total = 0
        for position, character in enumerate(normalised):
            value = 10 if character == "X" else int(character)
            total += (10 - position) * value
        return total % 11 == 0

    if len(normalised) == 13:
        if not normalised.isdigit():
            return False
        total = sum(
            int(character) * (1 if position % 2 == 0 else 3)
            for position, character in enumerate(normalised)
        )
        return total % 10 == 0

    return False


def parse_iso_date(value: str) -> date | None:
    """Return a date for a strict YYYY-MM-DD string, or ``None``."""
    value = (value or "").strip()
    if not ISO_DATE_PATTERN.fullmatch(value):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def normalise_date_filter(value: str | None) -> str | None:
    """Keep a filter only when it is a real ISO date."""
    parsed = parse_iso_date(value or "")
    return parsed.isoformat() if parsed else None


def _optional(value: str) -> str | None:
    value = (value or "").strip()
    return value or None


def extract_book_form(form) -> dict[str, str]:
    data = {
        field: (form.get(field) or "").strip() for field in BOOK_FORM_FIELDS
    }
    data["title"] = collapse_whitespace(data["title"])
    data["author"] = collapse_whitespace(data["author"])
    data["publisher"] = collapse_whitespace(data["publisher"])
    data["category"] = collapse_whitespace(data["category"])
    data["isbn"] = normalise_isbn(data["isbn"])
    data["description"] = data["description"].strip()
    return data


def validate_book(data: dict[str, str], today: date | None = None) -> dict[str, str]:
    """Return a field -> message map; an empty map means the book is valid."""
    today = today or date.today()
    errors: dict[str, str] = {}

    title = data.get("title", "")
    if not title:
        errors["title"] = "Book title is required."
    elif len(title) > 200:
        errors["title"] = "Book title must be 200 characters or fewer."

    author = data.get("author", "")
    if not author:
        errors["author"] = "Author is required."
    elif len(author) > 120:
        errors["author"] = "Author must be 120 characters or fewer."

    isbn = data.get("isbn", "")
    if isbn and not is_valid_isbn(isbn):
        errors["isbn"] = "Enter a valid ISBN-10 or ISBN-13 (check digit failed)."

    publisher = data.get("publisher", "")
    if len(publisher) > 120:
        errors["publisher"] = "Publisher must be 120 characters or fewer."

    category = data.get("category", "")
    if len(category) > 60:
        errors["category"] = "Category must be 60 characters or fewer."

    year_value = data.get("publication_year", "")
    if year_value:
        if not re.fullmatch(r"\d{4}", year_value):
            errors["publication_year"] = "Publication year must be a four-digit year."
        else:
            year = int(year_value)
            if year < 1450 or year > today.year + 1:
                errors["publication_year"] = (
                    f"Publication year must be between 1450 and {today.year + 1}."
                )

    quantity_value = data.get("quantity", "")
    if not quantity_value:
        errors["quantity"] = "Quantity is required."
    elif not re.fullmatch(r"\d+", quantity_value):
        errors["quantity"] = "Quantity must be a whole number."
    else:
        quantity = int(quantity_value)
        if quantity < 1:
            errors["quantity"] = "Quantity must be at least 1."
        elif quantity > MAX_QUANTITY:
            errors["quantity"] = f"Quantity cannot exceed {MAX_QUANTITY:,}."

    description = data.get("description", "")
    if len(description) > 2000:
        errors["description"] = "Description must be 2,000 characters or fewer."

    return errors


def book_payload(data: dict[str, str]) -> dict:
    """Convert validated form strings into database-ready values."""
    year_value = data.get("publication_year", "")
    return {
        "isbn": _optional(data.get("isbn", "")),
        "title": data["title"],
        "author": data["author"],
        "publisher": _optional(data.get("publisher", "")),
        "publication_year": int(year_value) if year_value else None,
        "category": _optional(data.get("category", "")),
        "quantity": int(data["quantity"]),
        "description": _optional(data.get("description", "")),
    }


def extract_member_form(form) -> dict[str, str]:
    data = {
        field: (form.get(field) or "").strip() for field in MEMBER_FORM_FIELDS
    }
    data["full_name"] = collapse_whitespace(data["full_name"])
    data["email"] = data["email"].lower()
    data["phone"] = collapse_whitespace(data["phone"])
    data["address"] = collapse_whitespace(data["address"])
    return data


def validate_member(data: dict[str, str]) -> dict[str, str]:
    """Return a field -> message map; an empty map means the member is valid."""
    errors: dict[str, str] = {}

    full_name = data.get("full_name", "")
    if not full_name:
        errors["full_name"] = "Full name is required."
    elif len(full_name) < 2:
        errors["full_name"] = "Full name must be at least 2 characters."
    elif len(full_name) > 100:
        errors["full_name"] = "Full name must be 100 characters or fewer."

    email = data.get("email", "")
    if not email:
        errors["email"] = "Email address is required."
    elif len(email) > 120:
        errors["email"] = "Email address must be 120 characters or fewer."
    elif not EMAIL_PATTERN.fullmatch(email):
        errors["email"] = "Enter a valid email address."

    phone = data.get("phone", "")
    if phone:
        digits = re.sub(r"\D", "", phone)
        if not PHONE_PATTERN.fullmatch(phone) or not 7 <= len(digits) <= 15:
            errors["phone"] = "Enter a valid phone number (7–15 digits)."

    address = data.get("address", "")
    if len(address) > 255:
        errors["address"] = "Address must be 255 characters or fewer."

    return errors


def member_payload(data: dict[str, str]) -> dict:
    return {
        "full_name": data["full_name"],
        "email": data["email"].lower(),
        "phone": _optional(data.get("phone", "")),
        "address": _optional(data.get("address", "")),
    }


def default_due_date(issue_date: str | None = None) -> str:
    start = parse_iso_date(issue_date or "") or date.today()
    return (start + timedelta(days=DEFAULT_LOAN_DAYS)).isoformat()


def extract_issue_form(form) -> dict[str, str]:
    return {
        field: (form.get(field) or "").strip() for field in ISSUE_FORM_FIELDS
    }


def validate_issue(
    data: dict[str, str], today: date | None = None
) -> dict[str, str]:
    """Validate the fields that can be checked without database access."""
    today = today or date.today()
    errors: dict[str, str] = {}

    member_id = data.get("member_id", "")
    if not member_id:
        errors["member_id"] = "Select a member."
    elif not member_id.isdigit() or int(member_id) < 1:
        errors["member_id"] = "Select a valid member."

    book_id = data.get("book_id", "")
    if not book_id:
        errors["book_id"] = "Select a book."
    elif not book_id.isdigit() or int(book_id) < 1:
        errors["book_id"] = "Select a valid book."

    issue_date = parse_iso_date(data.get("issue_date", ""))
    if issue_date is None:
        errors["issue_date"] = "Enter a valid issue date."
    elif issue_date > today:
        errors["issue_date"] = "The issue date cannot be in the future."

    due_date = parse_iso_date(data.get("due_date", ""))
    if due_date is None:
        errors["due_date"] = "Enter a valid expected return date."
    elif issue_date is not None and due_date < issue_date:
        errors["due_date"] = (
            "The expected return date cannot be before the issue date."
        )

    return errors


def issue_payload(data: dict[str, str]) -> dict:
    return {
        "member_id": int(data["member_id"]),
        "book_id": int(data["book_id"]),
        "issue_date": data["issue_date"],
        "due_date": data["due_date"],
    }


def validate_return_date(
    value: str, issue_date: str, today: date | None = None
) -> str | None:
    """Return an error message for an invalid return date, or ``None``."""
    today = today or date.today()
    return_date = parse_iso_date(value)
    if return_date is None:
        return "Enter a valid return date."
    issued = parse_iso_date(issue_date)
    if issued is not None and return_date < issued:
        return "The return date cannot be earlier than the issue date."
    if return_date > today:
        return "The return date cannot be in the future."
    return None

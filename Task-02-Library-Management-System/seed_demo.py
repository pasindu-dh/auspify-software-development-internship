"""Insert optional demo data for the Library Management System.

The application itself always starts with a clean database.  This script is a
manual development aid used for screenshots and demonstrations.

Usage (PowerShell, with the virtual environment active):

    python seed_demo.py            # add only records that are missing
    python seed_demo.py --reset    # clear ALL library data, then reseed

Re-running without --reset is safe: books are matched by ISBN, members by
email, and each demo loan by its unique (book, member) pair.  No duplicates
are created.
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta

import database
import validators
from app import create_app


def make_isbn(base12: str) -> str:
    """Append the ISBN-13 check digit to a twelve-digit base."""
    if len(base12) != 12 or not base12.isdigit():
        raise ValueError(f"ISBN base must be 12 digits: {base12!r}")
    total = sum(
        int(character) * (1 if position % 2 == 0 else 3)
        for position, character in enumerate(base12)
    )
    check_digit = (10 - total % 10) % 10
    isbn = f"{base12}{check_digit}"
    assert validators.is_valid_isbn(isbn)
    return isbn


BOOKS = [
    {
        "base": "978013235088",
        "title": "Clean Code",
        "author": "Robert C. Martin",
        "publisher": "Prentice Hall",
        "year": 2008,
        "category": "Technology",
        "quantity": 3,
        "description": "A handbook of agile software craftsmanship.",
    },
    {
        "base": "978020161622",
        "title": "The Pragmatic Programmer",
        "author": "Andrew Hunt & David Thomas",
        "publisher": "Addison-Wesley",
        "year": 1999,
        "category": "Technology",
        "quantity": 2,
        "description": "Your journey to mastery, from journeyman to master.",
    },
    {
        "base": "978020163361",
        "title": "Design Patterns",
        "author": "Erich Gamma, Richard Helm, Ralph Johnson & John Vlissides",
        "publisher": "Addison-Wesley",
        "year": 1994,
        "category": "Technology",
        "quantity": 2,
        "description": "Elements of reusable object-oriented software.",
    },
    {
        "base": "978026110221",
        "title": "The Hobbit",
        "author": "J. R. R. Tolkien",
        "publisher": "George Allen & Unwin",
        "year": 1937,
        "category": "Fiction",
        "quantity": 3,
        "description": "There and back again with Bilbo Baggins.",
    },
    {
        "base": "978006112008",
        "title": "To Kill a Mockingbird",
        "author": "Harper Lee",
        "publisher": "J. B. Lippincott & Co.",
        "year": 1960,
        "category": "Fiction",
        "quantity": 2,
        "description": "A story of race and justice in the American South.",
    },
    {
        "base": "978045152493",
        "title": "1984",
        "author": "George Orwell",
        "publisher": "Secker & Warburg",
        "year": 1949,
        "category": "Fiction",
        "quantity": 2,
        "description": "A dystopian novel about surveillance and control.",
    },
    {
        "base": "978006231609",
        "title": "Sapiens",
        "author": "Yuval Noah Harari",
        "publisher": "Harper",
        "year": 2011,
        "category": "History",
        "quantity": 2,
        "description": "A brief history of humankind.",
    },
    {
        "base": "978055338016",
        "title": "A Brief History of Time",
        "author": "Stephen Hawking",
        "publisher": "Bantam Books",
        "year": 1988,
        "category": "Science",
        "quantity": 2,
        "description": "From the big bang to black holes.",
    },
    {
        "base": "978019878860",
        "title": "The Selfish Gene",
        "author": "Richard Dawkins",
        "publisher": "Oxford University Press",
        "year": 1976,
        "category": "Science",
        "quantity": 1,
        "description": "A gene-centred view of evolution.",
    },
    {
        "base": "978074327356",
        "title": "The Great Gatsby",
        "author": "F. Scott Fitzgerald",
        "publisher": "Charles Scribner's Sons",
        "year": 1925,
        "category": "Fiction",
        "quantity": 2,
        "description": "The Jazz Age story of Jay Gatsby.",
    },
    {
        "base": "978014143951",
        "title": "Pride and Prejudice",
        "author": "Jane Austen",
        "publisher": "Penguin Classics",
        "year": 1813,
        "category": "Literature",
        "quantity": 2,
        "description": "Elizabeth Bennet and Mr Darcy in Regency England.",
    },
    {
        "base": "978031676948",
        "title": "The Catcher in the Rye",
        "author": "J. D. Salinger",
        "publisher": "Little, Brown and Company",
        "year": 1951,
        "category": "Fiction",
        "quantity": 2,
        "description": "Holden Caulfield's journey through New York.",
    },
    {
        "base": "978054792822",
        "title": "The Lord of the Rings",
        "author": "J. R. R. Tolkien",
        "publisher": "George Allen & Unwin",
        "year": 1954,
        "category": "Fiction",
        "quantity": 2,
        "description": "The fellowship's quest to destroy the One Ring.",
    },
    {
        "base": "978043970818",
        "title": "Harry Potter and the Sorcerer's Stone",
        "author": "J. K. Rowling",
        "publisher": "Scholastic",
        "year": 1997,
        "category": "Children",
        "quantity": 3,
        "description": "A young wizard's first year at Hogwarts.",
    },
    {
        "base": "978006085052",
        "title": "The Alchemist",
        "author": "Paulo Coelho",
        "publisher": "HarperOne",
        "year": 1988,
        "category": "Fiction",
        "quantity": 2,
        "description": "A shepherd's journey in search of treasure.",
    },
    {
        "base": "978150113915",
        "title": "Thinking, Fast and Slow",
        "author": "Daniel Kahneman",
        "publisher": "Farrar, Straus and Giroux",
        "year": 2011,
        "category": "Business",
        "quantity": 1,
        "description": "The two systems that drive the way we think.",
    },
    {
        "base": "978030745454",
        "title": "The Immortal Life of Henrietta Lacks",
        "author": "Rebecca Skloot",
        "publisher": "Crown Publishers",
        "year": 2010,
        "category": "Science",
        "quantity": 1,
        "description": "The story behind the HeLa cells and the Lacks family.",
    },
    {
        "base": "978014044913",
        "title": "The Art of War",
        "author": "Sun Tzu",
        "publisher": "Penguin Classics",
        "year": 2005,
        "category": "History",
        "quantity": 2,
        "description": "The classic treatise on strategy and conflict.",
    },
    {
        "base": "978013468599",
        "title": "Effective Java",
        "author": "Joshua Bloch",
        "publisher": "Addison-Wesley",
        "year": 2017,
        "category": "Technology",
        "quantity": 2,
        "description": "Best practices for the Java platform.",
    },
    {
        "base": "978032135668",
        "title": "Effective C++",
        "author": "Scott Meyers",
        "publisher": "Addison-Wesley",
        "year": 2005,
        "category": "Technology",
        "quantity": 2,
        "description": "Fifty-five specific ways to improve your C++ programs.",
    },
]

MEMBERS = [
    ("Amara Perera", "amara.perera@example.com", "+94 71 234 5678", "12 Galle Road, Colombo", 120),
    ("Nimal Silva", "nimal.silva@example.com", "+94 77 345 6789", "45 Temple Street, Kandy", 95),
    ("Kavindi Fernando", "kavindi.fernando@example.com", "+94 76 456 7890", "8 Lake View, Galle", 80),
    ("Ruwan Jayasinghe", "ruwan.jayasinghe@example.com", "+94 70 567 8901", "23 Hill Lane, Nuwara Eliya", 65),
    ("Dilani Wijesinghe", "dilani.wijesinghe@example.com", "+94 71 678 9012", "67 Flower Road, Colombo", 50),
    ("Sanjay Kumar", "sanjay.kumar@example.com", "+94 77 789 0123", "9 Market Street, Jaffna", 45),
    ("Ishara Gunasekara", "ishara.gunasekara@example.com", "+94 76 890 1234", "31 Beach Road, Negombo", 38),
    ("Tharindu Bandara", "tharindu.bandara@example.com", "+94 70 901 2345", "5 Station Road, Kurunegala", 30),
    ("Anjali de Silva", "anjali.desilva@example.com", "+94 71 012 3456", "18 Park Avenue, Colombo", 22),
    ("Kasun Ratnayake", "kasun.ratnayake@example.com", "+94 77 123 4560", "54 Green Path, Gampaha", 14),
    ("Priya Nair", "priya.nair@example.com", "+94 76 234 5601", "2 Rose Lane, Colombo", 7),
    ("Mohamed Rizwan", "mohamed.rizwan@example.com", "+94 70 345 6701", "90 Main Street, Kalmunai", 3),
]

# (book index, member index, issue days ago, due offset from today, return days ago)
LOANS = [
    (0, 0, 5, 9, None),
    (3, 1, 2, 12, None),
    (6, 2, 8, 6, None),
    (2, 3, 1, 13, None),
    (4, 4, 10, 4, None),
    (15, 5, 3, 11, None),
    (18, 7, 6, 8, None),
    (5, 6, 30, -16, None),
    (7, 8, 21, -7, None),
    (9, 9, 18, -4, None),
    (12, 10, 25, -11, None),
    (1, 0, 40, -26, 30),
    (10, 1, 35, -21, 25),
    (11, 2, 28, -14, 20),
    (13, 3, 60, -46, 50),
    (14, 4, 50, -36, 28),
    (17, 5, 45, -31, 22),
    (19, 11, 33, -19, 15),
]


def _date_ago(days: int) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


def _date_from_today(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


def seed(reset: bool = False) -> None:
    app = create_app()
    with app.app_context():
        if reset:
            print("Clearing all existing library data (--reset)...")
            database.clear_all_data()

        book_ids: dict[int, int] = {}
        books_added = 0
        for index, book in enumerate(BOOKS):
            isbn = make_isbn(book["base"])
            existing = database.get_book_by_isbn(isbn)
            if existing is not None:
                book_ids[index] = existing["id"]
                continue

            book_id = database.create_book(
                {
                    "isbn": isbn,
                    "title": book["title"],
                    "author": book["author"],
                    "publisher": book["publisher"],
                    "publication_year": book["year"],
                    "category": book["category"],
                    "quantity": book["quantity"],
                    "description": book["description"],
                }
            )
            book_ids[index] = book_id
            books_added += 1

        member_ids: dict[int, int] = {}
        members_added = 0
        for index, (name, email, phone, address, days_ago) in enumerate(MEMBERS):
            existing = database.get_member_by_email(email)
            if existing is not None:
                member_ids[index] = existing["id"]
                continue

            member_id = database.create_member(
                {
                    "full_name": name,
                    "email": email,
                    "phone": phone,
                    "address": address,
                    "registration_date": _date_ago(days_ago),
                }
            )
            member_ids[index] = member_id
            members_added += 1

        loans_added = 0
        loans_skipped = 0
        return_dates_processed = 0
        for book_index, member_index, issue_days_ago, due_offset, return_days_ago in LOANS:
            book_id = book_ids[book_index]
            member_id = member_ids[member_index]
            issue_date = _date_ago(issue_days_ago)
            due_date = _date_from_today(due_offset)
            return_date = (
                _date_ago(return_days_ago)
                if return_days_ago is not None
                else None
            )

            existing = database.get_db().execute(
                """
                SELECT * FROM transactions
                WHERE book_id = ? AND member_id = ?
                ORDER BY id LIMIT 1
                """,
                (book_id, member_id),
            ).fetchone()

            if existing is not None:
                if return_date and existing["status"] == "issued":
                    try:
                        database.return_book(existing["id"], return_date)
                    except database.BusinessRuleError as error:
                        print(
                            f"  skipped return for {existing['id']}: {error}"
                        )
                    else:
                        return_dates_processed += 1
                loans_skipped += 1
                continue

            try:
                transaction_id = database.issue_book(
                    {
                        "book_id": book_id,
                        "member_id": member_id,
                        "issue_date": issue_date,
                        "due_date": due_date,
                    }
                )
                if return_date:
                    database.return_book(transaction_id, return_date)
            except database.BusinessRuleError as error:
                print(
                    f"  skipped loan for book {book_id} / member {member_id}: {error}"
                )
                loans_skipped += 1
            else:
                loans_added += 1

        stats = database.dashboard_stats()
        print()
        print(f"Database: {app.config['DATABASE']}")
        print(f"Books:        {books_added} added, {len(BOOKS) - books_added} already present")
        print(f"Members:      {members_added} added, {len(MEMBERS) - members_added} already present")
        print(f"Transactions: {loans_added} added, {loans_skipped} already present/skipped")
        if return_dates_processed:
            print(f"              {return_dates_processed} existing demo loan(s) updated to returned")
        print(
            f"Current state: {stats['total_books']} copies across "
            f"{stats['total_titles']} titles, {stats['total_members']} members, "
            f"{stats['issued_books']} active loans "
            f"({stats['overdue_books']} overdue)."
        )
        print()
        print("Demo data is ready. Start the app with: python app.py")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Add optional demo data to the library database."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete ALL books, members and transactions before reseeding.",
    )
    args = parser.parse_args()
    seed(reset=args.reset)


if __name__ == "__main__":
    main()

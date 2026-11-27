# Auspify Library — Library Management System

A complete, responsive **Library Management System** built with **Python, Flask, SQLite and Bootstrap 5** for the **Auspify Technologies Software Development Internship — Task 02**.

The application gives a librarian one place to manage the book catalogue, register members, issue and return books, search records, monitor overdue loans, and export professional reports as CSV files.

![Library dashboard](docs/screenshots/dashboard.png)

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Objectives](#2-objectives)
3. [Features](#3-features)
4. [Technology Stack](#4-technology-stack)
5. [Project Structure](#5-project-structure)
6. [Database Architecture](#6-database-architecture)
7. [How the Application Works](#7-how-the-application-works-beginners-guide)
8. [Business Rules and Validation](#8-business-rules-and-validation)
9. [Routes](#9-routes)
10. [Installation](#10-installation)
11. [Demo Data](#11-demo-data)
12. [Running the Tests](#12-running-the-tests)
13. [Reports and CSV Export](#13-reports-and-csv-export)
14. [Screenshots](#14-screenshots)
15. [Security and Quality Practices](#15-security-and-quality-practices)
16. [Error Handling](#16-error-handling)
17. [Known Limitations](#17-known-limitations)
18. [GitHub Publication](#18-github-publication)
19. [Technical Decisions](#19-technical-decisions)
20. [Author and Acknowledgements](#20-author-and-acknowledgements)

---

## 1. Project Overview

**Auspify Library** is a web-based library management system designed for a single library desk. It records physical books, the people who borrow them, and every issue/return transaction. All statistics are calculated live from SQLite — nothing on the dashboard is hardcoded.

The system focuses on the parts that matter most in daily library work:

- keeping the catalogue and stock quantities accurate;
- preventing invalid loans and duplicate returns;
- making overdue books easy to find;
- producing reports that can be opened in Excel or shared as CSV.

The interface follows the same professional admin design language as Task 01: a navy sidebar, blue accents, responsive cards, clean tables, inline validation and confirmation dialogs.

---

## 2. Objectives

1. Provide a complete book catalogue with add, view, update, delete, search and category filtering.
2. Register library members and prevent duplicate email addresses.
3. Issue available books to registered members and keep stock quantities correct.
4. Return books safely, including late returns and duplicate-return protection.
5. Identify overdue loans dynamically.
6. Generate seven operational reports with summaries and CSV export.
7. Store everything in a relational SQLite database with foreign keys, constraints and atomic transactions.
8. Validate every input on the server and present clear, friendly errors.
9. Deliver a responsive, accessible and consistent interface.
10. Verify the application with an automated pytest suite and document the results.

---

## 3. Features

### Dashboard

- Total copies, available copies, active loans, registered members and overdue loans — all live SQL aggregates.
- Catalogue title count and available-title count.
- Overdue alert banner with a direct link to the overdue report.
- Recent transactions with member, book, dates and status.
- Quick actions for adding books, registering members, issuing books and opening reports.
- System information panel.

### Book Management

- Automatic book IDs displayed as `BK-0001`, `BK-0002`, …
- ISBN, title, author, publisher, publication year, category, quantity, available quantity and description.
- Add, view, edit and delete books.
- Search by book ID, ISBN, title, author, publisher or category.
- Category filter and availability indicators.
- Book titles with no available copies are clearly marked **All on loan**.
- Quantity edits can never hide copies that are currently on loan.

### Member Management

- Automatic member IDs displayed as `MB-0001`, `MB-0002`, …
- Full name, email, phone, address and automatic registration date.
- Add, view, edit, search and delete members.
- Case-insensitive duplicate email prevention.
- Active-loan and total-loan counts shown on the member list.

### Issue Books

- Choose a registered member and a book with at least one available copy.
- Issue date and expected return date validation.
- Default 14-day loan period suggested by the interface.
- Live selected-book preview with current availability.
- Automatic stock decrement inside an atomic database transaction.
- Duplicate active loan protection for the same member and book.
- Transaction ID displayed as `TXN-0001`, `TXN-0002`, …

### Return Books

- Active loans list with search.
- Overdue rows highlighted with the number of days overdue.
- Return modal with the actual return date.
- Atomic status change and stock restoration.
- Duplicate returns rejected.
- Returns can never push available quantity above total quantity.
- Late returns are identified in the returned-books report.

### Search and Filtering

- Books: ID, ISBN, title, author, publisher, category; category dropdown.
- Members: ID, name, email, phone.
- Active loans: transaction ID, book, member name, member email.
- Reports: text search, category, status and date-range filters as relevant.

### Reports and CSV

Seven reports with summary tiles and export:

1. Book inventory
2. Available books
3. Issued books
4. Returned books
5. Overdue books
6. Library members
7. Transaction history

Each report can be exported as a CSV file that respects the current filters. Exported cells are neutralised against spreadsheet formula injection.

### User Experience

- Professional navy/blue/white design system.
- Responsive sidebar, tables, forms and statistics.
- Flash notifications with Bootstrap Icons.
- Confirmation dialogs for deletes and returns.
- Inline field errors with preserved values.
- Branded 404, 405 and 500 pages.
- Works on desktop, tablet and phone layouts.

---

## 4. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Backend | Python 3.13 | Application language |
| Web framework | Flask 3.1.3 | Routing, templates, request handling |
| Database | SQLite 3 (Python `sqlite3`) | Persistent relational storage |
| Frontend | HTML5, CSS3 | Structure and custom design system |
| UI framework | Bootstrap 5.3.3 (CDN) | Responsive grid, forms, modals |
| Icons/fonts | Bootstrap Icons 1.11.3, Google Fonts | Visual language |
| JavaScript | Vanilla JS | Sidebar, modals, date helper, book preview |
| Testing | pytest 9.2.0 | Automated test suite |
| Tooling | VS Code, Git, GitHub, Claude Code | Development workflow |

No ORM, no JavaScript framework, no build step and no Node.js dependency are required.

---

## 5. Project Structure

```text
Task-02-Library-Management-System/
├── app.py                      # Flask factory, routes, filters, CSV export, errors
├── database.py                 # Schema, connection lifecycle, DAO and report queries
├── validators.py               # Pure server-side validation and ISBN/date helpers
├── seed_demo.py                # Optional, manual demo-data seeder (safe reruns)
├── requirements.txt            # Flask and pytest versions
├── README.md
├── .gitignore
├── instance/
│   └── library_management.db   # Created automatically; gitignored
├── templates/
│   ├── base.html
│   ├── index.html              # Dashboard
│   ├── books.html
│   ├── add_book.html
│   ├── edit_book.html
│   ├── _book_form.html
│   ├── members.html
│   ├── add_member.html
│   ├── edit_member.html
│   ├── _member_form.html
│   ├── issue_book.html
│   ├── issued_books.html       # Active loans + return modal
│   ├── reports.html
│   ├── 404.html
│   ├── 405.html
│   └── 500.html
├── static/
│   ├── css/
│   │   ├── style.css           # Shared admin shell and components
│   │   └── library.css         # Library-specific components
│   ├── js/
│   │   └── script.js
│   └── images/
│       └── favicon.svg
├── tests/
│   ├── conftest.py             # pytest fixtures with temporary databases
│   ├── test_books.py
│   ├── test_members.py
│   ├── test_circulation.py
│   ├── test_reports.py
│   └── test_infrastructure.py
└── docs/
    ├── QA-REPORT.md
    └── screenshots/
        ├── dashboard.png
        ├── books.png
        ├── add-book.png
        ├── members.png
        ├── issue-book.png
        ├── issued-books.png
        ├── reports-inventory.png
        ├── reports-overdue.png
        ├── dashboard-mobile.png
        └── books-mobile.png
```

---

## 6. Database Architecture

The database file is **`instance/library_management.db`** and is created automatically on first start.

### Entity Relationship Diagram

```text
┌──────────────┐           ┌────────────────────┐           ┌──────────────┐
│    books     │ 1       * │    transactions    │ *       1 │   members    │
│──────────────│───────────│────────────────────│───────────│──────────────│
│ id (PK)      │           │ id (PK)            │           │ id (PK)      │
│ isbn         │           │ book_id (FK)       │           │ full_name    │
│ title        │           │ member_id (FK)     │           │ email        │
│ author       │           │ issue_date         │           │ phone        │
│ quantity     │           │ due_date           │           │ address      │
│ available_*  │           │ return_date        │           │ registration │
│ ...          │           │ status             │           │ ...          │
└──────────────┘           └────────────────────┘           └──────────────┘
```

One book can appear in many transactions. One member can appear in many transactions. Each transaction belongs to exactly one book and one member.

### Table: `books`

| Column | Type | Rules |
|---|---|---|
| `id` | INTEGER | Primary key, auto-increment |
| `isbn` | TEXT | Optional; unique when present; normalized ISBN-10/13 |
| `title` | TEXT | Required |
| `author` | TEXT | Required |
| `publisher` | TEXT | Optional |
| `publication_year` | INTEGER | Optional; 1450–2100 at DB level, current year + 1 in validation |
| `category` | TEXT | Optional |
| `quantity` | INTEGER | Required; `CHECK (quantity > 0)` |
| `available_quantity` | INTEGER | Required; `0 <= available_quantity <= quantity` |
| `description` | TEXT | Optional |
| `created_at` | TEXT | Automatic timestamp |

### Table: `members`

| Column | Type | Rules |
|---|---|---|
| `id` | INTEGER | Primary key, auto-increment |
| `full_name` | TEXT | Required |
| `email` | TEXT | Required; unique case-insensitively |
| `phone` | TEXT | Optional |
| `address` | TEXT | Optional |
| `registration_date` | TEXT | Automatic ISO date |
| `created_at` | TEXT | Automatic timestamp |

### Table: `transactions`

| Column | Type | Rules |
|---|---|---|
| `id` | INTEGER | Primary key, auto-increment |
| `book_id` | INTEGER | Required FK → `books.id`, `ON DELETE RESTRICT` |
| `member_id` | INTEGER | Required FK → `members.id`, `ON DELETE RESTRICT` |
| `issue_date` | TEXT | Required ISO date |
| `due_date` | TEXT | Required; `due_date >= issue_date` |
| `return_date` | TEXT | NULL while active; date when returned |
| `status` | TEXT | `issued` or `returned` |
| `created_at` | TEXT | Automatic timestamp |

### Integrity Constraints

- **Foreign keys enabled** with `PRAGMA foreign_keys = ON` on every connection.
- **Unique member email** through a `COLLATE NOCASE` unique index.
- **Unique ISBN** through a partial unique index that ignores `NULL` values.
- **One active loan per member + book** through a partial unique index:
  ```sql
  CREATE UNIQUE INDEX idx_transactions_active_loan
      ON transactions (book_id, member_id)
      WHERE status = 'issued';
  ```
- **Stock invariant** — `0 <= available_quantity <= quantity` — enforced by a CHECK constraint.
- **Status consistency** — an issued transaction has no return date; a returned transaction must have one.
- **Date consistency** — a due date cannot precede the issue date, and a return date cannot precede the issue date.
- Indexes support status, due date, member, book and issue-date lookups.

### Primary Keys and Foreign Keys (Beginner Explanation)

- A **primary key** is a column that uniquely identifies each row. `books.id`, `members.id` and `transactions.id` are primary keys.
- A **foreign key** is a column that points to a primary key in another table. `transactions.book_id` points to `books.id`; `transactions.member_id` points to `members.id`.
- These links form **one-to-many relationships**: one book has many transactions; one member has many transactions.
- `ON DELETE RESTRICT` means SQLite refuses to delete a book or member while transactions still reference it. The Python layer checks this first and shows a friendly message.
- Foreign keys protect the **referential integrity** of the database: a transaction can never point to a book or member that does not exist.

### Database Initialisation

`database.init_app()`:

1. creates `instance/` if needed;
2. opens a request-scoped SQLite connection;
3. executes the idempotent schema (`CREATE TABLE/INDEX IF NOT EXISTS`);
4. registers connection cleanup at the end of each request.

The application starts with an **empty database by default**. Demo data is inserted only when `seed_demo.py` is run manually.

---

## 7. How the Application Works (Beginner's Guide)

### 7.1 A Flask request in this project

```text
Browser request
      ↓
Flask route in app.py
      ↓
validators.py checks the submitted form
      ↓
database.py runs parameterized SQL through sqlite3
      ↓
SQLite reads/writes instance/library_management.db
      ↓
Flask renders a Jinja template (or redirects with a flash message)
      ↓
Browser receives HTML
```

- `app.py` contains **no SQL**. It coordinates requests, validation, database calls and templates.
- `database.py` contains **all SQL**. It returns plain dictionaries to the routes.
- `validators.py` contains **pure Python validation** and imports neither Flask nor SQLite, which makes it easy to test.
- Templates only display data; they never decide whether a loan is valid.

### 7.2 Issuing a book

Issuing changes two tables, so it must be **atomic** — both changes succeed or neither does.

```text
BEGIN IMMEDIATE
  confirm member exists
  confirm book exists
  confirm available_quantity > 0
  confirm no active loan for this member + book
  UPDATE books
     SET available_quantity = available_quantity - 1
     WHERE id = ? AND available_quantity > 0
  INSERT INTO transactions (..., status = 'issued')
COMMIT
```

- `BEGIN IMMEDIATE` reserves the write lock before the checks, preventing two simultaneous requests from both taking the last copy.
- The `WHERE available_quantity > 0` clause is a second guard. If it updates zero rows, the whole transaction is rolled back.
- The partial unique index rejects duplicate active loans even if two requests race past the Python check.
- If anything fails, `ROLLBACK` restores the previous state.

### 7.3 Returning a book

```text
BEGIN IMMEDIATE
  load the transaction
  confirm it is still 'issued' and has no return date
  confirm return_date >= issue_date and return_date <= today
  UPDATE transactions SET status = 'returned', return_date = ?
     WHERE id = ? AND status = 'issued'
  UPDATE books SET available_quantity = available_quantity + 1
     WHERE id = ? AND available_quantity < quantity
COMMIT
```

- Updating the transaction with `WHERE status = 'issued'` makes a second return update zero rows, so the request is rejected.
- Updating the book with `available_quantity < quantity` guarantees stock can never exceed the number of copies the library owns.
- Both updates happen in one transaction, so a failure leaves the loan exactly as it was.

### 7.4 How available quantities stay correct

| Event | Available quantity |
|---|---|
| Book created | `available_quantity = quantity` |
| One copy issued | decreases by 1, only if > 0 |
| One copy returned | increases by 1, only if < quantity |
| Book quantity increased | new available = new quantity − copies currently on loan |
| Book quantity decreased | allowed only if new quantity >= copies currently on loan |

The number of copies on loan is always:

```text
copies_on_loan = quantity - available_quantity
```

A CHECK constraint guarantees this value is never negative and available quantity never exceeds the total.

### 7.5 How overdue is detected

Overdue is **calculated**, not stored as a stale status:

```sql
status = 'issued' AND due_date < date('now')
```

`return_date > due_date` identifies a late return after the book comes back. This means the database does not need a background job to mark loans as overdue — the answer is always current.

### 7.6 How reports and CSV export work

- `database.get_report(report_type, filters)` returns a dictionary with:
  - columns and rows,
  - summary statistics,
  - applied filters and empty-state text.
- The reports page renders that dictionary.
- The CSV route calls **the same function**, so the exported file always matches the on-screen report.
- `csv.writer` serializes the rows, and the response is sent with:
  - `Content-Type: text/csv; charset=utf-8`,
  - a dated `Content-Disposition` filename.

### 7.7 How automated tests work

Pytest creates a new Flask application for each test using a **temporary SQLite file**:

```python
application = create_app({
    "TESTING": True,
    "SECRET_KEY": "test-secret-key",
    "DATABASE": str(tmp_path / "test_library.db"),
})
```

Every test gets a clean schema, so tests are isolated and the real `instance/library_management.db` is never touched. Tests submit real HTTP requests through Flask's test client, then inspect the database to confirm that state changed correctly.

---

## 8. Business Rules and Validation

### Books

- Title is required (maximum 200 characters).
- Author is required (maximum 120 characters).
- ISBN is optional; when provided it must be a valid ISBN-10 or ISBN-13, including the check digit.
- Spaces and hyphens in ISBNs are removed; the normalized value is stored.
- Duplicate ISBNs are rejected case-insensitively.
- Publisher (120), category (60) and description (2,000) have length limits.
- Publication year must be a real four-digit year between 1450 and the next calendar year.
- Quantity must be a whole number between 1 and 10,000.
- Quantity cannot be reduced below the number of copies currently on loan.
- Books with any transaction history cannot be deleted; active loans receive a specific message asking for returns first.

### Members

- Full name is required (2–100 characters).
- Email is required, must be valid and is stored lowercase.
- Emails are unique case-insensitively.
- Phone is optional; when provided it must contain 7–15 digits and may use `+`, spaces, parentheses, dots or dashes.
- Address is optional (maximum 255 characters).
- Registration date is recorded automatically.
- Members with any transaction history cannot be deleted; active loans receive a specific message.

### Issuing

- Only registered members may borrow.
- Only books with `available_quantity > 0` may be issued.
- A member cannot have two active loans for the same book.
- Issue date cannot be in the future.
- Due date must be on or after the issue date.
- Backdated transactions are allowed so historical or already-overdue loans can be recorded; the interface defaults to today.

### Returning

- Only an active loan can be returned.
- Return date must be on or after the issue date and cannot be in the future.
- A loan cannot be returned twice.
- Returning restores exactly one available copy and never exceeds the total quantity.
- Late returns are allowed and flagged in reports.

### Deletion Policy (Audit-Safe)

The application deliberately blocks deletion of books or members that have **any** transaction history, not only active loans. Deleting them would either violate foreign keys or destroy circulation records needed for reports and audits. The message explains whether an active return is required or whether the record is protected by history.

---

## 9. Routes

| Method | URL | Endpoint | Purpose |
|---|---|---|---|
| `GET` | `/` | `dashboard` | Live statistics and recent transactions |
| `GET` | `/books` | `books` | Catalogue with search and category filter |
| `GET, POST` | `/books/add` | `add_book` | Register a book |
| `GET, POST` | `/books/<id>/edit` | `edit_book` | Update a book |
| `POST` | `/books/<id>/delete` | `delete_book` | Delete a book with guards |
| `GET` | `/members` | `members` | Member directory with search |
| `GET, POST` | `/members/add` | `add_member` | Register a member |
| `GET, POST` | `/members/<id>/edit` | `edit_member` | Update a member |
| `POST` | `/members/<id>/delete` | `delete_member` | Delete a member with guards |
| `GET, POST` | `/loans/issue` | `issue_book` | Create a loan (`?book_id=` prefill) |
| `GET` | `/loans` | `issued_books` | Active loans and return controls |
| `POST` | `/loans/<id>/return` | `return_book` | Process a return |
| `GET` | `/reports` | `reports` | Seven reports with filters |
| `GET` | `/reports/export` | `export_report` | CSV download for the current report |
| — | 404/405/500 | error handlers | Branded error pages |

Design conventions:

- Successful writes use **Post/Redirect/Get** with a flash message.
- Validation failures re-render the form with HTTP **400** and preserved values.
- Missing records return **404**.
- Deletions are **POST-only**; a direct GET returns **405**.
- All internal links use `url_for()`.

---

## 10. Installation

### Prerequisites

- Windows 10/11 (commands below are PowerShell), macOS or Linux
- Python 3.11+ (used here: Python 3.13.16)
- Internet access for the Bootstrap, icon and font CDNs

### Step 1 — Open the project

```powershell
cd D:\Project\Auspify\Task-02-Library-Management-System
```

### Step 2 — Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation for the current session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

You can also skip activation and call the interpreter directly:
`.\.venv\Scripts\python.exe app.py`

### Step 3 — Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` contains:

```text
Flask==3.1.3
pytest==9.2.0
```

### Step 4 — Run the application

```powershell
python app.py
```

Open **http://127.0.0.1:5000/** in a browser.

If port 5000 is already used by another project (for example Task 01), run:

```powershell
flask --app app run --debug --port 5001
```

Then open **http://127.0.0.1:5001/**.

The database is created automatically at `instance/library_management.db`.

### Step 5 — (Optional) Add demo data

```powershell
python seed_demo.py
```

See [Demo Data](#11-demo-data) for reset and cleanup commands.

---

## 11. Demo Data

The application is **clean by default**: first start creates empty tables and no records. The delivered workspace is left with an empty database; run the seeder only when you want to reproduce the screenshots or demonstrate the app.

`seed_demo.py` is a manual development aid for screenshots and demonstrations. It inserts:

- 20 books across 7 categories (40 physical copies),
- 12 members with registration dates,
- 18 transactions: 11 active (4 overdue) and 7 returned (including late returns).

```powershell
# Add missing demo records (safe to run again)
python seed_demo.py

# Delete ALL library data, then reseed
python seed_demo.py --reset
```

**Safe reruns:** books are matched by ISBN, members by email, and each demo loan by its unique book + member pair. Running the script again creates no duplicates.

The script is never called by the application or by tests:

- the app does not seed itself;
- pytest uses a separate temporary database for every test;
- the real database is gitignored.

### Returning to a completely clean database

Stop the app and delete the database file:

```powershell
Remove-Item .\instance\library_management.db
```

The next app start recreates the empty schema automatically.

---

## 12. Running the Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

or, with the virtual environment activated:

```powershell
python -m pytest -v
```

The suite contains **62 tests** in five files:

| File | Focus |
|---|---|
| `tests/test_books.py` | Book CRUD, search, categories, ISBN, quantity rules, delete guards |
| `tests/test_members.py` | Member CRUD, search, duplicate emails, delete guards |
| `tests/test_circulation.py` | Issue, return, stock invariants, invalid dates, overdue, duplicate returns |
| `tests/test_reports.py` | All seven reports, filters, summaries, CSV exports, formula safety |
| `tests/test_infrastructure.py` | Clean startup, live dashboard stats, persistence, foreign keys, errors, XSS/SQL injection safety |

Tests use `tmp_path` and a fresh `test_library.db` per test. The real instance database is never modified.

The full results and manual QA checklist are in **[docs/QA-REPORT.md](docs/QA-REPORT.md)**.

---

## 13. Reports and CSV Export

Open **Reports** in the sidebar. Choose a report from the tabs:

| Report | What it shows | Filters |
|---|---|---|
| Inventory | Every title, total copies, available and on loan | Search, category |
| Available | Titles with at least one copy on the shelf | Search, category |
| Issued | Active loans | Search, issue-date range |
| Returned | Completed loans, including late returns | Search, return-date range |
| Overdue | Active loans past their due date with days overdue | Search, issue-date range |
| Members | Members with active and total loan counts | Search, registration-date range |
| Transaction History | Full issue/return ledger | Search, status, issue-date range |

Each report includes summary tiles (titles, copies, loans, members, late returns, etc.) and an **Export CSV** button. The export calls the same query function as the page, so filters are preserved.

Example filename:

```text
library_inventory_20261127.csv
```

CSV cells beginning with `=`, `+`, `-` or `@` are prefixed with an apostrophe to prevent spreadsheet formula injection.

---

## 14. Screenshots

All screenshots were captured from the running application using the demo data.

### Dashboard

![Dashboard](docs/screenshots/dashboard.png)

### Book inventory

![Book inventory](docs/screenshots/books.png)

### Add a book

![Add book](docs/screenshots/add-book.png)

### Member directory

![Members](docs/screenshots/members.png)

### Issue a book

![Issue book](docs/screenshots/issue-book.png)

### Active loans and returns

![Issued books](docs/screenshots/issued-books.png)

### Inventory report

![Inventory report](docs/screenshots/reports-inventory.png)

### Overdue report

![Overdue report](docs/screenshots/reports-overdue.png)

### Responsive small-screen layout

| Dashboard | Book catalogue |
|---|---|
| ![Mobile dashboard](docs/screenshots/dashboard-mobile.png) | ![Mobile books](docs/screenshots/books-mobile.png) |

> On phones, wide data tables scroll horizontally inside their cards; the rest of the page stays within the viewport.

---

## 15. Security and Quality Practices

- **SQL injection prevention:** every query uses `?` or named parameters; no user input is concatenated into SQL.
- **XSS prevention:** Jinja auto-escaping is enabled; tests confirm that `<script>` content is rendered harmlessly.
- **Server-side validation is authoritative:** HTML constraints improve UX but can be bypassed; `validators.py` validates every submission again.
- **Atomic circulation operations:** issue and return use `BEGIN IMMEDIATE` plus conditional updates and rollback.
- **Database constraints as a final guard:** CHECK, UNIQUE, partial unique indexes and foreign keys protect invariants even if code changes.
- **Duplicate prevention:** case-insensitive member emails, normalized ISBNs and one active loan per member/book.
- **Audit-safe deletion:** records with transaction history cannot be deleted.
- **CSV hardening:** spreadsheet formula prefixes are neutralised on export.
- **Security headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`.
- **Error handling:** friendly 404/405/500 pages; failed writes roll back.
- **No secrets in source:** the development `SECRET_KEY` can be overridden with the `SECRET_KEY` environment variable.
- **Clean data separation:** `instance/*.db`, `.venv/`, caches and environment files are gitignored.

> This is an internship project without authentication. See [Known Limitations](#17-known-limitations) before exposing it publicly.

---

## 16. Error Handling

| Situation | Behaviour |
|---|---|
| Validation error | Re-render form with HTTP 400, inline messages, preserved values |
| Duplicate ISBN/email | Specific field message from application check or database exception |
| Missing record | Branded 404 page |
| GET on a POST-only delete route | Branded 405 page |
| Issue unavailable / duplicate | Inline error on the issue form; no stock change |
| Return already processed / invalid date | Flash danger message; loan unchanged |
| Delete with active loans or history | Flash message explaining what is required |
| Unexpected server error | Branded 500 page; transactions rolled back |
| Invalid report filters | Ignored safely; report still renders |

---

## 17. Known Limitations

- **No authentication or roles.** Every visitor is treated as the librarian. Add Flask-Login and authorization before public deployment.
- **No CSRF tokens.** The app has no accounts or privileged sessions; add Flask-WTF CSRF protection if it becomes multi-user or internet-facing.
- **SQLite is single-node.** It is ideal for a small library desk, but concurrent writes are serialized. PostgreSQL/MySQL would be appropriate for a larger multi-branch deployment.
- **No pagination.** Large catalogues would benefit from server-side pagination; the current tables are appropriate for internship-scale datasets.
- **No fine calculation, reservations, barcode scanning or email reminders.** These are outside the task scope.
- **Delete policy is stricter than the minimum requirement.** Books/members with any history are protected to preserve audit records.
- **CDN dependency.** Bootstrap, icons and fonts load from public CDNs; an offline deployment would need them vendored into `static/`.
- **Development server.** `python app.py` uses Flask's development server. Use a production WSGI server (e.g. Waitress/Gunicorn) behind a reverse proxy for deployment.
- **Screenshots use demo data.** The shipped database is gitignored; run `seed_demo.py` to reproduce the same data.

---

## 18. GitHub Publication

The project currently lives inside `D:\Project\Auspify`, alongside other internship tasks. Never commit `.venv/` or `instance/*.db`.

### Option A — Publish only Task 02 as a standalone repository (recommended for submission)

1. Create an empty repository on GitHub (no README, `.gitignore` or license).
2. Copy this folder to a clean location and initialise Git:

   ```powershell
   Copy-Item -Recurse . D:\Projects\Library-Management-System
   cd D:\Projects\Library-Management-System
   Remove-Item -Recurse -Force .venv
   Remove-Item -Force .\instance\library_management.db -ErrorAction SilentlyContinue
   git init
   git branch -M main
   git add .
   git status
   ```

3. Confirm that `git status` does **not** list `.venv/`, `__pycache__/`, `.pytest_cache/` or `instance/*.db`.
4. Commit and push:

   ```powershell
   git commit -m "feat: complete Task 02 Library Management System"
   git remote add origin https://github.com/<your-username>/<repo-name>.git
   git push -u origin main
   ```

### Option B — Commit inside the existing Auspify repository

```powershell
cd D:\Project\Auspify
git add Task-02-Library-Management-System
git commit -m "feat: complete Task 02 Library Management System"
git push
```

This publishes Task 02 inside the shared internship repository, which also contains the other tasks.

### Pre-publish checklist

- [ ] `python -m pytest -v` passes.
- [ ] `python seed_demo.py` has been tested (or the database is intentionally empty).
- [ ] Screenshots are present in `docs/screenshots/`.
- [ ] README and QA report are complete.
- [ ] `git status` shows no database, virtual environment or cache files.
- [ ] No personal access tokens or `.env` files are committed.

---

## 19. Technical Decisions

### Flask application factory

`create_app(test_config)` makes it easy to build a second app instance for tests with a temporary database. It also avoids a module-level app and keeps configuration explicit.

### All SQL in `database.py`

Routes stay readable, SQL is centralized, and every query is parameterized. The data layer returns dictionaries rather than `sqlite3.Row` objects, so templates and tests are simple.

### Pure `validators.py`

Validation has no Flask or SQLite dependency. It can be tested or reused from the seed script, and the rules are easy to audit.

### Derived overdue status

`status` only stores `issued` or `returned`. Overdue is computed from `due_date < date('now')`, so a long-running app cannot show stale "overdue" labels after dates change.

### Conditional updates plus database constraints

Application checks provide good messages; `BEGIN IMMEDIATE`, conditional `UPDATE ... WHERE` clauses, CHECK constraints and partial unique indexes provide correctness even under concurrency or future code changes.

### Clean by default, explicit demo data

Real deployments should not contain fake borrowers. The app starts empty; `seed_demo.py` is a deliberate, documented, repeatable developer tool.

### Audit-safe deletion

Foreign keys use `ON DELETE RESTRICT`, and the application blocks deletion of records with history. Reports and transaction history stay meaningful.

---

## 20. Author and Acknowledgements

Prepared as part of the **Auspify Technologies Software Development Internship — Task 02 (Library Management System)**.

- **Developer:** Pasindu Dilshan Hettiarachchi
- **Task:** Task 02 — Library Management System
- **Built with:** Flask, SQLite, Bootstrap 5, HTML5, CSS3 and JavaScript
- **Reference architecture:** Task 01 — Student Management System

Special thanks to Auspify Technologies for the internship brief and to the open-source Flask, Bootstrap and Bootstrap Icons communities.

---

### Quick Start (TL;DR)

```powershell
cd D:\Project\Auspify\Task-02-Library-Management-System
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python seed_demo.py        # optional demo data
python app.py              # open http://127.0.0.1:5000/
python -m pytest -v        # 62 automated tests
```

# EduManage — Student Management System

A professional, responsive student administration web application built with **Python**, **Flask**, **SQLite**, **Bootstrap 5** and **vanilla JavaScript**.

Created for **Auspify Technologies — Software Development Internship, Task 01**.

---

## Table of Contents

1. [Overview](#overview)
2. [Screenshots](#screenshots)
3. [Features](#features)
4. [Technology Stack](#technology-stack)
5. [Project Structure](#project-structure)
6. [Installation](#installation)
7. [Using the Application](#using-the-application)
8. [Database Design](#database-design)
9. [How the Application Works](#how-the-application-works)
10. [Testing](#testing)
11. [Security and Quality Practices](#security-and-quality-practices)
12. [Known Limitations](#known-limitations)
13. [Publishing to GitHub](#publishing-to-github)
14. [Acknowledgements](#acknowledgements)

---

## Overview

EduManage is a single-administrator student management system for a small educational institution. It provides a clean dashboard for monitoring enrolment, a searchable student directory, and complete create, read, update and delete (CRUD) workflows.

The application is deliberately built with a small, conventional stack. All data is persisted in a local SQLite database, all business rules are validated on the server, and the interface works on desktop, tablet and mobile screens.

**What makes it more than a basic CRUD exercise:**

- A complete administrative dashboard with live statistics and recent activity.
- A responsive, custom-designed interface rather than a stack of default forms.
- Field-level validation, preservation of user input after errors, and meaningful feedback.
- A dedicated data-access layer with parameterized SQL throughout.
- A confirmation dialog before destructive actions.
- Automated tests covering every required scenario, plus security edge cases.
- Clear separation between HTTP handling, validation and persistence.

The screenshots below use sample records. A fresh clone starts with an empty database, which is created automatically on first run.

---

## Screenshots

### Dashboard

![Dashboard with statistics, recent students and quick actions](docs/screenshots/dashboard.png)

### Student Directory and Search

![Student directory with search, student details and row actions](docs/screenshots/students.png)

### Add Student

![Student registration form with grouped fields and validation hints](docs/screenshots/add-student.png)

### Edit Student

![Edit student form with existing information pre-filled](docs/screenshots/edit-student.png)

### Delete Confirmation

![Confirmation dialog before deleting a student](docs/screenshots/delete-confirmation.png)

### Responsive Layout

<p>
  <img src="docs/screenshots/dashboard-mobile.png" alt="Dashboard on a 390 × 844 mobile viewport" width="320">
</p>

The mobile screenshot was captured with a true **390 × 844** emulated viewport. Browser measurements confirmed `innerWidth = 390`, `clientWidth = 390` and `scrollWidth = 390` — there is no horizontal page overflow; the table scrolls inside its card.

---

## Features

### Dashboard

- Total registered students.
- Number of distinct active courses.
- New registrations this month.
- Five most recently registered students with quick edit access.
- Quick actions to add a student or open the directory.
- System information panel (SQLite, instance storage, operational status).
- Friendly empty state when no students exist.

### Student management (CRUD)

- **Create** a student with an automatically generated student ID.
- **Read** all records in a responsive table and search them.
- **Update** any student, with the form pre-filled from the database.
- **Delete** a student after confirming through a modal dialog.
- Success notifications after registration, update and deletion.
- Meaningful empty states for “no students” and “no search results”.

### Search

Search by any of the following in one field:

- Student ID — `1`, `0001`, `STU-0001` or `stu-1` all match student 1.
- Full name.
- Email address.
- Course.

Search is case-insensitive, parameterized in SQL, and shows a dedicated no-results state with a clear-search action.

### Validation and error handling

Server-side validation is authoritative:

- Full name is required (2–100 characters).
- Email is required, format-checked, limited to 120 characters, and unique.
- Phone is required and must contain 7–15 digits; `+`, spaces, dots, parentheses and dashes are accepted.
- Gender must be one of the offered options.
- Date of birth must be a real date, no earlier than 1900 and not in the future.
- Course is required (maximum 100 characters).
- Address is optional (maximum 255 characters).

Invalid submissions return **HTTP 400**, re-display the form with the user's values intact, mark each invalid field, and show an inline explanation. Unknown student IDs return a styled **404** page.

### User interface

- Deep-navy sidebar and a professional blue, white and neutral palette.
- Bootstrap 5 components with a custom design layer.
- Consistent typography, spacing, iconography and card design.
- Sidebar becomes an off-canvas menu with a backdrop on tablets and phones.
- Responsive data tables and form grids.
- Accessible labels, `aria-*` attributes, focus styles and keyboard-dismissible navigation.
- Flash notifications auto-dismiss after six seconds; no excessive animation.

---

## Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Language | Python 3.13 | Backend logic |
| Web framework | Flask 3.1.3 | Routing, requests, templates, flash messages |
| Database | SQLite 3 (Python `sqlite3`) | Persistent student records |
| Templating | Jinja2 | Server-rendered HTML |
| Frontend | HTML5, CSS3, Bootstrap 5.3.3 | Layout and components |
| Icons / fonts | Bootstrap Icons, Google Fonts | Visual polish |
| Interactivity | Vanilla JavaScript | Responsive sidebar, delete modal, alerts |
| Testing | Python `unittest` + Flask test client | Automated HTTP and database tests |

No ORM, frontend framework or build tool is used. The application is intentionally simple to run and understand.

---

## Project Structure

```text
Task-01-Student-Management-System/
│
├── app.py                     # Flask app factory, routes, filters, handlers
├── database.py                # All SQLite operations and schema
├── validators.py              # Input cleaning and server-side validation
├── requirements.txt           # Python dependencies
├── README.md                  # This document
├── .gitignore                 # Excludes venv, database, caches and secrets
│
├── instance/                  # Created automatically at runtime (git-ignored)
│   └── student_management.db
│
├── templates/
│   ├── base.html              # Sidebar, top bar, flash messages, footer
│   ├── index.html             # Dashboard
│   ├── students.html          # Student directory, search and delete modal
│   ├── add_student.html       # Registration page
│   ├── edit_student.html      # Update page
│   ├── _student_form.html     # Shared form partial for add/edit
│   ├── 404.html               # Page-not-found view
│   ├── 405.html               # Method-not-allowed view
│   └── 500.html               # Server-error view
│
├── static/
│   ├── css/style.css          # Custom design system and responsive rules
│   ├── js/script.js           # Sidebar, delete modal, flash auto-dismiss
│   └── images/                # Favicon and reserved local image assets
│
├── tests/
│   ├── __init__.py
│   └── test_app.py            # 19 automated tests
│
└── docs/
    ├── QA-REPORT.md           # Final quality-assurance report
    └── screenshots/           # Screenshots used in this README
```

The `_student_form.html` partial is the single source of truth for form fields. Both the add and edit pages include it, so validation messages and layout never drift apart.

---

## Installation

### Prerequisites

- Python **3.10 or newer** (developed with Python 3.13.16).
- `pip`.
- Internet access while the app is open, for the Bootstrap, Bootstrap Icons and Google Fonts CDNs.
- Optional: Git and a GitHub account for publication.

### 1. Open the project

```powershell
cd D:\Project\Auspify\Task-01-Student-Management-System
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If script execution is blocked, either run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

or call the interpreter directly without activation:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the application

```bash
python app.py
```

Open **http://127.0.0.1:5000** in a browser.

Alternatively, use the Flask CLI (the app factory is detected automatically):

```bash
flask --app app run --debug
```

The development server listens on `127.0.0.1:5000`. Stop it with `Ctrl+C`.

### Optional: set a production-style secret key

Flash messages are signed using Flask's `SECRET_KEY`. For local development a fallback is provided. To override it:

```powershell
$env:SECRET_KEY = "replace-with-a-long-random-value"
python app.py
```

```bash
export SECRET_KEY="replace-with-a-long-random-value"
python app.py
```

The fallback key is for local development only.

---

## Using the Application

1. **Dashboard** — review totals, recent students and quick links.
2. **Add Student** — complete the form and submit. The student ID (`STU-0001`, `STU-0002`, …) is assigned automatically by SQLite.
3. **Directory** — see all records. Use the search box for an ID, name, email or course.
4. **Edit** — click the pencil button beside a row. The form is pre-filled; save to update.
5. **Delete** — click the trash button, review the confirmation dialog, then confirm. The record is removed permanently.

Student IDs are shown as `STU-` followed by the zero-padded database ID. Because the numeric primary key drives the public code, IDs remain stable through editing and are never reused after deletion.

### Resetting the local data

Screenshots in this repository use sample data. A fresh clone starts empty. To reset your local copy:

```powershell
# Stop the Flask server first, then:
Remove-Item instance\student_management.db
```

```bash
rm instance/student_management.db
```

Start the app again and a new empty database is created automatically.

---

## Database Design

The database file is created automatically at:

```text
instance/student_management.db
```

`instance/` is Flask's conventional folder for instance-specific data, and it is excluded from Git along with the database file itself.

### Schema

```sql
CREATE TABLE IF NOT EXISTS students (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    phone         TEXT,
    gender        TEXT,
    date_of_birth TEXT,
    course        TEXT,
    address       TEXT,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

| Column | Type | Constraints / notes |
|---|---|---|
| `id` | INTEGER | Primary key, auto-incremented. Displayed as `STU-0001`. |
| `full_name` | TEXT | Required. |
| `email` | TEXT | Required and `UNIQUE`. Stored lowercase by the application. |
| `phone` | TEXT | Required by the form. |
| `gender` | TEXT | `Male`, `Female` or `Other`. |
| `date_of_birth` | TEXT | ISO `YYYY-MM-DD` date string. |
| `course` | TEXT | Required by the form. |
| `address` | TEXT | Optional; empty input is stored as `NULL`. |
| `created_at` | TIMESTAMP | Defaults to `CURRENT_TIMESTAMP` (UTC). |

Supporting indexes exist on `full_name` and `course`.

### Initialization

`database.init_app()` runs when the Flask app is created. It creates the instance directory if needed, opens the database, and executes the idempotent schema (`CREATE TABLE IF NOT EXISTS`). Restarting the app never deletes existing records.

### Why parameterized queries matter

Every value from the browser is passed separately from the SQL text:

```python
db.execute(
    "SELECT * FROM students WHERE LOWER(email) = LOWER(?)",
    (email,),
)
```

SQLite treats the parameter as data, not executable SQL. A search such as `' OR 1=1 --` is therefore matched literally. The automated suite includes an SQL-injection search test to prove this.

---

## How the Application Works

### Responsibilities of each file

| File | Responsibility |
|---|---|
| `app.py` | Builds the Flask app, maps URLs to view functions, renders templates, flashes messages, formats display values, sets security headers and handles 404/500 pages. It never writes SQL. |
| `database.py` | Owns the schema, connections, all SQL, reads, writes, search and statistics. It never renders HTML. |
| `validators.py` | Cleans form input and decides whether a record is valid. It has no Flask or SQLite imports, so it is pure and easy to test. |
| `templates/` | Jinja templates describing the HTML. They display data and errors but contain no business rules. |
| `static/` | CSS and JavaScript for presentation and client-side convenience. |
| `tests/` | Automated tests that call HTTP routes with Flask's test client against a temporary database. |

### The life of a request

Using `GET /students?q=amara` as an example:

1. The browser sends an HTTP request to Werkzeug, Flask's development server.
2. Flask's URL map matches `/students` to the `students()` view function.
3. The view reads `q` from the query string and calls `database.list_students("amara")`.
4. `database.get_db()` opens a SQLite connection (or reuses the one already attached to Flask's request-scoped `g` object).
5. A parameterized `SELECT ... WHERE ... LIKE ?` query returns matching rows.
6. Each `sqlite3.Row` is converted to a plain dictionary for the template.
7. Jinja renders `students.html` with the records, composing `base.html`. User content is HTML-escaped automatically.
8. Flask sends the HTML response. When the request ends, the teardown handler closes the database connection.

For a form submission (`POST /students/add`):

1. Werkzeug parses the form body.
2. Flask calls the same `add_student()` function because its route accepts `GET` and `POST`.
3. `extract_student_form()` trims and normalizes the values.
4. `validate_student()` returns a dictionary of field errors.
5. If errors exist, the form is rendered again with **HTTP 400**, preserving the input and highlighting the fields.
6. If the email already exists, a duplicate-email error is added.
7. Otherwise `database.create_student()` runs an `INSERT`, commits, and returns the new ID.
8. The view flashes a success message and responds with **302 Redirect** to `/students`.

This redirect-after-POST pattern is called **Post/Redirect/Get**. It prevents a browser refresh from submitting the form twice.

### How CRUD maps to SQL and routes

| Operation | Route | HTTP method | SQL |
|---|---|---|---|
| Create | `/students/add` | `GET` (form), `POST` (save) | `INSERT INTO students ...` |
| Read | `/` and `/students` | `GET` | `SELECT ...`, `COUNT(...)` |
| Update | `/students/<id>/edit` | `GET` (form), `POST` (save) | `UPDATE students SET ... WHERE id = ?` |
| Delete | `/students/<id>/delete` | `POST` only | `DELETE FROM students WHERE id = ?` |

Delete is POST-only because a destructive operation must never run from a hyperlink or an accidental prefetch.

### How the frontend communicates with Flask

The application uses standard HTML forms rather than a JavaScript API:

- `GET` forms send search terms as query parameters (`?q=...`).
- `POST` forms send fields in the request body.
- Jinja's `url_for()` generates every internal URL, so changing a route never leaves a broken link.
- Flash messages are stored in the signed session cookie and rendered once on the next page.
- JavaScript is enhancement-only: the sidebar, delete confirmation and auto-dismissing alerts. Core CRUD works through regular form submissions.

### How Python talks to SQLite

- `sqlite3.connect(path)` opens the database file.
- `row_factory = sqlite3.Row` allows access by column name.
- `execute(sql, parameters)` runs one statement safely.
- `commit()` persists writes; `rollback()` discards a failed transaction.
- The `UNIQUE` constraint on `email` is a final safety net. If it fires, `sqlite3.IntegrityError` is converted into a friendly `DuplicateEmailError`.
- Connections are scoped to one request and closed in `close_db()`, a Flask teardown handler.

### Search implementation

`list_students()` builds a parameterized `WHERE` clause across name, email and course. For IDs, the term is normalized with a regular expression:

- `STU-0004`, `stu-4`, `0004` and `4` all resolve to numeric ID `4`.
- A formatted ID is matched exactly against the primary key.
- All other searches use `LIKE` with wildcards and lowercase comparison.

### Validation flow

Validation is layered:

1. **HTML attributes** (`required`, `type="email"`, `maxlength`, date `max`) provide immediate browser feedback.
2. **`validators.py`** enforces every rule again on the server; this is the authoritative layer because browser checks can be bypassed.
3. **The database** enforces `NOT NULL` and `UNIQUE` constraints as the final guard.

The same helpers are used by both add and edit, so the rules cannot diverge between the two pages.

---

## Testing

### Running the automated suite

From the project root, with the virtual environment active:

```powershell
python -m unittest discover -s tests -v
```

or:

```bash
python tests/test_app.py
```

Each test creates a temporary SQLite database, so the real `instance/student_management.db` is never modified by the tests.

### Result

```text
Ran 19 tests in 0.541s

OK
```

**19 of 19 automated tests passed** on Windows 11 with Python 3.13.16 and Flask 3.1.3.

### Required scenarios

| # | Required scenario | Automated test | Result |
|---|---|---|---|
| 1 | Add a new student successfully | `test_add_student_successfully` | Passed |
| 2 | View all registered students | `test_view_all_and_search_by_every_supported_field` | Passed |
| 3 | Search for a student | `test_view_all_and_search_by_every_supported_field` | Passed |
| 4 | Update an existing student | `test_edit_form_is_prefilled_and_updates_record` | Passed |
| 5 | Delete a student | `test_delete_student` | Passed |
| 6 | Prevent duplicate email addresses | `test_duplicate_email_is_rejected_case_insensitively` and `test_edit_rejects_email_already_used_by_another_student` | Passed |
| 7 | Reject invalid email addresses | `test_invalid_email_is_rejected` | Passed |
| 8 | Validate required fields | `test_required_fields_are_validated` | Passed |
| 9 | Handle non-existing student IDs | `test_non_existing_student_ids_return_404` | Passed |
| 10 | Records remain available after restart | `test_records_persist_across_application_restart` | Passed |

### Additional automated coverage

- Database and schema initialisation.
- Dashboard empty state and live totals.
- Malformed email edge cases: consecutive dots, leading/trailing dots and invalid domain-label hyphens.
- Common valid email formats: plus addressing, subdomains, uppercase and underscores.
- Invalid phone numbers and future birth dates.
- Validation errors preserve entered values.
- Search by ID, name, email and course.
- No-results search state.
- SQL-injection-shaped search terms.
- Email uniqueness on update (excluding the record itself).
- HTML escaping of user-supplied content (XSS protection).
- Unknown IDs on both edit and delete, plus styled 405 handling for unsafe GET requests.

### Live application verification

The real server was also exercised over HTTP:

- Registered six students through the actual form endpoint.
- Confirmed duplicate email and invalid email both returned **400** with messages (verified with `curl`; note that Windows PowerShell 5.1's `Invoke-WebRequest` cannot read 400 response bodies reliably).
- Searched successfully by ID (`STU-0002`), name, email and course.
- Loaded the edit page and confirmed pre-filled values.
- Updated a phone number and verified the new value in the form and database.
- Created a temporary record, deleted it, confirmed it disappeared, and confirmed a second delete returned **404**.
- Requested a non-existing student and received the styled **404** page.
- Restarted the Flask process and confirmed all six records were still present.
- Captured desktop and 390 × 844 mobile screenshots and verified there is no horizontal overflow.

### Final QA verification (27 November 2026)

A final quality-assurance pass was executed after development and manual testing. Full details, evidence and the failure/fix log are in [`docs/QA-REPORT.md`](docs/QA-REPORT.md).

| Area | Scope | Result |
|---|---|---|
| Automated suite | 19 tests | **19/19 passed** (0.541s) |
| Email / duplicate / phone matrix | 42 checks | **42/42 passed** |
| Route and status-code review | 13 checks | **13/13 passed** |
| Internal link crawl | 12 URLs | **12/12 passed** |
| Browser workflow, buttons, native validation, responsiveness | 44 checks | **44/44 passed** |
| SQLite integrity | `PRAGMA integrity_check` | **ok** — no duplicate, null or orphaned data |
| Responsive breakpoints | 390, 575, 767, 768, 991, 992, 1024, 1440 px | **No horizontal overflow** |
| Console / network | All pages exercised | **0 errors, 0 failed local requests** |

Issues found and fixed during QA:

- The original email pattern accepted some malformed addresses (consecutive dots, leading/trailing dots, invalid domain-label hyphens). The pattern was hardened, those cases were added to the automated suite, and common valid formats were added as positive tests.
- Direct `GET` requests to a POST-only delete URL returned Flask's bare default 405 page. A branded `405.html` page and handler were added for consistency.

After the fixes, every check above passed. No failed tests or broken links remain.

### Manual regression checklist

For a quick future check:

1. Start the app on a clean database and confirm the dashboard empty state.
2. Add a student and confirm the success message and new row.
3. Submit the same email again and confirm the inline duplicate error.
4. Search by ID, name, email and course.
5. Edit the student, save, and confirm the changes.
6. Open the delete dialog, cancel, then delete and confirm.
7. Visit `/students/9999/edit` and confirm the 404 page.
8. Visit `/students/1/delete` with a GET request and confirm the styled 405 page.
9. Restart the server and confirm the record survived.

---

## Security and Quality Practices

- **SQL injection:** every query uses parameter binding; no string interpolation of user data.
- **Input validation:** server-side rules mirror and extend the HTML constraints.
- **Duplicate prevention:** case-insensitive application check plus a database `UNIQUE` constraint.
- **XSS protection:** Jinja autoescaping for all rendered values and attributes.
- **Safe destructive actions:** deletion requires POST and an explicit confirmation dialog.
- **HTTP semantics:** 200 for pages, 302 for successful mutations, 400 for validation failures, 404 for missing records, 405 for disallowed methods, 500 for unexpected failures.
- **Consistent error pages:** branded 404, 405 and 500 templates for standalone errors; validation failures remain inline on the form.
- **Database errors:** unique-constraint failures are caught and translated; other errors surface through a styled 500 page.
- **Security headers:** `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy` are set on every response.
- **Secrets:** `SECRET_KEY` can be supplied through an environment variable; `.env` is ignored.
- **Repository hygiene:** `.venv/`, `__pycache__/`, `*.pyc`, `instance/*.db`, `.env` and IDE files are excluded.
- **Code organization:** routes handle HTTP, `database.py` handles SQL, `validators.py` handles rules, and templates handle presentation.
- **Reuse:** one shared form partial, reusable validation functions, centralized database helpers.

---

## Known Limitations

This project is intentionally scoped as a local, single-administrator application. Before using it as a public production service, consider:

- **No authentication or authorization.** There is no login; every visitor is treated as the administrator. Put it behind access control or add Flask-Login before exposing it publicly.
- **No CSRF tokens.** The app has no user accounts or session-based privileges, so CSRF protection was not part of the task. Add Flask-WTF/CSRF protection if the app becomes multi-user and internet-facing.
- **CDN dependency for styling.** Bootstrap, Bootstrap Icons and Google Fonts load from public CDNs; an internet connection is required for the full interface. They could be vendored into `static/` for offline use.
- **SQLite concurrency.** SQLite is ideal for this scale, but it is not designed for high-concurrency multi-server deployments.
- **No pagination.** All matching records are shown. Add pagination for very large directories.
- **Permanent deletion.** There is no soft-delete or undo.
- **Practical email validation, not full RFC 5322.** Quoted local parts, IP-literal domains and internationalised domain names are intentionally rejected; the validator targets ordinary institutional email addresses.
- **Development server.** `python app.py` runs Flask's development server with debug mode; use a production WSGI server and disable debug for a real deployment.
- **Single-browser automation.** Verification used headless Chromium (Chrome 158) with a full interaction suite; cross-browser and physical-device testing are still recommended before release.

---

## Publishing to GitHub

The repository is not initialised automatically. From the project root:

1. Create an empty repository on GitHub (without a README, `.gitignore` or license).

2. Initialise Git locally and verify what will be committed:

```bash
git init
git add .
git status
```

Confirm that `.venv/`, `__pycache__/`, `instance/*.db` and `.env` are **not** staged.

3. Commit, rename the branch and connect the remote:

```bash
git commit -m "Build Flask student management system"
git branch -M main
git remote add origin https://github.com/<your-username>/student-management-system.git
git push -u origin main
```

Replace `<your-username>` with your GitHub account. If you prefer SSH, use `git@github.com:<your-username>/student-management-system.git`.

The included `.gitignore` already excludes the virtual environment, SQLite database, Python caches, environment files and editor artefacts.

---

## Acknowledgements

- [Flask](https://flask.palletsprojects.com/) — web framework.
- [SQLite](https://www.sqlite.org/) — embedded database.
- [Bootstrap 5](https://getbootstrap.com/) — layout and UI components.
- [Bootstrap Icons](https://icons.getbootstrap.com/) — interface icons.
- [Google Fonts](https://fonts.google.com/) — Inter and Plus Jakarta Sans.

Prepared as part of the **Auspify Technologies Software Development Internship — Task 01**.

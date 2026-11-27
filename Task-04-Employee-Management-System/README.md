# Auspify Employees — Employee Management System

A complete Task 04 internship project built with **Python, Flask, SQLite, Bootstrap 5 and vanilla JavaScript**. It manages employee records and departments, supports search/filtering/pagination, generates seven workforce reports with CSV export, and follows the architecture and visual language of the earlier Auspify internship projects.

Task 04 — Employee Management System  
Auspify Technologies — Software Development Internship  
Author: Pasindu Dilshan Hettiarachchi

![Dashboard](docs/screenshots/dashboard.png)

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Objectives](#2-objectives)
3. [Official Task Requirements](#3-official-task-requirements)
4. [Features](#4-features)
5. [Technology Stack](#5-technology-stack)
6. [Architecture](#6-architecture)
7. [Project Folder Structure](#7-project-folder-structure)
8. [Database Design](#8-database-design)
9. [Entity Relationships](#9-entity-relationships)
10. [Employee Management Workflow](#10-employee-management-workflow)
11. [Department Management](#11-department-management)
12. [Search and Filtering](#12-search-and-filtering)
13. [Reports Generation](#13-reports-generation)
14. [Performance Optimization](#14-performance-optimization)
15. [Security and Validation](#15-security-and-validation)
16. [Installation Instructions](#16-installation-instructions)
17. [Virtual Environment Setup](#17-virtual-environment-setup)
18. [Dependency Installation](#18-dependency-installation)
19. [Application Execution](#19-application-execution)
20. [Demo Data Instructions](#20-demo-data-instructions)
21. [Testing Instructions](#21-testing-instructions)
22. [Screenshots](#22-screenshots)
23. [Known Limitations](#23-known-limitations)
24. [GitHub Publication Instructions](#24-github-publication-instructions)
25. [Technical Decisions and Learning Notes](#25-technical-decisions-and-learning-notes)
26. [Author and Acknowledgements](#26-author-and-acknowledgements)

### Quick Start (TL;DR)

```powershell
cd D:\Project\Auspify\Task-04-Employee-Management-System
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe seed_demo.py --reset
.\.venv\Scripts\python.exe app.py
# open http://127.0.0.1:5000
```

Run the automated suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

---

## 1. Project Overview

The Employee Management System is a single-tenant HR administration application. It lets an administrator:

- Register employees and automatically issue readable employee IDs (`EMP-0001`, `EMP-0002`, …).
- Browse, search, filter, sort and page through the workforce directory.
- View a full employee profile and update personal, contact and employment information.
- Delete an employee through a confirmation modal using a CSRF-protected POST.
- Create, edit, search and delete departments, with employee counts and a deletion guard.
- Open seven workforce reports and export every filtered row to CSV.
- See live dashboard totals, status distributions, department distribution and recent hires.

The application is intentionally focused on the official Task 04 scope. Payroll, attendance, leave administration, recruitment and authentication are **not** included and are documented as limitations.

The database is SQLite and every SQL statement lives in `database.py`. The UI is server-rendered with Jinja2 and enhanced with a small vanilla-JavaScript file. The project uses the same application factory, pure validation layer, shared admin shell and pytest conventions as Tasks 01–03.

**Fresh-start behaviour:** on a fresh checkout the application creates `instance/employee_management.db` with the schema and no records. Demo data is only inserted when `seed_demo.py` is run explicitly. This local workspace was seeded manually for the screenshots; the database file and virtual environment are gitignored.

---

## 2. Objectives

The task is a software-development internship exercise, so the objectives combine product delivery with process learning:

1. **Software Development Lifecycle** — inspect existing projects, plan, design, implement in stages, test, perform browser QA and document.
2. **Database Operations** — design a normalised schema with constraints, indexes, foreign keys and safe transactions.
3. **Application Design** — keep routes, SQL, validation and presentation separated; reuse a consistent admin design system.
4. **Performance Optimization** — index filtered columns, paginate the employee directory, avoid N+1 queries, and measure actual timings rather than guessing.
5. **Professional Delivery** — comprehensive automated tests, responsive browser checks, screenshots, README and QA report.

---

## 3. Official Task Requirements

### Task workflow

| # | Official requirement | Implementation | Verification |
| --- | --- | --- | --- |
| 1 | Design employee management screens | Shared admin shell plus employee list, profile, add, edit, departments, reports and error screens | Screenshots; browser QA |
| 2 | Implement employee registration | `GET/POST /employees/add`, `_employee_form.html`, `validators.py`, generated employee codes | Route tests; browser registration flow |
| 3 | Add update and deletion modules | `GET/POST /employees/<id>/edit`, POST-only `/employees/<id>/delete` with confirmation modal | Route and database tests; browser edit/delete flow |
| 4 | Generate employee reports | Seven reports on `/reports`, summary statistics, filters and CSV export | Report tests; browser report/CSV checks |
| 5 | Optimize application performance | Indexes, pagination, JOINs, fixed query counts and a measured benchmark | Performance tests and `scripts/perf_check.py` |

### Required key features

| Feature | Status | Main evidence |
| --- | --- | --- |
| Employee Records | Implemented | CRUD routes, profile page, database tests |
| Department Management | Implemented | Inline add/edit, counts, search, deletion guard |
| Search Employees | Implemented | Search across eight fields plus combined filters |
| Reports Generation | Implemented | Seven reports, summaries, CSV export |

---

## 4. Features

### Dashboard

- Total employees, active, inactive and on-leave counts.
- Department count and new hires in the last 30 days.
- Department distribution with proportional bars.
- Employment-status distribution with percentages.
- Recently joined employees (latest six by hire date).
- Quick actions and useful empty states for a brand-new database.
- Every value comes from SQL queries — no hard-coded statistics.

### Employee management

- Registration form with required/optional markers, server-side validation and preserved values on error.
- Automatic, unique employee codes in the `EMP-0001` format.
- Case-insensitive unique email addresses.
- Employee directory with:
  - search across code, first name, last name, full name, email, phone, department and job title;
  - department, status, employment-type and hire-date filters;
  - whitelisted sorting and ascending/descending direction;
  - pagination with 10/15/25/50 rows per page and preserved filters.
- Dedicated employee profile showing personal, contact, employment, emergency, notes and audit-style dates.
- Update and delete actions; delete requires a confirmation modal and a CSRF-protected POST.
- Clear success and error flash messages and distinct empty states.

### Department management

- Inline add/edit form on `/departments` (`?edit=<id>` selects edit mode).
- Case-insensitive duplicate protection for both code and name.
- Uppercase-normalised department codes.
- Employee counts per department, linked to the filtered employee list.
- Department search by code or name.
- Deletion is blocked while employees are assigned (application check plus FK `RESTRICT`).
- Delete buttons are disabled in the UI when a department has employees.

### Reports and CSV

- Complete Employee Report.
- Active Employees Report.
- Inactive Employees Report.
- Employees On Leave Report.
- Department-wise Employee Report.
- Employment Type Report.
- Recently Joined Employees Report.
- Summary tiles, filters, professional tables and CSV export.
- CSV exports include all matching rows, not only what is visible.
- CSV text cells are neutralised against spreadsheet formula injection.

### Quality and UX

- Shared navy/blue/white admin design language from the previous tasks.
- Bootstrap 5.3.3, Bootstrap Icons 1.11.3, Inter and Plus Jakarta Sans.
- Responsive sidebar, sticky top bar, accessible labels, `aria-invalid`, `aria-describedby` and focus states.
- Status badges, employment-type pills, count badges, empty states and confirmation modals.
- Flash messages auto-dismiss but remain manually dismissible.
- Submit buttons are disabled after submission to reduce duplicate requests.
- No page-level horizontal overflow at 1440px, 820px or 390px; wide tables scroll inside their own responsive container.

---

## 5. Technology Stack

| Layer | Technology | Version / notes |
| --- | --- | --- |
| Language | Python | 3.13.16 |
| Web framework | Flask | 3.1.3 |
| Database | SQLite | 3.50.4 via Python's standard `sqlite3` |
| Templating | Jinja2 | Bundled with Flask |
| CSS | Bootstrap + custom CSS | Bootstrap 5.3.3; shared `style.css`; `employee.css` |
| Icons | Bootstrap Icons | 1.11.3 |
| Fonts | Google Fonts | Inter 400/500/600/700; Plus Jakarta Sans 600/700/800 |
| JavaScript | Vanilla JS | Sidebar, flash dismissal, delete modal, duplicate-submit guard |
| Testing | pytest + Flask test client | pytest 9.2.0; fresh temporary SQLite file per test |
| Browser QA | Playwright + Chromium | 1.65.2, QA-only (not an application dependency) |
| Tooling | argparse, csv, io, sqlite3 | Standard library only |

The application itself has **no Node.js build step, no ORM and no front-end framework**. Bootstrap, icons and fonts are pinned CDNs, matching the previous internship projects.

---

## 6. Architecture

```
Browser
  │  HTML forms / GET links
  ▼
app.py (Flask factory, routes, CSRF, filters, error handlers)
  │  validates and normalises input
  ▼
validators.py (pure functions: extract → validate → payload)
  │  calls
  ▼
database.py (all SQL, schema, transactions, DAO functions)
  │
  ▼
SQLite  instance/employee_management.db
```

### Responsibilities

| File | Responsibility |
| --- | --- |
| `app.py` | Application factory, configuration, routes, request handling, CSRF, Jinja filters, pagination helper, report registry, CSV export, error handlers |
| `database.py` | Schema DDL, request-scoped connection, `BEGIN IMMEDIATE` transaction helper, every SQL query, DAO functions, domain exceptions, report queries, reset |
| `validators.py` | Pure extraction, normalisation, field validation, filter parsing and typed payload creation — no Flask or SQLite imports |
| `seed_demo.py` | Deterministic, idempotent demo data CLI with `--reset` |
| `templates/` | Jinja2 screens and shared includes |
| `static/` | Shared CSS, Task 04 CSS, JavaScript and favicon |
| `tests/` | pytest suite with a fresh temporary database per test |
| `scripts/` | Development-only browser QA and performance measurement |

### Request lifecycle (beginner explanation)

1. Flask receives a request and matches a route in `app.py`.
2. For POST requests, the CSRF `before_request` hook checks the hidden token before the view runs.
3. The route reads the form, calls `validators.py` to trim/normalise values and collect field errors.
4. If validation passes, the route calls a `database.py` function. That function builds parameterized SQL, opens a transaction, and translates database errors into friendly domain exceptions.
5. The route flashes a message and redirects (POST/Redirect/GET) or re-renders the form with HTTP 400 and preserved values.
6. Jinja renders the template; Bootstrap and the small `script.js` provide the visual interactions.

**Why this split:** each file has one job. SQL is not scattered through HTML routes, validation can be tested without a database, and the add/edit forms reuse the same form partial and validator.

---

## 7. Project Folder Structure

```text
Task-04-Employee-Management-System/
├── app.py                       Flask factory, routes, CSRF, reports, CSV, errors
├── database.py                  Schema, connection, transactions, DAO, report SQL
├── validators.py                Pure validation and filter parsing
├── seed_demo.py                 Demo data CLI (--reset)
├── requirements.txt             Flask==3.1.3, pytest==9.2.0
├── README.md                    This document
├── .gitignore                   venv, caches, database files, IDE, .env, logs
├── instance/
│   └── employee_management.db   Created automatically; gitignored
├── templates/
│   ├── base.html                Shell, sidebar, topbar, flash, delete modal
│   ├── index.html               Dashboard
│   ├── employees.html           Directory, filters, pagination
│   ├── employee_detail.html     Profile page
│   ├── add_employee.html        Registration screen
│   ├── edit_employee.html       Edit screen
│   ├── _employee_form.html      Shared add/edit form fields
│   ├── _pagination.html         Shared pagination component
│   ├── departments.html         Inline department form + list
│   ├── reports.html             Seven reports, summaries, CSV
│   └── error.html               Parameterised 400/404/405/500 page
├── static/
│   ├── css/style.css            Shared admin shell (copied from Task 03)
│   ├── css/employee.css         Task 04 components and responsive rules
│   ├── js/script.js             Sidebar, flash, modal, duplicate-submit guard
│   └── images/favicon.svg       Project favicon
├── tests/
│   ├── __init__.py
│   ├── conftest.py              Temporary DB, CSRF, factories
│   ├── test_database_core.py    Schema, DAO, constraints, transactions, performance
│   ├── test_employees.py        Registration, validation, details, edit, delete, CSRF
│   ├── test_departments.py      Department CRUD, duplicates, counts, deletion guard
│   ├── test_search.py           Search fields, filters, sorting, pagination
│   ├── test_reports.py          Seven reports, summaries, CSV, formula safety
│   ├── test_dashboard.py        Dashboard statistics, distribution, recent hires
│   └── test_infrastructure.py   Errors, security headers, CSRF, empty-state pages
├── scripts/
│   ├── browser_qa.py            Playwright screenshots and interaction checks
│   └── perf_check.py            1,000-employee benchmark and query plans
└── docs/
    ├── QA-REPORT.md
    └── screenshots/             19 PNG screenshots at desktop/tablet/mobile
```

**Why the extra `_employee_form.html` and `_pagination.html`:** add and edit share an identical field layout, and employee pagination needs the same page-link logic in one place. Task 03 establishes the same include pattern. No other structural changes were made.

---

## 8. Database Design

SQLite stores dates as ISO-8601 `TEXT` because it has no native date type; ISO text sorts and compares correctly. `created_at` and `updated_at` use `CURRENT_TIMESTAMP` (UTC), matching the previous tasks. The schema is created with `CREATE TABLE IF NOT EXISTS` / `CREATE INDEX IF NOT EXISTS`, so startup is idempotent and never inserts demo data.

### `departments`

| Column | Type / rule |
| --- | --- |
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT |
| `department_code` | TEXT NOT NULL, 2–12 chars, uppercase pattern `[A-Z][A-Z0-9-]*`, case-insensitive UNIQUE |
| `department_name` | TEXT NOT NULL, 2–80 chars, case-insensitive UNIQUE |
| `description` | TEXT NOT NULL DEFAULT '', max 500 |
| `created_at` | TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |

### `employees`

| Column | Type / rule |
| --- | --- |
| `id` | INTEGER PRIMARY KEY AUTOINCREMENT |
| `employee_code` | TEXT NOT NULL UNIQUE, generated `EMP-0001`; `CHECK (employee_code LIKE 'EMP-%')` |
| `first_name` | TEXT NOT NULL, 1–50 chars |
| `last_name` | TEXT NOT NULL, 1–50 chars |
| `email` | TEXT NOT NULL, 3–120 chars, lowercase-normalised, case-insensitive UNIQUE |
| `phone` | TEXT NOT NULL, 7–20 chars, 7–15 digits |
| `gender` | TEXT NULL, `Male` / `Female` / `Other` |
| `date_of_birth` | TEXT NULL, ISO date, not future, not before 1900, before hire date |
| `address` | TEXT NOT NULL, max 255 |
| `department_id` | INTEGER NOT NULL, FK → `departments(id)` ON DELETE RESTRICT |
| `job_title` | TEXT NOT NULL, 2–100 chars |
| `employment_type` | TEXT NOT NULL, `Full-Time` / `Part-Time` / `Contract` |
| `hire_date` | TEXT NOT NULL, ISO date, not future |
| `employment_status` | TEXT NOT NULL DEFAULT `Active`, `Active` / `Inactive` / `On Leave` |
| `emergency_contact` | TEXT NULL, max 100 |
| `emergency_phone` | TEXT NULL, 7–20 chars, validated when supplied |
| `notes` | TEXT NOT NULL DEFAULT '', max 1,000 |
| `created_at` | TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP |
| `updated_at` | TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP; refreshed on edit |

**Required vs optional:** the brief marks gender, date of birth and emergency contact fields as optional. Address is required; notes is optional. HTML `required` attributes, validators and database constraints agree.

**Working-age rule:** when a date of birth is supplied, the employee must be **16–100 years old at the hire date**. This is a documented HR plausibility rule, not an official-task requirement. DOB must also be before the hire date.

### Constraints and indexes

```sql
-- Unique indexes
idx_departments_code_unique   ON departments(department_code COLLATE NOCASE)
idx_departments_name_unique   ON departments(department_name COLLATE NOCASE)
idx_employees_email_unique    ON employees(email COLLATE NOCASE)

-- Employee code is UNIQUE in the table definition.
-- Filter / sort indexes
idx_employees_department
idx_employees_status
idx_employees_type
idx_employees_hire_date
idx_employees_created
idx_employees_name            ON employees(last_name COLLATE NOCASE, first_name COLLATE NOCASE)
idx_employees_department_status ON employees(department_id, employment_status)
```

**Why:** search and reports filter on department, status, type and hire date; the default listing sorts by last/first name. Indexes make those operations cheaper at the cost of a small write overhead — the right trade-off for a read-heavy admin application.

### Employee code generation

Employee codes are generated from the inserted row id, not from `MAX(code)+1`:

1. Inside one `BEGIN IMMEDIATE` transaction, insert a temporary unique code (`EMP-TMP-<uuid>`).
2. Read `lastrowid` and update the row to `EMP-{id:04d}`.
3. Commit.

This is race-safe, supports five-digit ids naturally (`EMP-10000`), and never reuses a code after deletion. Employee codes are never accepted from the user.

### Transactions

- Every write uses the `transaction()` context manager with `BEGIN IMMEDIATE`.
- A failed operation rolls back both the read/checks and the write.
- Nested transactions are rejected explicitly.
- `PRAGMA foreign_keys = ON` and `PRAGMA busy_timeout = 5000` are set on every connection.
- `reset_database()` drops and recreates the tables for the demo seed; dropping also resets AUTOINCREMENT counters so a reseeded database starts at `EMP-0001`.

### Schema initialization

`database.init_app(app)` creates the instance directory, registers connection teardown and runs `init_db()` inside an application context. Running the application repeatedly is safe; no records are inserted by startup.

---

## 9. Entity Relationships

```text
┌──────────────────────────┐
│       departments        │
│──────────────────────────│
│ id (PK)                  │
│ department_code (unique) │
│ department_name (unique) │
│ description              │
│ created_at               │
└────────────┬─────────────┘
             │ 1
             │
             │ many
┌────────────▼─────────────┐
│        employees         │
│──────────────────────────│
│ id (PK)                  │
│ employee_code (unique)   │
│ first_name, last_name    │
│ email (unique, NOCASE)   │
│ phone                    │
│ gender, date_of_birth    │
│ address                  │
│ department_id (FK)       │
│ job_title                │
│ employment_type          │
│ hire_date                │
│ employment_status        │
│ emergency_contact/phone  │
│ notes                    │
│ created_at, updated_at   │
└──────────────────────────┘
```

- One department has many employees.
- Each employee belongs to exactly one department (`department_id NOT NULL`).
- `ON DELETE RESTRICT` means the database refuses to delete a department that still has employees. The application checks the count first and returns a clear message rather than a raw SQL error.
- Employee deletion is unrestricted by dependent tables because the official scope has no payroll, attendance or audit history.

---

## 10. Employee Management Workflow

### Registration

1. The administrator opens `/employees/add`.
2. Required fields: first name, last name, email, phone, address, department, job title, employment type, hire date, employment status.
3. Optional fields: gender, date of birth, emergency contact, emergency phone, notes.
4. On POST:
   - `extract_employee_form()` trims, collapses whitespace, lowercases email and normalises phone.
   - `validate_employee()` validates lengths, email/phone formats, enums, dates, department selection and date ordering.
   - The route checks that the department exists, checks duplicate email (case-insensitive), inserts inside a transaction, and generates the employee code from the new id.
   - Success: flash + redirect to the new profile (POST/Redirect/GET).
   - Failure: flash a summary and re-render HTTP 400 with inline messages and the values the user entered.
5. Internally the code uses a temporary UUID code and then replaces it with `EMP-####` in the same transaction; see Section 8.

### Directory

The directory joins employees to departments and supports the search, filters, sorting, pagination and empty states described in Section 12.

### Profile

`/employees/<id>` shows:

- personal information (name, code, gender, DOB, address, registration and last-updated dates);
- contact information (email, phone, emergency contact and phone);
- employment information (department, job title, employment type, hire date, status);
- notes;
- Edit and Delete actions;
- quick actions.

Missing optional values display “Not provided”.

### Update

`/employees/<id>/edit` uses the same form and validator. The email uniqueness check excludes the current employee, so keeping the existing email is allowed. The employee code is read-only. `updated_at` is refreshed. Successful edits redirect to the profile.

### Delete

The delete button opens a Bootstrap confirmation modal. The modal form is a POST to `/employees/<id>/delete` and includes the CSRF token. Missing records return 404. There is no GET deletion route, so link prefetching or crawlers cannot delete data.

### Duplicate submissions

Successful POSTs use POST/Redirect/GET, unique email/name constraints reject accidental duplicates, and `script.js` disables the submit button after a submission begins.

---

## 11. Department Management

- `/departments` shows an inline add/edit form on the left and the department list on the right. `?edit=<id>` switches the form into edit mode.
- Department codes are normalised to uppercase and validated against a 2–12 character pattern.
- Codes and names are unique for the database’s `NOCASE` collation, so `ENG`/`eng` and `Engineering`/`engineering` are duplicates.
- The list uses one `LEFT JOIN ... GROUP BY` query for employee counts; counts link to `/employees?department=<id>`.
- Search filters by code or name.
- Deletion:
  - The UI disables delete when a department has employees.
  - The server checks the employee count inside a transaction and refuses with a clear flash message.
  - The foreign key `ON DELETE RESTRICT` is the final safety net; a race-condition `IntegrityError` is also caught.
- Empty and filtered-empty states are provided.

**Why block deletion:** removing a department with employees would orphan records or force silent data loss. Reassignment must be an explicit administrative decision.

---

## 12. Search and Filtering

### Search fields

A single search box (`q`) matches, case-insensitively:

- employee code (`EMP-0001`, `emp-1` or bare `1` also match by id);
- first name;
- last name;
- full name in both orders (`Alice Zephyr` and `Zephyr Alice`);
- email address;
- phone number (raw punctuation and digits-only, e.g. `+94 71 111 2222` or `94711112222`);
- department name and department code;
- job title.

`LIKE` wildcards in user input are escaped, so `%` and `_` are treated as literal characters rather than search wildcards.

### Filters

- Department.
- Employment status: Active / Inactive / On Leave.
- Employment type: Full-Time / Part-Time / Contract.
- Hire date from/to (inclusive).

Filters combine with search and with each other.

### Sorting

Whitelisted sort keys: employee name (last, first), code, email, department, job title, employment type, hire date, status (Active → On Leave → Inactive) and registration date. Direction is `asc` or `desc`; ties are broken by id.

### Pagination

- Page sizes: 10, 15, 25, 50; default 15.
- Page numbers are clamped to the valid range.
- `build_pagination()` preserves every active query parameter in pagination links.
- The database layer caps the page size at 100 even if a crafted value bypasses the UI.
- The range is displayed (“Showing 11–20 of 60 employees”).

### Empty states

- Filtered search with no results: “No matching employees” plus a Clear filters button.
- No records at all: “No employees registered yet” plus a link to add the first employee.

**Why whitelists:** SQL cannot parameterize a column name. A fixed mapping prevents SQL injection and gives predictable behaviour for unknown sort parameters.

**Known search limitation:** a leading-wildcard `LIKE '%term%'` cannot use a B-tree index. The employee data set is internship-sized; filters and sort columns are indexed, and the limitation is documented rather than hidden.

---

## 13. Reports Generation

`/reports` provides seven reports from one metadata registry. `/reports/export` uses the same report builder and filters, so the screen, summary and CSV cannot disagree.

| Key | Report | Row grain | Scope |
| --- | --- | --- | --- |
| `complete` | Complete Employee Report | Employee | All employees |
| `active` | Active Employees Report | Employee | Status forced to Active |
| `inactive` | Inactive Employees Report | Employee | Status forced to Inactive |
| `on_leave` | Employees On Leave Report | Employee | Status forced to On Leave |
| `department` | Department-wise Employee Report | Department group | Employees, Active, Inactive, On Leave per department |
| `employment_type` | Employment Type Report | Type group | Employees, Active, Inactive, On Leave per type |
| `recently_joined` | Recently Joined Employees Report | Employee | Hire date in the last 30 days by default, newest first |

### Filters

- Search (`q`), department, employment status (hidden for status-specific reports), employment type, hire date from/to.
- Invalid dates or a reversed range return a branded HTTP 400.
- The recently-joined report prefills the last 30 days; an explicit date range overrides the default.
- Department-wise and employment-type reports include zero rows for departments/types that currently have no matching employees, unless a department/type filter narrows the set.

### Summary tiles

Summary values (Employees / New Hires, Active, Inactive, On Leave, Departments or Types) are calculated in Python from the **same rows** shown/exported. This avoids a second aggregation query and guarantees consistency.

### CSV export

- UTF-8 with a BOM for Excel compatibility.
- Typed cells: dates as ISO, counts as integers, status/type text as human labels.
- Text values beginning with `=`, `+`, `-`, `@`, tab or carriage return are prefixed with an apostrophe to neutralise spreadsheet formula injection. A phone beginning `+94…` is therefore exported as `'+94…`.
- Every filtered row is exported; reports are not limited to a visible page.
- Filename pattern: `employee_<report>_YYYYMMDD.csv`.
- Invalid filters return HTTP 400 for the export too.

### Report UI

- Report tabs (seven), filter bar, summary tiles, responsive table, empty state, CSV buttons.
- On desktop 1440px, employee-level report tables fit inside the page using fixed column proportions and wrapping; the text remains selectable and full values are present in the DOM and CSV.
- At tablet/mobile widths, tables scroll inside their responsive container and a swipe hint is shown.

---

## 14. Performance Optimization

### Implemented optimizations

1. **Indexes** on department, status, type, hire date, created date, name order and the composite `(department_id, employment_status)`.
2. **Pagination** on the employee directory: one `COUNT(*)` plus one page query, independent of table size.
3. **JOINs** for department names in list/detail/report queries — no per-row lookups (no N+1).
4. **Fixed query counts**: the dashboard uses three queries (stats aggregate, department distribution, recent hires); each report uses one query and derives its summary from those rows.
5. **One shared query builder** for list, report page and CSV export.
6. **Whitelisted sorting** and integer-capped limits.
7. **Server-side LIKE escaping** and parameterized filters.

### Actual measurements

Measured with `scripts/perf_check.py` on 27 November 2026 on Windows 11 Home Single Language, Python 3.13.16, SQLite 3.50.4, using a temporary database with **1,000 employees** in 6 departments. Timings vary with machine load; these are the recorded results.

Insertion of 1,000 employees through the application DAO took **4.13 seconds**.

| Operation | Mean | Median | Runs |
| --- | ---: | ---: | ---: |
| `list_employees` page 1 (15 rows) | 1.176 ms | 0.853 ms | 200 |
| Search `q='Employee'` (15 rows) | 1.414 ms | 1.372 ms | 100 |
| Filter `status=Active` (15 rows) | 1.398 ms | 1.307 ms | 100 |
| Filter `department_id=2` (15 rows) | 1.331 ms | 1.073 ms | 100 |
| `dashboard_stats()` | 0.670 ms | 0.580 ms | 200 |
| `department_distribution()` | 0.769 ms | 0.510 ms | 200 |
| `recent_hires(limit=6)` | 0.281 ms | 0.213 ms | 200 |
| `report_department_rows({})` | 1.375 ms | 0.966 ms | 100 |
| `report_employment_type_rows({})` | 0.671 ms | 0.668 ms | 100 |
| `report_employee_rows({})` — all 1,000 rows | 41.920 ms | 36.416 ms | 20 |

### Query plans (actual)

```text
status filter        SEARCH employees USING INDEX idx_employees_status (employment_status=?)
department filter    SEARCH employees USING INDEX idx_employees_department (department_id=?)
type filter          SEARCH employees USING INDEX idx_employees_type (employment_type=?)
hire date range      SEARCH employees USING INDEX idx_employees_hire_date (hire_date>? AND hire_date<?)
default name sort    SCAN employees USING INDEX idx_employees_name
```

### Honest limitations

- Leading-wildcard searches scan the employee table because SQLite cannot use a B-tree index for `%term%`.
- Reports intentionally load all matching rows so CSV export includes every record; the employee-level report over 1,000 rows measured about 42 ms mean. For much larger data sets, report pagination/virtualisation would be the next step.
- No caching layer, no WAL mode and no query-result memoisation are used; the application is designed for a single-node internship deployment.
- Dashboards and department counts include zero-count departments so the organisation structure remains visible.

`tests/test_database_core.py` also verifies that the employee list uses exactly two SELECT statements and that dashboard/report DAO calls use fixed query counts, proving there is no N+1 pattern.

---

## 15. Security and Validation

### CSRF protection (new in Task 04)

Tasks 01–03 documented the absence of CSRF protection. Task 04 implements a manual per-session synchronizer token:

- `secrets.token_urlsafe(32)` is generated on first use and stored in Flask's signed session.
- Every POST form includes a hidden `csrf_token` field:
  - employee add/edit form;
  - inline department add/edit form;
  - the shared delete confirmation modal.
- A `before_request` hook checks POST/PUT/PATCH/DELETE requests with `hmac.compare_digest`.
- The hook skips unmatched routes so normal 404/405 responses are not converted into 400s.
- Missing or invalid tokens abort with a branded HTTP 400 before any database write.
- `SESSION_COOKIE_HTTPONLY=True` and `SESSION_COOKIE_SAMESITE="Lax"` are set. Set `SESSION_COOKIE_SECURE=True` when deploying over HTTPS.

Why manual instead of Flask-WTF: this keeps the dependency set identical to the previous tasks (`Flask` and `pytest`), and the implementation is small, explicit and covered by dedicated tests. The token is per-session; it is not rotated because there is no login/logout in the official scope.

### Server-side validation

- All fields are validated on the server; HTML attributes are convenience only.
- Employee rules: required names/email/phone/address/department/job title/type/hire date/status; email format; phone 7–15 digits; enums; ISO dates; future-date rejection; DOB before hire date; working age 16–100; emergency phone validated when supplied; notes/address lengths.
- Department rules: code format and uppercase normalisation; name length; description length.
- Duplicate checks: email (NOCASE), department code/name (NOCASE).
- Validation failures return HTTP 400 with the entered values and field messages.
- Database `NOT NULL`, `CHECK`, `UNIQUE` and foreign-key constraints are the second line of defence.

### SQL safety

- Every value is passed as a bound parameter.
- Sort columns and directions come from fixed whitelists.
- Page sizes and offsets are cast to integers and capped.
- `LIKE` wildcards are escaped.
- No SQL is constructed in templates or route handlers.

### Output safety

- Jinja2 autoescaping is used for all user content; no `|safe` is applied to user data.
- Tests submit `<script>` content and verify it is escaped.
- Error pages never show stack traces, SQL, database paths or internal exception text.
- The 500 handler logs the exception server-side and renders only a generic message.

### Other protections

- Deletes are POST-only and CSRF-protected.
- POST/Redirect/GET and disabled submit buttons reduce duplicate submissions.
- CSV formula injection is neutralised.
- Response headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`.
- `SECRET_KEY` can be supplied by environment variable; the development fallback is documented and must be replaced for deployment.

### Authentication limitation

Authentication, roles and per-user audit trails are **not** part of the official Task 04 requirements. Anyone who can reach the application is treated as the HR administrator. This is explicitly documented as a known limitation.

---

## 16. Installation Instructions

### Prerequisites

- Windows, macOS or Linux.
- Python 3.13.x (the project was built and tested on Python 3.13.16).
- Internet access for the pinned Bootstrap/font CDNs and for `pip install`.

### Get the project

The project already lives at:

```text
D:\Project\Auspify\Task-04-Employee-Management-System
```

It is part of the existing `D:\Project\Auspify` Git repository. Do not run `git init` inside Task 04.

Open PowerShell:

```powershell
cd D:\Project\Auspify\Task-04-Employee-Management-System
```

---

## 17. Virtual Environment Setup

Create a project-local virtual environment, matching the previous internship projects:

```powershell
python -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation scripts, either use the explicit interpreter path shown below or run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

The explicit path used throughout this README avoids activation issues:

```powershell
.\.venv\Scripts\python.exe
```

---

## 18. Dependency Installation

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` pins:

```text
Flask==3.1.3
pytest==9.2.0
```

No database driver, ORM, CSS framework build tool or JavaScript package is required.

### Optional browser QA dependency

Playwright is **not** in `requirements.txt` and is not needed to run the application or its pytest suite. To reproduce the browser QA locally:

```powershell
.\.venv\Scripts\python.exe -m pip install playwright==1.65.2
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe scripts\browser_qa.py
```

Playwright can be removed afterwards:

```powershell
.\.venv\Scripts\python.exe -m pip uninstall -y playwright greenlet
```

---

## 19. Application Execution

### Option A — direct Python entry point

```powershell
.\.venv\Scripts\python.exe app.py
```

Open <http://127.0.0.1:5000>. `app.py` runs Flask in debug mode for local development.

### Option B — Flask CLI without the reloader

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5058 --no-reload
```

This is the command used for browser QA and avoids the reloader child process.

### Database location

The default database is:

```text
instance/employee_management.db
```

It is created automatically with the schema on the first run. The folder and database are gitignored. To run with a different database path in development, pass a `test_config`-style override to `create_app`, as the tests and QA scripts do.

### Production note

The Flask development server is used for the internship deliverable. For a real deployment, use a production WSGI server, set a strong `SECRET_KEY`, enable HTTPS and set `SESSION_COOKIE_SECURE=True`.

---

## 20. Demo Data Instructions

The application always starts with an empty schema on a fresh checkout. Demo data is created only when the seed script is run explicitly.

### Seed realistic demo data

```powershell
.\.venv\Scripts\python.exe seed_demo.py
```

The script:

- creates 6 departments: HR, Engineering, Finance, Sales, Marketing, Operations;
- creates 60 deterministic employees with unique emails and phones;
- includes all employment types and statuses;
- includes recent hires within the last 30 days;
- includes employees with optional fields populated and omitted;
- uses the application's own database functions, so all constraints and employee-code generation are exercised.

### Reset and reseed

```powershell
.\.venv\Scripts\python.exe seed_demo.py --reset
```

`--reset` drops and recreates the employee/department tables, then reseeds. It is destructive and intended for local development only.

### Idempotency

Running the seed without `--reset` adds only missing records. It is safe to run repeatedly and never creates duplicate employees or departments. The QA run verified:

```text
First run : 6 departments added, 60 employees added
Second run: 0 departments added, 0 employees added, 60 employees skipped
```

### Return to a completely empty database

Stop the application, delete `instance/employee_management.db`, and start the app again. The schema is recreated with zero records.

---

## 21. Testing Instructions

### Automated test suite

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

**Actual result on 27 November 2026:**

```text
........................................................................ [ 46%]
........................................................................ [ 93%]
..........                                                               [100%]
154 passed in 9.33s
```

Test distribution (collected cases):

| Module | Cases | Focus |
| --- | ---: | --- |
| `test_database_core.py` | 20 | Schema, PRAGMAs, DAO CRUD, code generation, 5-digit format, duplicate email, FK/CHECK constraints, rollback, persistence, pagination, query counts, indexes, seed idempotency |
| `test_employees.py` | 48 | Registration, required/invalid fields, age/date rules, codes, duplicate email, detail, edit/self-email/duplicate email, optional fields, delete, 404/405, CSRF, XSS, list, empty states, pagination |
| `test_departments.py` | 25 | Create/edit/search, code/name normalisation, duplicates, counts, delete guard, missing ids, CSRF, inline edit mode |
| `test_search.py` | 20 | Search across all fields, phone digits, case-insensitivity, filters, combined filters, date ranges, sorting, invalid sort fallback, pagination, filter preservation, no-match states |
| `test_reports.py` | 21 | Seven reports, status forcing, grouped rows, recent window, filters, date errors, summaries, CSV headers/rows/filename/BOM, formula injection, UI/CSV consistency |
| `test_dashboard.py` | 7 | Zeroed empty state, stats, distribution, recent hires, quick links, 30-day count |
| `test_infrastructure.py` | 13 | Security headers, session flags, CSRF on every POST route, 404/405 precedence, branded errors, safe 500 page, SQL-injection-shaped input, empty pages |

### Test isolation

- Each test receives a brand-new SQLite file under pytest's `tmp_path`.
- The real `instance/employee_management.db` is never touched.
- A `csrf_token` fixture places a known token in the test client's signed session.
- A `submit` fixture injects it into every ordinary POST, while dedicated tests use raw `client.post` to prove missing/invalid tokens are rejected.
- Factories create departments and employees without duplicating setup code.
- Direct SQL helpers verify constraints and invariants.

### Browser QA

With the optional Playwright dependency installed:

```powershell
.\.venv\Scripts\python.exe scripts\browser_qa.py
```

The script starts two real Flask servers on dedicated ports (demo-seeded and empty databases), drives Chromium, saves screenshots to `docs/screenshots/`, and verifies:

- page titles, HTTP status and page-level horizontal overflow at each viewport;
- zero console errors and zero uncaught page errors;
- search and pagination;
- registration, edit and deletion of an employee through the real UI (including CSRF tokens);
- department add/delete through the real UI;
- report tabs and summary rendering;
- CSV download headers/content/BOM;
- delete confirmation modal;
- mobile sidebar open/close;
- empty-database dashboard and directory screens.

**Actual final result:** 18 page renders checked; console errors 0; page errors 0; page overflow 0; all interaction checks passed. See `docs/QA-REPORT.md` for the full matrix.

### Performance measurement

```powershell
.\.venv\Scripts\python.exe scripts\perf_check.py
```

This creates a temporary 1,000-employee database, prints timing statistics and query plans, and never touches the instance database. The recorded results are in Section 14 and in the QA report.

---

## 22. Screenshots

All screenshots were captured from the running application via Playwright Chromium.

### Desktop (1440 × 900)

![Employee directory](docs/screenshots/employees.png)

![Add employee](docs/screenshots/add-employee.png)

![Employee profile](docs/screenshots/employee-detail.png)

![Department management](docs/screenshots/departments.png)

![Recently joined report](docs/screenshots/reports-recent.png)

![Department-wise report](docs/screenshots/reports-department.png)

![Delete confirmation](docs/screenshots/delete-confirmation.png)

### Tablet (820 × 1000)

![Dashboard tablet](docs/screenshots/dashboard-tablet.png)

### Mobile (390 × 844)

![Dashboard mobile](docs/screenshots/dashboard-mobile.png)

![Employees mobile](docs/screenshots/employees-mobile.png)

![Reports mobile](docs/screenshots/reports-mobile.png)

### Empty database

![Empty dashboard](docs/screenshots/dashboard-empty.png)

![Empty employee directory](docs/screenshots/employees-empty.png)

### Full screenshot inventory

| File | Viewport / purpose |
| --- | --- |
| `dashboard.png` | 1440 desktop dashboard |
| `employees.png` | 1440 directory |
| `add-employee.png` | 1440 registration form |
| `employee-detail.png` | 1440 employee profile |
| `edit-employee.png` | 1440 edit form |
| `departments.png` | 1440 department management |
| `reports.png` | 1440 complete employee report (60 rows) |
| `reports-recent.png` | 1440 recently joined report (8 rows) |
| `reports-department.png` | 1440 department-wise report |
| `delete-confirmation.png` | 1440 delete modal |
| `dashboard-tablet.png` | 820 tablet dashboard |
| `employees-tablet.png` | 820 tablet directory |
| `reports-tablet.png` | 820 tablet report |
| `dashboard-mobile.png` | 390 mobile dashboard |
| `employees-mobile.png` | 390 mobile directory |
| `add-employee-mobile.png` | 390 mobile registration |
| `reports-mobile.png` | 390 mobile report |
| `dashboard-empty.png` | 1440 empty dashboard |
| `employees-empty.png` | 1440 empty directory |

---

## 23. Known Limitations

- **No authentication or role-based access.** The official task does not require it; all routes are public to anyone who can reach the server.
- **SQLite single-node database.** Appropriate for an internship deliverable and small teams, not for high-concurrency production use.
- **Flask development server.** The project uses the built-in server; a production WSGI server is not included.
- **No payroll, salary, attendance, leave, recruitment or performance-review modules.** These are outside the official Task 04 scope.
- **No soft-delete or audit trail.** Deleting an employee permanently removes the row; departments with employees are protected, but employee deletion is immediate after confirmation.
- **Reports load all matching rows.** This guarantees complete CSV exports but means a very large report can produce a long page. The employee directory itself is paginated.
- **Leading-wildcard search.** `LIKE '%term%'` cannot use a B-tree index; filters and sort columns are indexed instead.
- **CSRF token is per-session and not rotated.** There is no login/logout flow in scope; the token is still checked on every POST with constant-time comparison.
- **CDN dependency.** Bootstrap, Bootstrap Icons and Google Fonts are pinned CDNs, as in the previous tasks; network access is required for their full styling.
- **CSV is the only export format.**
- **Demo reset is destructive.** `seed_demo.py --reset` is a developer tool and must not be run against a real database.
- **No file uploads**, so uploaded-file validation does not apply. Exported CSV data is validated/neutralised.

---

## 24. GitHub Publication Instructions

The parent folder `D:\Project\Auspify` is already the internship Git repository. **No commits, pushes or repository initialisation were performed by the implementation assistant.** When you are ready to publish Task 04, review and commit from the parent repository:

```powershell
cd D:\Project\Auspify

# Confirm that only Task 04 files are new/uncommitted.
git status

# Stage the complete Task 04 folder (source, tests, docs, screenshots).
git add Task-04-Employee-Management-System

# Commit with a descriptive message.
git commit -m "feat: complete Task 04 Employee Management System"

# Push to the configured remote/branch.
git push origin main
```

Before publishing, confirm:

- `.venv/`, `__pycache__/`, `.pytest_cache/`, `instance/*.db`, SQLite side files, `.env` and IDE files are ignored.
- The README and `docs/QA-REPORT.md` contain actual results, not placeholders.
- No previous task folder was modified.
- `requirements.txt` contains only the runtime/test dependencies.

Do not run `git init`; the parent repository already exists.

---

## 25. Technical Decisions and Learning Notes

### Application factory and DAO split

`create_app(test_config)` makes the application testable: tests can point `DATABASE` at a temporary file. All SQL is in `database.py`, so routes never concatenate SQL and database functions can be tested directly. This is the same pattern used in Tasks 01–03.

### Generated employee codes

Inserting a temporary UUID code and updating it to `EMP-{id:04d}` inside the same transaction avoids `MAX(code)+1` races and supports ids beyond 9,999. It also guarantees a code is never reused after deletion.

### Manual CSRF instead of a form library

The project already uses plain HTML forms and a small dependency set. A session synchronizer token with `hmac.compare_digest` adds the required protection without adding Flask-WTF. Dedicated tests prove missing and invalid tokens are rejected and that valid tokens are present in every form.

### Date rules in one place

The validator owns future-date checks, DOB ordering and the 16–100 working-age rule. The dashboard’s 30-day new-hire window and the recently-joined report use Python `date.today()` so all date calculations agree near midnight. SQLite stores ISO text for correct ordering.

### Explicit report row grains

Employee-level reports export employee rows; department-wise and employment-type reports export grouped rows. This mirrors Task 03’s category-wise inventory report and prevents the common bug where an on-screen aggregate and a CSV detail table disagree.

### No chart library

The dashboard uses accessible CSS bars and status rows rather than a JavaScript chart dependency. This keeps the app lightweight, avoids extra console/CDN surface, works without JavaScript for the data display, and remains responsive.

### Measured performance, not guesses

`scripts/perf_check.py` uses a temporary 1,000-employee database and records real timings and query plans. The QA report includes both the fast indexed filter paths and the honest cost of an unfiltered 1,000-row report.

### Tests as evidence

The suite includes security-shaped inputs (CSRF failures, SQL-injection-shaped search, HTML escaping), report/CSV consistency checks, database constraints, query-count checks and seed idempotency. Actual counts and output are recorded in this README and the QA report.

---

## 26. Author and Acknowledgements

**Author:** Pasindu Dilshan Hettiarachchi  
**Project:** Task 04 — Employee Management System  
**Organisation:** Auspify Technologies — Software Development Internship  
**Date:** 27 November 2026

Acknowledgements:

- Auspify Technologies for the internship task structure.
- The earlier internship projects (Task 01 Student Management, Task 02 Library Management, Task 03 Inventory Management) for the shared admin design system, architecture conventions and testing patterns.
- Flask, SQLite, Bootstrap, Bootstrap Icons, Google Fonts and pytest communities.

The implementation is intended as a learning artifact: it documents its decisions, limitations and actual test/QA evidence rather than claiming capabilities outside the official scope.

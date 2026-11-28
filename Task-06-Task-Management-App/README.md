# Auspify Tasks — Task Management App

A focused productivity application for managing tasks, projects and deadlines.
Built for **Task 06** of the Auspify Technologies Software Development Internship
using the same Flask, SQLite, Bootstrap and testing conventions as Tasks 01–05.

![Dashboard](docs/screenshots/dashboard-desktop.png)

---

## Quick Start

```powershell
cd D:\Project\Auspify\Task-06-Task-Management-App
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe seed_demo.py --reset
.\.venv\Scripts\python.exe app.py
```

Open <http://127.0.0.1:5000> and sign in with:

| Account | Email | Password |
|---|---|---|
| Demo user | `demo@auspify.test` | `Demo@12345` |
| Second demo user | `nimal@auspify.test` | `Demo@12345` |

Run the automated suite with:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

---

## Table of Contents

1. [Project Title and Overview](#1-project-title-and-overview)
2. [Project Objectives](#2-project-objectives)
3. [Official Requirements and Scope Decision](#3-official-requirements-and-scope-decision)
4. [Features](#4-features)
5. [Technology Stack](#5-technology-stack)
6. [Project Architecture and Folder Structure](#6-project-architecture-and-folder-structure)
7. [Database Design](#7-database-design)
8. [User Roles and Permissions](#8-user-roles-and-permissions)
9. [Installation and Setup](#9-installation-and-setup)
10. [Running the Application](#10-running-the-application)
11. [Demo Accounts and Seed Data](#11-demo-accounts-and-seed-data)
12. [Running Automated Tests](#12-running-automated-tests)
13. [Browser QA and Performance Testing](#13-browser-qa-and-performance-testing)
14. [Security Measures](#14-security-measures)
15. [Task and Project Workflows](#15-task-and-project-workflows)
16. [CSV Export](#16-csv-export)
17. [Known Limitations](#17-known-limitations)
18. [Project Documentation and Screenshots](#18-project-documentation-and-screenshots)
19. [Important Note About Official Task Requirements](#19-important-note-about-official-task-requirements)
20. [Author and Acknowledgements](#20-author-and-acknowledgements)

---

## 1. Project Title and Overview

**Auspify Tasks — Task Management App** is the Task 06 deliverable of the Auspify
Technologies Software Development Internship. It is a local Flask web application,
not a production deployment.

The application provides one authenticated role: a **user** with a private
workspace. Each user can:

- register, sign in and sign out;
- create, view, edit, complete, reopen and delete tasks;
- assign tasks to projects;
- set priorities, statuses and due dates;
- search, filter, sort and paginate their task list;
- see overdue, due-today and upcoming deadlines;
- review completion, on-time and workload reports;
- export their tasks to CSV.

The application follows the architecture and visual conventions established in
Tasks 01–05:

- Flask application factory with nested route functions;
- all SQL in `database.py`;
- pure validation helpers in `validators.py`;
- SQLite as the local database;
- Bootstrap 5 and the shared Auspify admin shell;
- manual CSRF protection and server-side authorization;
- pytest tests with a fresh temporary database per test;
- README and QA documentation with measured evidence.

### Evidence at a glance

| Item | Actual result |
|---|---|
| Automated tests | **264 passed** |
| Browser QA | **PASS** |
| Screenshots | **15 PNGs** in `docs/screenshots/` |
| Seeded demo data | 2 users, 4 projects, 30 tasks |
| QA report | `docs/QA-REPORT.md` |
| Deployment | Local development server only; no production deployment claimed |
| Scope decision | Task Management App; the PDF's Task 05/Task 06 mismatch is documented |

---

## 2. Project Objectives

1. **Deliver a complete task manager**, not isolated forms: authentication,
   ownership, tasks, projects, deadlines, reporting and export must work together.
2. **Keep every user's data private.** Every task and project query is scoped by
   the authenticated user, and cross-user access returns 404.
3. **Make deadlines useful.** Demonstrate overdue, due-today and upcoming work
   clearly on the dashboard and in task filters.
4. **Provide meaningful performance reporting.** Completion rate, on-time rate,
   average completion time, status/priority mix, weekly throughput and project
   workload are calculated from the user's real tasks.
5. **Use the established Auspify conventions.** Reuse the shared shell,
   typography, navigation, cards, forms, badges, pagination and responsive
   behaviour from Tasks 01–05.
6. **Protect the application.** Hashed passwords, CSRF tokens, parameterized SQL,
   escaped output, safe redirects, security headers and server-side validation.
7. **Produce evidence, not claims.** Automated tests, browser QA, screenshots and
   measured local performance are recorded in `docs/QA-REPORT.md`.
8. **Handle the official requirement conflict transparently.** The PDF mismatch
   is documented, the chosen interpretation is explicit, and a clarification
   request is prepared for Auspify Technologies.

---

## 3. Official Requirements and Scope Decision

### Official Task 06 text

The internship PDF (`SOFTWARE DEVELOPMENT TASK LIST.pdf`, page 11) contains:

> **Task 6 (Advanced) – Task Management App**
>
> **Description:** Build a productivity application that helps users manage tasks
> and deadlines efficiently.
>
> **Task Workflow**
> 1. Create user authentication.
> 2. Develop examination modules.
> 3. Implement result calculation.
> 4. Generate score reports.
> 5. Test system security.
>
> **Key Features**
> - User Login
> - Online Tests
> - Automated Results
> - Performance Reports
>
> **Skills You Will Learn**
> - Authentication Systems
> - Secure Software Development
> - Data Validation
> - System Integration

The page is internally inconsistent: the title and description describe a task
manager, while steps 2–4 and three key features describe an online examination
system.

### The Task 05 / Task 06 mismatch

| Section | Title and description | Workflow and key features printed underneath |
|---|---|---|
| **Task 5** | Online Examination System — "conducting online examinations" | Product API, product listing/details, product search/filter, **RecyclerView**, UI optimization |
| **Task 6** | Task Management App — "manage tasks and deadlines" | Examination modules, result calculation, score reports, online tests, automated results |

Task 05 was already implemented as the **Online Examination System**, using the
examination workflow printed under Task 06 as its functional specification. The
Task 05 README documents that decision in its section 18.

Therefore, the examination workflow under Task 06 is already delivered. A second
examination system would duplicate Task 05 and add little learning or portfolio
value. The one major official deliverable not yet built is Task 06's **title and
description**: the Task Management App.

### Selected interpretation

This project implements **Option A — the Task Management App**:

- Task 06's title and description are treated as the deliverable;
- Task 06's examination workflow is **cross-referenced to Task 05**, not repeated;
- Task 06's skills — authentication systems, secure software development, data
  validation and system integration — are fully exercised;
- the "Performance Reports" key feature is interpreted as **productivity
  performance reports** (completion rate, on-time rate, workload, CSV export),
  not examination score reports.

This is a documented project interpretation, not confirmation from Auspify
Technologies. A clarification request is included in
[section 19](#19-important-note-about-official-task-requirements) and in
`docs/CLARIFICATION.md`.

---

## 4. Features

### Authentication and account security

- Registration with full name, email and password confirmation.
- Email addresses are unique case-insensitively and normalised to lowercase.
- Passwords are hashed with Werkzeug's `generate_password_hash` (scrypt).
- Login, logout and session handling.
- Generic login errors do not reveal whether an email exists.
- Safe post-login redirects allow only local paths.
- A private workspace per user; no administrator role and no shared tasks.

### Dashboard

- Time-aware greeting and current date.
- Completion-rate hero with progress bar.
- KPI cards: due today, overdue, in progress, completed this week.
- Today's focus list combining overdue and due-today tasks.
- Upcoming deadlines for the next seven days.
- Recent activity.
- Project mini-cards with task counts and progress.

### Task management

- Create, view, edit, complete, reopen and delete tasks.
- Fields: title, description, project, priority, status and due date.
- Statuses: **To do**, **In progress**, **Completed**.
- Priorities: **Low**, **Medium**, **High**.
- Completion sets `completed_at`; reopening clears it.
- Editing a completed task preserves its original completion timestamp.
- Overdue, due-today, due-soon and completed indicators.
- Optional due dates; undated tasks are supported.
- POST-only deletion with a confirmation modal.
- Empty states and accessible validation messages.

### Projects

- Create, edit, archive/restore and delete projects.
- Project name unique per user, case-insensitively.
- Colour per project, shown in chips, cards and reports.
- Task counts, open/completed counts and progress percentage.
- Deleting a project leaves its tasks intact and unassigned.

### Search, filter, sort and pagination

- Search across title, description and project name.
- Filters: status, priority, project, and deadline window
  (overdue, today, next 7 days, has a due date, no due date).
- Sort: due date (open first), priority, status, created, updated, title.
- Ascending or descending direction.
- Pagination with 10, 15, 25 or 50 rows per page.
- Filter state preserved in pagination links.
- Invalid filter values fall back to safe defaults instead of breaking the page.

### Reports

- Completion rate.
- On-time completion rate (completed on or before the due date).
- Average days from creation to completion.
- Open tasks, overdue count and due-this-week count.
- Eight-week completion trend.
- Status and priority distributions.
- Project workload table with progress bars.
- CSV export of the user's tasks.

### Demo data

- Deterministic, idempotent seed script.
- `--reset` drops and recreates all application tables.
- Two users, four projects and thirty tasks with varied statuses, priorities,
  deadlines and completion history.
- Demo data is never inserted automatically on application startup.

---

## 5. Technology Stack

| Layer | Choice | Version |
|---|---|---|
| Language | Python | 3.13 |
| Web framework | Flask | 3.1.3 |
| Database | SQLite via stdlib `sqlite3` | 3.50.4 (as measured) |
| Templates | Jinja2 (bundled with Flask) | — |
| UI framework | Bootstrap | 5.3.3 (CDN) |
| Icons | Bootstrap Icons | 1.11.3 (CDN) |
| Fonts | Inter, Plus Jakarta Sans | Google Fonts (CDN) |
| Charts | Chart.js | 4.4.1 (CDN) |
| JavaScript | Vanilla ES5-compatible DOM scripts | — |
| Testing | pytest | 9.2.0 |
| Browser QA | Playwright (QA-only, not in requirements) | 1.65.2 |

No ORM, no SPA framework, no build tooling and no new application framework were
introduced. The stack intentionally matches Tasks 01–05.

---

## 6. Project Architecture and Folder Structure

### Architecture

The application uses the same layered structure as the previous tasks:

```
Browser
   │
   ▼
Flask routes in app.py
   │  - authentication, CSRF, authorization, validation orchestration
   │  - pagination, CSV, error handlers, presentation helpers
   ▼
validators.py (pure functions)
   │  - form extraction, normalisation, field errors, typed payloads
   ▼
database.py (all SQL)
   │  - schema, connections, transactions, DAO, statistics
   ▼
SQLite (instance/task_management.db)
```

- `app.py` never constructs SQL.
- `validators.py` never imports Flask or SQLite.
- Templates never query the database.
- All writes use bound parameters and `BEGIN IMMEDIATE` transactions.

### Application route map

| Method | Route | Purpose |
|---|---|---|
| GET, POST | `/register` | Create an account |
| GET, POST | `/login` | Sign in |
| POST | `/logout` | Sign out |
| GET | `/` | Dashboard |
| GET | `/tasks` | Task list, search, filters, sorting, pagination |
| GET, POST | `/tasks/add` | Create a task |
| GET | `/tasks/<id>` | Task detail |
| GET, POST | `/tasks/<id>/edit` | Edit a task |
| POST | `/tasks/<id>/complete` | Mark a task complete |
| POST | `/tasks/<id>/reopen` | Reopen a task |
| POST | `/tasks/<id>/delete` | Delete a task |
| GET | `/projects` | Project list |
| GET, POST | `/projects/add` | Create a project |
| GET, POST | `/projects/<id>/edit` | Edit a project |
| POST | `/projects/<id>/archive` | Archive or restore a project |
| POST | `/projects/<id>/delete` | Delete a project |
| GET | `/reports` | Progress reports |
| GET | `/reports/export.csv` | Export tasks to CSV |

### Folder structure

```
Task-06-Task-Management-App/
├── app.py                       # Flask factory, routes, CSRF, auth, CSV, errors
├── database.py                  # schema, connections, DAO, statistics
├── validators.py                # pure validation helpers
├── seed_demo.py                 # deterministic demo data
├── requirements.txt             # Flask 3.1.3, pytest 9.2.0
├── .gitignore
├── README.md
├── docs/
│   ├── QA-REPORT.md
│   ├── CLARIFICATION.md
│   └── screenshots/             # 15 browser-QA screenshots
├── instance/                    # gitignored runtime database
├── scripts/
│   ├── browser_qa.py            # Playwright QA and screenshots
│   └── perf_check.py            # DAO and route benchmarks
├── static/
│   ├── css/
│   │   ├── style.css            # shared Auspify shell
│   │   └── tasks.css            # Task 06 domain layer
│   ├── js/
│   │   ├── script.js            # shared shell behaviour
│   │   └── tasks.js             # project colour picker, small interactions
│   └── images/favicon.svg
├── templates/
│   ├── base.html                # authenticated shell
│   ├── auth_base.html           # split-screen auth shell
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── tasks.html
│   ├── task_detail.html
│   ├── task_form.html
│   ├── _task_form.html
│   ├── projects.html
│   ├── project_form.html
│   ├── _project_form.html
│   ├── reports.html
│   ├── _pagination.html
│   ├── _macros.html
│   └── error.html
└── tests/
    ├── __init__.py
    ├── conftest.py
    ├── test_auth.py
    ├── test_tasks.py
    ├── test_projects.py
    ├── test_search_filters.py
    ├── test_dashboard_reports.py
    ├── test_database_core.py
    ├── test_security.py
    ├── test_seed.py
    └── test_infrastructure.py
```

---

## 7. Database Design

### Tables

#### `users`

| Column | Type | Constraints |
|---|---|---|
| `id` | INTEGER | Primary key, autoincrement |
| `full_name` | TEXT | Not null; 2–100 characters after trimming |
| `email` | TEXT | Not null; 3–120 characters; unique case-insensitive index |
| `password_hash` | TEXT | Not null; 20–512 characters |
| `created_at` | TEXT | UTC timestamp |
| `updated_at` | TEXT | UTC timestamp |

#### `projects`

| Column | Type | Constraints |
|---|---|---|
| `id` | INTEGER | Primary key, autoincrement |
| `user_id` | INTEGER | FK → `users.id`, `ON DELETE CASCADE` |
| `name` | TEXT | Not null; 1–60 characters; unique per user, case-insensitive |
| `description` | TEXT | Default `''`; ≤500 characters |
| `color` | TEXT | Default `#2563eb`; six-digit hex colour |
| `is_archived` | INTEGER | `0` or `1` |
| `created_at` | TEXT | UTC timestamp |
| `updated_at` | TEXT | UTC timestamp |

#### `tasks`

| Column | Type | Constraints |
|---|---|---|
| `id` | INTEGER | Primary key, autoincrement |
| `user_id` | INTEGER | FK → `users.id`, `ON DELETE CASCADE` |
| `project_id` | INTEGER | Nullable FK → `projects.id`, `ON DELETE SET NULL` |
| `title` | TEXT | Not null; 1–120 characters |
| `description` | TEXT | Default `''`; ≤2,000 characters |
| `priority` | TEXT | `low`, `medium`, `high`; default `medium` |
| `status` | TEXT | `todo`, `in_progress`, `completed`; default `todo` |
| `due_date` | TEXT | Nullable; valid ISO `YYYY-MM-DD` calendar date |
| `completed_at` | TEXT | Nullable; UTC timestamp, set only for completed tasks |
| `created_at` | TEXT | UTC timestamp |
| `updated_at` | TEXT | UTC timestamp |

### Relationships

```
users 1 ─── N projects
users 1 ─── N tasks
projects 1 ─── N tasks   (optional; deleting a project unassigns its tasks)
```

A task's project must belong to the same user. SQLite cannot express that
cross-table ownership rule cleanly with this schema, so `database.py` enforces it
and the test suite covers it.

### Indexes

| Index | Purpose |
|---|---|
| `idx_users_email_unique` | Case-insensitive email uniqueness |
| `idx_projects_user_name_unique` | Unique project name per user |
| `idx_projects_user_archived` | Active/archived project filtering |
| `idx_tasks_user_status` | Status filters and report counts |
| `idx_tasks_user_due` | Deadline sorting and overdue filters |
| `idx_tasks_user_priority` | Priority filters |
| `idx_tasks_user_updated` | Recent-activity ordering |
| `idx_tasks_project` | Project workload and project filters |

### Integrity and transactions

- Foreign keys are enabled on every connection.
- `busy_timeout` is set to 5 seconds.
- All writes use `BEGIN IMMEDIATE` with rollback on exception.
- Completed tasks must have `completed_at`; open tasks must not.
- Due dates must match `YYYY-MM-DD` and be real calendar dates.
- Priority, status, project colour and length limits are enforced in SQLite.
- Deleting a user cascades to projects and tasks.
- Deleting a project sets `tasks.project_id` to `NULL`.

### Date handling

- `due_date` is a **local calendar date**. Deadlines are calendar concepts, so a
  date-only value avoids timezone drift.
- `created_at`, `updated_at` and `completed_at` are **UTC timestamps**.
- Display uses the server's local timezone via `database.format_local_datetime`.

---

## 8. User Roles and Permissions

There is **one role: authenticated user**.

- Registration is open.
- A user can access only their own tasks and projects.
- Every DAO query includes `user_id = ?`.
- Cross-user reads, edits, deletes and status changes return **404**.
- Project ownership is validated when a task is created or edited.
- There is no administrator role. A task manager holds private personal data, and
  an administrator able to read every user's tasks would be a privacy
  anti-pattern. The official key feature only requires user login.

---

## 9. Installation and Setup

### Prerequisites

- Windows, macOS or Linux
- Python 3.13 (Python 3.11+ should work)
- Internet access for the Bootstrap, icon, font and Chart.js CDNs

### Clone or navigate

```powershell
cd D:\Project\Auspify\Task-06-Task-Management-App
```

### Virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
```

### Dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` contains only:

```text
Flask==3.1.3
pytest==9.2.0
```

Playwright is QA-only and is not required to run the application.

### Database initialisation

The database schema is created automatically when the application starts. To
create the seed database explicitly:

```powershell
.\.venv\Scripts\python.exe seed_demo.py --reset
```

The runtime database lives at `instance/task_management.db` and is gitignored.

---

## 10. Running the Application

```powershell
.\.venv\Scripts\python.exe app.py
```

Open <http://127.0.0.1:5000>.

For a stable local secret, set the `SECRET_KEY` environment variable before
starting the server. The built-in development default is clearly marked and is
not suitable for deployment.

---

## 11. Demo Accounts and Seed Data

The deterministic seed creates:

- 2 users;
- 4 projects;
- 30 tasks across all statuses and priorities;
- overdue, due-today, upcoming and undated tasks;
- completed tasks spread across the last eight weeks.

| Account | Email | Password |
|---|---|---|
| Demo user | `demo@auspify.test` | `Demo@12345` |
| Second demo user | `nimal@auspify.test` | `Demo@12345` |

Commands:

```powershell
# Add missing demo records
.\.venv\Scripts\python.exe seed_demo.py

# Drop everything and recreate the demo data
.\.venv\Scripts\python.exe seed_demo.py --reset
```

Demo data is never inserted automatically on application startup. The demo
accounts exist only after running the seed script and are for local
demonstration only.

---

## 12. Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Actual result on 28 November 2026:

```text
264 passed in 32.32s
```

### Test distribution

| File | Tests | Focus |
|---|---:|---|
| `test_auth.py` | 41 | Registration, login, logout, sessions, CSRF, safe redirects |
| `test_tasks.py` | 35 | Task CRUD, lifecycle, validation, ownership |
| `test_projects.py` | 21 | Project CRUD, uniqueness, archive, delete behaviour |
| `test_search_filters.py` | 29 | Search, filters, sorting, pagination, filtered CSV |
| `test_dashboard_reports.py` | 16 | Dashboard counts, report maths, CSV |
| `test_database_core.py` | 46 | Schema, constraints, transactions, date helpers |
| `test_security.py` | 28 | CSRF, XSS, SQL injection, IDOR, headers |
| `test_seed.py` | 11 | Seed idempotency, reset, demo login, isolation |
| `test_infrastructure.py` | 37 | Error pages, static assets, pagination, presentation helpers |
| **Total** | **264** | |

### Isolation and fixtures

Every test receives a fresh SQLite file in pytest's temporary directory:

```python
create_app({
    "TESTING": True,
    "SECRET_KEY": "test-secret-key",
    "DATABASE": str(tmp_path / "test_tasks.db"),
})
```

Shared fixtures provide a test client, database access, page text, CSRF
submission, login/register helpers, and task/project factories. The real
`instance/task_management.db` is never touched by tests.

---

## 13. Browser QA and Performance Testing

### Browser QA

`scripts/browser_qa.py` starts a temporary demo-seeded Flask app and drives
Chromium with Playwright. It checks:

- console errors and uncaught page errors;
- horizontal overflow at each viewport;
- login and session flow;
- dashboard, task list, task detail and task form;
- task creation and completion;
- projects list and project creation;
- reports and Chart.js rendering;
- CSV download;
- the branded 404 page.

Run it with an environment that has Playwright installed:

```powershell
.\.venv\Scripts\python.exe -m pip install playwright==1.65.2
.\.venv\Scripts\python.exe scripts\browser_qa.py
```

Actual result: **Browser QA PASS**, with 15 screenshots saved in
`docs/screenshots/`.

### Responsive matrix

| Viewport | Size | Result |
|---|---|---|
| Desktop | 1440 × 900 | PASS |
| Tablet | 820 × 1000 | PASS |
| Mobile | 390 × 844 | PASS |

No horizontal overflow, console errors or page errors were detected.

### Screenshot inventory (15)

| File | View |
|---|---|
| `dashboard-desktop.png` | Dashboard, desktop |
| `tasks-desktop.png` | Task list, desktop |
| `task-detail.png` | Task detail |
| `task-form.png` | Create task form |
| `projects-desktop.png` | Project cards |
| `reports-desktop.png` | Reports and charts |
| `error-404.png` | Branded 404 page |
| `dashboard-tablet.png` | Dashboard, tablet |
| `tasks-tablet.png` | Task list, tablet |
| `reports-tablet.png` | Reports, tablet |
| `dashboard-mobile.png` | Dashboard, mobile |
| `tasks-mobile.png` | Task list, mobile |
| `task-detail-mobile.png` | Task detail, mobile |
| `task-form-mobile.png` | Task form, mobile |
| `reports-mobile.png` | Reports, mobile |

### Performance check

`scripts/perf_check.py` runs against a temporary seeded database:

```powershell
.\.venv\Scripts\python.exe scripts\perf_check.py
```

Measured locally on Windows 11, Python 3.13, SQLite 3.50.4, 30 tasks:

| Operation | Mean | p95 | Queries |
|---|---:|---:|---:|
| `list_tasks` (default) | 0.148 ms | 0.173 ms | 2 |
| `list_tasks` (search + filters) | 0.148 ms | 0.178 ms | 2 |
| `list_tasks` page 2 | 0.149 ms | 0.233 ms | 2 |
| `dashboard_stats` | 0.050 ms | 0.062 ms | 1 |
| `report_stats` | 0.474 ms | 0.547 ms | 1 |
| `list_projects` | 0.059 ms | 0.074 ms | 1 |
| `upcoming_tasks` | 0.094 ms | 0.123 ms | 1 |

| HTTP route | Mean | p95 |
|---|---:|---:|
| `GET /` dashboard | 2.224 ms | 1.964 ms |
| `GET /tasks` | 2.080 ms | 2.057 ms |
| `GET /tasks?q=task&status=todo` | 1.231 ms | 1.554 ms |
| `GET /reports` | 1.139 ms | 1.126 ms |
| `GET /reports/export.csv` | 0.993 ms | 1.071 ms |

The task-list query plan uses `idx_tasks_user_due` for the user/deadline access
path. These are local development measurements, not production benchmarks.

---

## 14. Security Measures

### Authentication

- Passwords hashed with Werkzeug scrypt; never stored or displayed in plaintext.
- Password policy: 8–128 characters, at least one letter and one number.
- Generic login failure message for unknown emails and wrong passwords.
- Dummy password hash for unknown emails to reduce timing differences.
- Session cleared on login to prevent session fixation.
- CSRF token rotated on login.
- Logout is POST-only with CSRF protection.
- Safe redirect helper accepts only local absolute paths.

### Authorization

- Every task and project query is scoped by `user_id`.
- Cross-user access returns 404 rather than revealing that a record exists.
- Project ownership is validated when creating or editing a task.
- No administrator role or shared data.

### Request forgery and input

- Per-session CSRF token on every mutating form.
- `hmac.compare_digest` for token comparison.
- POST-only destructive actions.
- Server-side validation for every field; HTML constraints are convenience only.
- Parameterized SQL everywhere; `LIKE` wildcards escaped in search.
- Jinja autoescaping; no user content rendered with `|safe`.
- CSV formula-injection neutralisation.
- Length and enum whitelists for task and project fields.

### Headers and errors

```
X-Content-Type-Options: nosniff
X-Frame-Options: SAMEORIGIN
Referrer-Policy: strict-origin-when-cross-origin
Cache-Control: no-store   (authenticated HTML)
```

- Branded 400, 403, 404, 405 and 500 pages.
- Error pages do not expose stack traces, SQL or internal paths.
- Secret key read from `SECRET_KEY` with a clearly marked development default.

### Known gaps

- No login rate limiting.
- No password reset, email verification or MFA.
- SQLite and the Flask development server are for local demonstration only.
- CDN-loaded assets require internet access.

---

## 15. Task and Project Workflows

### Account lifecycle

1. Register with name, email and password.
2. Sign in; the session stores only the user id.
3. Every request loads the user and scopes data access.
4. Sign out clears the session and CSRF token.

### Task lifecycle

1. Create a task with a title, optional description, project, priority, status
   and due date.
2. The task appears in the list and dashboard counts.
3. Change status to **In progress** while working on it.
4. Mark it **Completed**; `completed_at` is set.
5. Reopen it; `completed_at` is cleared and the task returns to **To do**.
6. Edit the task at any time; editing a completed task keeps its original
   completion timestamp.
7. Delete it with the confirmation modal; this cannot be undone.

### Project lifecycle

1. Create a project with a name, optional description and colour.
2. Assign tasks to it.
3. View task counts and progress.
4. Archive it to hide it from active views without deleting anything.
5. Restore it when needed.
6. Delete it; its tasks remain and become unassigned.

### Deadline rules

- **Overdue:** open task with a due date before today.
- **Due today:** open task whose due date is today.
- **Due soon:** open task due within the next three days (dashboard styling).
- **Upcoming:** open task due within the next seven days.
- **Completed:** status is completed; deadline styling is neutral.
- **No due date:** allowed; such tasks sort after dated tasks.

### Report calculations

- **Completion rate** = completed tasks ÷ total tasks × 100, rounded to one
  decimal place.
- **On-time rate** = completed tasks finished on or before their due date ÷
  completed tasks that have a due date × 100.
- **Average completion** = average days between `created_at` and `completed_at`
  for completed tasks.
- **Weekly completions** = completed tasks grouped into the eight most recent
  Monday-starting weeks.
- **Project workload** = task counts, open/completed counts and progress by
  project, including an unassigned bucket.

---

## 16. CSV Export

`GET /reports/export.csv` exports the signed-in user's tasks. It accepts the same
search and filter query parameters as the task list.

Columns:

```
Task ID, Title, Project, Priority, Status, Due date, Completed at,
Created at, Description
```

- UTF-8 with a BOM for spreadsheet compatibility.
- Filename: `auspify-tasks-YYYY-MM-DD.csv`.
- Capped at 10,000 rows.
- Cells beginning with `=`, `+`, `-` or `@` are prefixed with an apostrophe to
  neutralise spreadsheet formula injection.

---

## 17. Known Limitations

- **No email or push reminders.** Deadline views are in-app only. Email reminders
  would require SMTP, a scheduler or an external service.
- **Date-only deadlines.** There is no time-of-day or per-user timezone setting.
- **No password reset, email verification or MFA.**
- **No login rate limiting.**
- **No collaboration or task sharing.** Every workspace is private.
- **No tags, subtasks, recurring tasks or calendar view.**
- **No attachments.**
- **Single-node SQLite.** The app is designed for local demonstration, not
  multi-node concurrent use.
- **CDN dependency.** Bootstrap, Bootstrap Icons, Google Fonts and Chart.js load
  from external CDNs.
- **Flask development server.** Not a production deployment; no HTTPS, reverse
  proxy or process manager is configured.
- **Official Task 05/Task 06 document conflict** should still be confirmed with
  Auspify Technologies.

---

## 18. Project Documentation and Screenshots

| Document | Purpose |
|---|---|
| `README.md` | Setup, features, architecture, database, security and scope |
| `docs/QA-REPORT.md` | Test evidence, coverage, browser QA and performance |
| `docs/CLARIFICATION.md` | Draft message to Auspify about the Task 05/06 mismatch |
| `docs/screenshots/` | 15 browser-QA screenshots |

### Key screenshots

**Dashboard**

![Dashboard](docs/screenshots/dashboard-desktop.png)

**Task list**

![Task list](docs/screenshots/tasks-desktop.png)

**Task detail**

![Task detail](docs/screenshots/task-detail.png)

**Projects**

![Projects](docs/screenshots/projects-desktop.png)

**Reports**

![Reports](docs/screenshots/reports-desktop.png)

**Mobile task list**

![Mobile task list](docs/screenshots/tasks-mobile.png)

---

## 19. Important Note About Official Task Requirements

The official internship document is `SOFTWARE DEVELOPMENT TASK LIST.pdf`,
provided separately with the internship materials.

Pages 10–11 contain a genuine title/body mismatch:

| Section | Title and description | Workflow and key features that actually appear |
|---|---|---|
| **Task 5** | **Online Examination System** — "Develop a software platform for conducting online examinations." | Create user authentication; connect with a **product API**; display **product information**; implement **product search and filtering**; optimize UI performance. Skills include **RecyclerView**, API Integration, Dynamic Data Loading and UI Optimization. Key features: **Product Listing, Product Details, Search Products, Filter Products.** |
| **Task 6** | **Task Management App** — "Build a productivity application that helps users manage tasks and deadlines efficiently." | Create user authentication; develop **examination modules**; implement **result calculation**; generate **score reports**; test system security. Skills include Authentication Systems, Secure Software Development, Data Validation and System Integration. Key features: **User Login, Online Tests, Automated Results, Performance Reports.** |

`RecyclerView` is an Android-only UI component. The PDF's internal metadata
identifies the source design as **"Copy of ANDROID DEV TASK LIST(NEW)"**. Tasks
1–4 are internally consistent; only the two advanced tasks have mismatched
bodies.

### What Task 05 already covers

Task 05 is the **Online Examination System**. Its README section 18 documents
that it used the examination workflow printed under Task 06 as its functional
specification. Therefore:

- examination modules, result calculation, score reports, online tests and
  automated results are **already delivered** by Task 05;
- rebuilding them for Task 06 would duplicate an existing project in the same
  repository;
- the remaining official deliverable is Task 06's **title and description** —
  the Task Management App.

### Selected interpretation for Task 06

This project implements the **Task Management App**:

- Task 06's title and description define the product;
- Task 06's skills are exercised through authentication, secure development,
  validation and integration;
- "Performance Reports" is interpreted as productivity reporting;
- the examination workflow is cross-referenced to Task 05 rather than repeated.

This is the **selected project interpretation**, not confirmation from Auspify
Technologies. Final confirmation is still recommended. A suitable clarification
request is:

> **Subject:** Clarification on Task 5 and Task 6 scope
>
> Dear Auspify Technologies team,
>
> I am completing the Software Development Internship tasks and would like to
> confirm the intended scope for Task 6 before implementation.
>
> The task list contains a mismatch:
>
> - **Task 5** is titled "Online Examination System", but its workflow and key
>   features describe a product listing application — product API, product
>   listing/details, search and filtering, and RecyclerView.
> - **Task 6** is titled "Task Management App", but its workflow and key
>   features describe an online examination system — examination modules,
>   result calculation, score reports, online tests and automated results.
>
> I have already implemented Task 5 as the Online Examination System, using the
> examination workflow printed under Task 6 as its functional specification.
>
> Could you please confirm whether Task 6 should be:
>
> **(a)** a Task Management App, based on its title and description; or
> **(b)** another Online Examination System, based on its printed workflow and
> key features?
>
> Thank you for your guidance.
>
> Kind regards,
> Pasindu Dilshan Hettiarachchi
> Software Development Intern

A standalone copy of this draft is available in `docs/CLARIFICATION.md`.

The README documents this decision so an evaluator can see that the conflict was
not silently ignored. The project does not combine the two interpretations by
adding unrelated examination or product-listing features.

---

## 20. Author and Acknowledgements

**Pasindu Dilshan Hettiarachchi**  
Software Development Internship · Auspify Technologies  
November 2026

Built with Flask, SQLite, Bootstrap 5, Bootstrap Icons, Inter, Plus Jakarta Sans
and Chart.js. QA performed with pytest and Playwright. The project follows the
Auspify conventions established across Tasks 01–05 while giving task management a
focused, purpose-built interface.

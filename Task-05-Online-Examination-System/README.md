# Auspify Exams — Online Examination System

**Task 05 (Advanced) · Auspify Technologies Software Development Internship**

A Flask and SQLite web application for conducting timed online examinations,
managing multiple-choice question banks, automatically marking submissions and
reporting student performance.

**Author:** Pasindu Dilshan Hettiarachchi  
**Organisation:** Auspify Technologies  
**Stack:** Python 3.13 · Flask 3.1.3 · SQLite · Bootstrap 5.3.3 · pytest 9.2.0

![Administrator dashboard](docs/screenshots/admin-dashboard.png)

---

## Quick Start

> Skip the `python -m venv .venv` line if the virtual environment already exists.

```powershell
cd D:\Project\Auspify\Task-05-Online-Examination-System
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe seed_demo.py --reset
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5055 --no-reload
```

Open <http://127.0.0.1:5055>.

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@auspify.test` | `Admin@12345` |
| Student | `nimal.perera@student.test` | `Student@12345` |

All seeded student accounts use `Student@12345`. Demo credentials are for local
demonstration only.

Run the automated suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

---

## Table of Contents

1. [Project Title and Overview](#1-project-title-and-overview)
2. [Project Objectives](#2-project-objectives)
3. [Features](#3-features)
4. [Technology Stack](#4-technology-stack)
5. [Project Architecture and Folder Structure](#5-project-architecture-and-folder-structure)
6. [Database Design](#6-database-design)
7. [User Roles and Permissions](#7-user-roles-and-permissions)
8. [Installation and Setup](#8-installation-and-setup)
9. [Running the Application](#9-running-the-application)
10. [Demo Accounts](#10-demo-accounts)
11. [Running Automated Tests](#11-running-automated-tests)
12. [Browser QA and Performance Testing](#12-browser-qa-and-performance-testing)
13. [Security Measures](#13-security-measures)
14. [Examination Workflow](#14-examination-workflow)
15. [Scoring and Result Calculation](#15-scoring-and-result-calculation)
16. [Known Limitations](#16-known-limitations)
17. [Project Documentation and Screenshots](#17-project-documentation-and-screenshots)
18. [Important Note About Official Task Requirements](#18-important-note-about-official-task-requirements)

---

## 1. Project Title and Overview

**Auspify Exams — Online Examination System** is a task-specific examination
platform built for Task 05 of the Auspify Technologies Software Development
Internship. It is a local Flask web application, not a production deployment.

The platform provides two authenticated roles:

- **Students** can register, sign in, browse published examinations, take one
  timed attempt per examination, autosave answers, submit, and review their own
  scores and performance history.
- **Administrators** can create and schedule examinations, build multiple-choice
  question banks, publish and close examinations, monitor attempts, and export
  filtered result reports to CSV.

The application follows the architecture and visual conventions established in
Tasks 01–04:

- Flask application factory with nested route functions;
- all SQL in `database.py`;
- pure validation helpers in `validators.py`;
- SQLite as the local database;
- Bootstrap 5 and the shared Auspify admin shell;
- manual CSRF protection and server-side authorization;
- pytest tests with a fresh temporary database per test;
- README and QA documentation with measured evidence.

The official internship task list contains a significant title/body mismatch
between Tasks 5 and 6. This implementation follows the **selected Option A
scope**: Task 05 is the **Online Examination System**, implemented as a Flask
web application, using the examination workflow printed under Task 6 as the
functional specification. This is explained fully in
[section 18](#18-important-note-about-official-task-requirements). It is a
project interpretation, not confirmation from Auspify Technologies.

**Evidence at a glance**

| Item | Actual result |
|---|---|
| Automated tests | 238 passed |
| Browser QA | PASS |
| Screenshots | 21 PNGs in `docs/screenshots/` |
| Seeded demo data | 11 users, 5 examinations, 30 questions, 16 historical attempts |
| QA report | `docs/QA-REPORT.md` |
| Deployment | Local development server only; no production deployment claimed |

---

## 2. Project Objectives

The project was built to achieve the following objectives:

1. **Deliver a functional examination platform**, not just a collection of
   forms: authentication, examination management, timed attempts, marking,
   results and reporting must work together.
2. **Keep examination rules server-authoritative.** The browser countdown is a
   convenience; start time, expiry, ownership, scoring and result visibility are
   enforced by the Flask application and SQLite.
3. **Protect examination integrity.** Attempts are locked after the first
   student starts an examination, answer keys never reach the attempt page, and
   one student cannot access another student’s attempt or result.
4. **Provide clear administrator control.** Administrators can create drafts,
   add questions, schedule availability, publish, close, review submissions and
   export filtered results.
5. **Use the established Auspify conventions.** The application reuses the
   shared shell, typography, navigation, cards, tables, forms, pagination and
   responsive behaviour from Tasks 01–04 while giving examinations a focused
   attempt interface.
6. **Produce evidence, not claims.** Automated tests, browser QA, screenshots
   and measured local performance are recorded in `docs/QA-REPORT.md`.
7. **Handle the official requirement conflict transparently.** The mismatch is
   documented; the chosen interpretation is explicit; Auspify confirmation is
   still recommended.

---

## 3. Features

### Student authentication and registration

- Public student self-registration with full name, email, password and password
  confirmation.
- Public registration always creates a `student`; a submitted role cannot
  elevate an account.
- Secure login using Werkzeug scrypt password hashes.
- Logout is POST-only and clears the session.
- Session fixation protection: the session is cleared and the CSRF token is
  rotated at login.
- Generic “Invalid email address or password.” response for unknown email and
  wrong password.
- Safe post-login redirects only to local application paths.
- Student and administrator navigation are role-aware.

### Admin dashboard

- Counts for examinations, published examinations, currently available
  examinations, questions, students, submissions, in-progress attempts and
  average score.
- Pass rate across submitted attempts.
- Recent submissions with student, examination, percentage and pass/fail.
- Per-examination performance table with attempts, average and pass rate.
- Recent examination shortcuts.
- Empty states for a new database.

### Exam management

- Create a draft examination with title, description, duration, pass mark and
  optional availability window.
- Edit metadata while the examination is not locked.
- Publish a draft only when it has at least one question and, when scheduled, its
  window has not ended.
- Close a published examination; existing attempts remain valid.
- Delete an examination only when it has zero attempts; its questions are
  deleted in the same transaction.
- Status lifecycle: `draft` → `published` → `closed`.
- Content locking: once any student starts an attempt, details and questions
  cannot be changed. Closed examinations are immutable.
- Scheduled availability is optional; an examination can be open from
  publication until closed.
- Admin examination detail page with lock state, question preview, answer keys,
  attempt summary and status actions.

### Question bank

- Add, edit and delete four-option multiple-choice questions.
- Exactly one correct option (`A`–`D`) per question.
- Positive integer marks (1–100) per question.
- Unique position per examination (1–999), with automatic append when blank.
- Validation for question text, option lengths, distinct options, correct
  answer, marks and position.
- Published examinations must retain at least one question.
- The question bank is locked when the examination is closed or any attempt
  exists.
- Admin question list shows prompts, options, answer keys, marks and positions.
- A student attempt query never selects `correct_option`.

### Timed examinations

- One attempt per student per examination, enforced by a database unique index.
- Server-side `started_at` and `expires_at` for every attempt.
- Optional availability window; start is allowed only inside the window.
- If the scheduled window ends before the full duration, the attempt expiry is
  clamped to the window end.
- Countdown timer with five-minute and one-minute warning states.
- The timer cannot be paused; leaving the page does not stop it.
- A student returning to an in-progress attempt resumes it.

### Answer autosave

- Debounced autosave after a student selects an option.
- `POST /attempts/<id>/save` stores selected options in `attempt_answers` with
  `is_correct` and `awarded_marks` left NULL.
- Autosave never computes or returns correctness and never exposes answer keys.
- Saving/Saved/Failed status is displayed in the attempt sidebar.
- Save timestamps are converted to local time for display.
- If JavaScript is unavailable, the final form submission still works.

### Automatic submission

- The browser submits the attempt when the countdown reaches zero.
- The server also finalises an attempt from persisted answers when the attempt
  page is opened at or after expiry.
- A 10-second grace period accepts a final posted submission that arrives
  immediately after expiry.
- Beyond the grace period, posted answers are ignored and persisted autosaved
  answers are scored.
- Abandoned attempts are lazily finalised after expiry plus grace when relevant
  pages are opened.
- Auto-finalised attempts are labelled **Auto-submitted**.
- Double submission is idempotent and redirects to the existing result.

### Automatic marking

- Correct answer = full positive integer marks.
- Wrong or unanswered = zero.
- No negative marking and no partial credit.
- Total marks and total questions are snapshotted when the attempt starts.
- Percentage is displayed to one decimal place using half-up rounding.
- Pass/fail uses exact integer arithmetic, not the rounded display percentage.
- Score, total marks, percentage, correct count, pass/fail, submission type and
  submission time are stored on the attempt.

### Student results and history

- Immediate result page after submission.
- Score ring, percentage, score out of total, pass mark and pass/fail outcome.
- Correct, incorrect and unanswered counts.
- Time taken and manual/auto-submission indicator.
- Per-question review: question, options, selected answer, correct answer and
  awarded marks.
- Results are visible only to the owning student or an administrator.
- My Results history lists only the student’s submitted attempts.
- History summary shows attempts, passed count, average percentage and best
  percentage.

### Admin reports and CSV export

- Admin results page with search by student or examination.
- Filters for examination, outcome, attempt status, submission type and a local
  submitted-date range.
- Whitelisted sorting and pagination.
- Summary tiles for attempts, submitted count, average, pass rate, highest
  percentage and in-progress count.
- Per-examination performance table.
- CSV export applies the same filters, includes a UTF-8 BOM and neutralises
  spreadsheet formula-injection cells.
- CSV export is administrator-only and capped at 10,000 rows.

---

## 4. Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.13.16 (tested) |
| Web framework | Flask 3.1.3 |
| WSGI utility / password hashing | Werkzeug 3.1.9 |
| Database | SQLite 3.50.4 via Python’s `sqlite3` |
| Templating | Jinja2 (bundled with Flask) |
| Frontend | HTML5, CSS3, Bootstrap 5.3.3 |
| Icons | Bootstrap Icons 1.11.3 |
| Fonts | Inter and Plus Jakarta Sans (Google Fonts) |
| JavaScript | Vanilla JavaScript; Bootstrap bundle |
| Automated tests | pytest 9.2.0, Flask test client |
| Browser QA | Playwright 1.64.1 with Chromium (QA-only) |

`requirements.txt` contains only:

```text
Flask==3.1.3
pytest==9.2.0
```

No ORM, Flask-Login, Flask-WTF or other runtime dependencies are used. Werkzeug
is installed as part of Flask. Playwright is intentionally QA-only and is not a
runtime dependency.

---

## 5. Project Architecture and Folder Structure

### Architecture

```text
Browser
   │  HTML forms / form-encoded JSON autosave
   ▼
Flask application factory (`app.py`)
   │  routes · authentication · CSRF · authorization · presentation · CSV · errors
   ├───────────────┬──────────────────────────────┐
   ▼               ▼                              ▼
`validators.py`  `database.py`                 `templates/`, `static/`
pure form        schema, connections,          Jinja templates, shared Auspify
validation       transactions, all SQL,        shell, exam CSS/JS
                 scoring, expiry engine
   └───────────────┴──────────────┬───────────────┘
                                  ▼
                       SQLite database
             `instance/online_examination.db`
```

Key architectural decisions:

- **Application factory** — `create_app(test_config)` supports isolated test
  databases.
- **No blueprints** — all routes are nested in `app.py`, matching Tasks 01–04.
- **All SQL in `database.py`** — routes do not construct SQL.
- **Pure validation in `validators.py`** — no Flask or SQLite imports.
- **Request-scoped SQLite connection** stored on `flask.g`, with foreign keys
  enabled, a busy timeout and teardown close.
- **Explicit transactions** — application data writes use `BEGIN IMMEDIATE`.
- **Server-owned examination rules** — route handlers orchestrate validation,
  authorization, persistence and redirects.

### Application route map

| Method | Route | Access | Purpose |
|---|---|---|---|
| GET/POST | `/login` | Public | Sign in |
| GET/POST | `/register` | Public | Student registration |
| POST | `/logout` | Logged in | Clear session |
| GET | `/` | Logged in | Role-aware dashboard |
| GET | `/exams` | Student | Browse published examinations |
| GET | `/exams/<int:exam_id>` | Student | Examination instructions/details |
| POST | `/exams/<int:exam_id>/start` | Student | Create or resume attempt |
| GET | `/attempts/<int:attempt_id>` | Owning student | Timed attempt page |
| POST | `/attempts/<int:attempt_id>/save` | Owning student | Autosave selected answers |
| POST | `/attempts/<int:attempt_id>/submit` | Owning student | Finalise and mark attempt |
| GET | `/attempts/<int:attempt_id>/result` | Owner or admin | Result and answer review |
| GET | `/history` | Student | Own submitted-attempt history |
| GET | `/admin/exams` | Admin | Examination list and filters |
| GET/POST | `/admin/exams/add` | Admin | Create draft examination |
| GET | `/admin/exams/<int:exam_id>` | Admin | Examination detail |
| GET/POST | `/admin/exams/<int:exam_id>/edit` | Admin | Edit metadata while unlocked |
| POST | `/admin/exams/<int:exam_id>/publish` | Admin | Publish draft |
| POST | `/admin/exams/<int:exam_id>/close` | Admin | Close published examination |
| POST | `/admin/exams/<int:exam_id>/delete` | Admin | Delete only with zero attempts |
| GET | `/admin/exams/<int:exam_id>/questions` | Admin | Question bank |
| GET/POST | `/admin/exams/<int:exam_id>/questions/add` | Admin | Add question |
| GET/POST | `/admin/exams/<int:exam_id>/questions/<int:question_id>/edit` | Admin | Edit question |
| POST | `/admin/exams/<int:exam_id>/questions/<int:question_id>/delete` | Admin | Delete question |
| GET | `/admin/results` | Admin | Filtered results report |
| GET | `/admin/results/export.csv` | Admin | CSV export |

### Folder structure

```text
Task-05-Online-Examination-System/
├── app.py                      # Flask factory, routes, auth, CSRF, CSV, errors
├── database.py                 # schema, SQL, transactions, scoring, expiry
├── validators.py               # pure form validation and payload helpers
├── seed_demo.py                # deterministic demo data, --reset
├── requirements.txt            # Flask==3.1.3, pytest==9.2.0
├── README.md
├── .gitignore
├── instance/                   # auto-created, Git-ignored
│   └── online_examination.db
├── static/
│   ├── css/style.css           # shared Auspify shell
│   ├── css/exam.css            # examination-specific styling
│   ├── js/script.js            # sidebar, flashes, modal, password toggle
│   ├── js/exam.js              # countdown, autosave, auto-submit
│   └── images/favicon.svg
├── templates/
│   ├── base.html               # authenticated shell
│   ├── auth_base.html          # split-screen auth shell
│   ├── login.html, register.html
│   ├── dashboard_admin.html, dashboard_student.html
│   ├── student_exams.html, exam_detail.html
│   ├── exam_base.html, exam_take.html
│   ├── result.html, student_history.html
│   ├── admin_exams.html, admin_exam_detail.html, exam_form.html
│   ├── admin_questions.html, question_form.html
│   ├── admin_results.html
│   ├── error.html
│   ├── _exam_card.html, _macros.html, _pagination.html
├── tests/
│   ├── conftest.py
│   └── 11 test modules (238 tests)
├── scripts/
│   ├── browser_qa.py           # Playwright QA and screenshots (QA-only)
│   └── perf_check.py           # local timings and query plans
└── docs/
    ├── QA-REPORT.md
    └── screenshots/            # 21 PNGs
```

---

## 6. Database Design

The schema is an idempotent `SCHEMA` string in `database.py`. It is created
automatically when the application first initialises its database. There is no
separate migration framework or `.sql` file.

### Tables

#### `users`

| Column | Type / rule |
|---|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `full_name` | `TEXT NOT NULL`, 2–100 characters |
| `email` | `TEXT NOT NULL`, unique case-insensitively |
| `password_hash` | `TEXT NOT NULL`, 20–512 characters; scrypt hash only |
| `role` | `TEXT NOT NULL DEFAULT 'student'`, CHECK `student` or `admin` |
| `created_at`, `updated_at` | UTC text timestamps |

#### `exams`

| Column | Type / rule |
|---|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `title` | `TEXT NOT NULL`, 3–120 characters |
| `description` | `TEXT NOT NULL DEFAULT ''`, up to 2,000 characters |
| `duration_minutes` | integer 1–480 |
| `pass_mark_percent` | integer 1–100 |
| `status` | `draft`, `published` or `closed` |
| `available_from`, `available_until` | optional UTC text window; both NULL or both set, with end > start |
| `created_by` | FK → `users.id`, `ON DELETE RESTRICT` |
| `published_at`, `closed_at` | lifecycle timestamps |
| `created_at`, `updated_at` | UTC text timestamps |

Database CHECK constraints enforce status/timestamp consistency: drafts have no
published/closed timestamps; published examinations have `published_at` but no
`closed_at`; closed examinations have both.

#### `questions`

| Column | Type / rule |
|---|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `exam_id` | FK → `exams.id`, `ON DELETE RESTRICT` |
| `question_text` | `TEXT NOT NULL`, 5–1,000 characters |
| `option_a` … `option_d` | four non-empty options, 1–300 characters each |
| `correct_option` | `A`, `B`, `C` or `D` |
| `marks` | integer 1–100 |
| `position` | integer 1–999, unique per examination |
| `created_at`, `updated_at` | UTC text timestamps |

CHECK constraints require the four options to be distinct (case-insensitive,
trimmed). The unique index on `(exam_id, position)` prevents duplicate ordering.

#### `attempts`

| Column | Type / rule |
|---|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `exam_id` | FK → `exams.id`, `ON DELETE RESTRICT` |
| `user_id` | FK → `users.id`, `ON DELETE RESTRICT` |
| `started_at`, `expires_at` | UTC text; expiry must be after start |
| `submitted_at` | nullable until finalisation |
| `status` | `in_progress` or `submitted` |
| `submission_type` | `manual` or `auto` |
| `score`, `total_marks`, `total_questions`, `correct_count` | integer snapshots/results |
| `percentage` | `REAL`, 0–100 |
| `passed` | `0` or `1` |
| `created_at` | UTC timestamp |

A unique index on `(user_id, exam_id)` enforces **one attempt per student per
examination**. CHECK constraints enforce score ≤ total marks, valid counts,
percentage range and status/submission consistency.

#### `attempt_answers`

| Column | Type / rule |
|---|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` |
| `attempt_id` | FK → `attempts.id`, `ON DELETE CASCADE` |
| `question_id` | FK → `questions.id`, `ON DELETE RESTRICT` |
| `selected_option` | `A`, `B`, `C` or `D` |
| `is_correct` | NULL during autosave; `0`/`1` after finalisation |
| `awarded_marks` | NULL during autosave; integer after finalisation |
| `answered_at`, `updated_at` | UTC timestamps |

Unique `(attempt_id, question_id)`. Unanswered questions have no row; the review
page uses a LEFT JOIN so unanswered questions still appear.

### Relationships

```text
users 1 ──── * exams       (created_by; RESTRICT)
users 1 ──── * attempts    (user_id; RESTRICT)
exams 1 ──── * questions   (exam_id; RESTRICT)
exams 1 ──── * attempts    (exam_id; RESTRICT)
attempts 1 ── * attempt_answers (CASCADE)
questions 1 ─ * attempt_answers (RESTRICT)
```

- An administrator creates many examinations.
- A student has many attempts, at most one per examination.
- An examination owns many questions and attempts.
- An attempt owns its selected answers.
- Questions used by attempts cannot be deleted.

### Indexes

- `users(email COLLATE NOCASE)` unique; `users(role)`.
- `exams(status, available_from, available_until)`;
  `exams(created_by)`; `exams(title COLLATE NOCASE)`.
- `questions(exam_id, position)` unique; `questions(exam_id)`.
- `attempts(user_id, exam_id)` unique;
  `attempts(user_id, submitted_at)`;
  `attempts(exam_id, status)`;
  `attempts(status, expires_at)`;
  `attempts(status, submitted_at)`;
  `attempts(passed, submitted_at)`.
- `attempt_answers(attempt_id)`; `attempt_answers(question_id)`.

### Integrity and transactions

- Application data writes use `BEGIN IMMEDIATE`.
- Registration checks duplicate email and relies on the unique index as the
  final race guard.
- Starting an attempt checks publication, availability, question count and
  uniqueness inside a transaction; duplicate starts return the existing attempt.
- Submitting re-reads the attempt inside a transaction; double submission is
  idempotent.
- Publishing requires at least one question.
- Editing and question changes are rejected once any attempt exists or the
  examination is closed.
- Exam deletion removes its questions in the same transaction and is blocked if
  any attempt exists.
- Time values are stored in UTC; availability input and display use local time.

---

## 7. User Roles and Permissions

| Capability | Anonymous | Student | Administrator |
|---|---:|---:|---:|
| Register a student account | ✓ | — | — |
| Log in / log out | ✓ | ✓ | ✓ |
| View own dashboard | — | ✓ | ✓ |
| Browse published examinations | — | ✓ | — |
| Start / take / submit an attempt | — | ✓ (own) | — |
| View own result and history | — | ✓ (own) | — |
| View another student’s result | — | — | ✓ |
| Manage examinations | — | — | ✓ |
| Manage questions | — | — | ✓ |
| Publish / close / delete examinations | — | — | ✓ |
| View all results and export CSV | — | — | ✓ |

Additional authorization rules:

- Public registration always creates a student. The administrator account is
  seeded; there is no public administrator registration.
- An anonymous request to a protected route is redirected to `/login` with a
  safe `next` path.
- A student requesting an administrator route receives a branded 403.
- An administrator requesting a student-only page is redirected to the
  corresponding administrator page (for `/exams` and `/history`).
- An administrator cannot start or submit a student attempt (403).
- An attempt or result belonging to another student returns 404; an administrator
  may view submitted results but not attempt-taking pages.
- Every state-changing form is protected by CSRF. The autosave endpoint validates
  its own token and returns JSON errors.

---

## 8. Installation and Setup

### Prerequisites

- Windows 10 or Windows 11 with PowerShell.
- Python 3.13 installed (tested with Python 3.13.16).
- Internet access for the Bootstrap, Bootstrap Icons and Google Fonts CDN
  assets used by the templates.
- No external database server is required; SQLite is file-based.

### Clone / navigation

This task is part of the existing Auspify monorepo. **There is no separate
Task-05 Git repository and no need to run `git init`.**

If the workspace is already available:

```powershell
cd D:\Project\Auspify\Task-05-Online-Examination-System
```

If you received the Task-05 folder separately, place it inside the existing
workspace at the same path. Do not create another Git repository inside it. A
separate clone is not required because this task is part of the existing
monorepo.

### Virtual environment on Windows

If `.venv` does not already exist:

```powershell
python -m venv .venv
```

Optional activation if your PowerShell execution policy permits it:

```powershell
.\.venv\Scripts\Activate.ps1
```

The commands in this README use the interpreter path directly, so activation is
not required:

```powershell
.\.venv\Scripts\python.exe --version
```

### Dependency installation

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` contains exactly:

```text
Flask==3.1.3
pytest==9.2.0
```

Playwright is **not** installed by this command because it is only used for
optional browser QA.

### Database initialization

The application creates the SQLite schema automatically on first startup. The
default database file is:

```text
instance/online_examination.db
```

`instance/*.db` is excluded by `.gitignore`.

To load the deterministic demo data:

```powershell
.\.venv\Scripts\python.exe seed_demo.py --reset
```

- `--reset` drops and recreates the application tables, then seeds the demo
  records.
- Running `seed_demo.py` without `--reset` is idempotent: it adds only missing
  demo records and skips existing ones.
- Demo data is never inserted automatically by the web application.

Verify the setup:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

---

## 9. Running the Application

Start the Flask development server on a free port (5055 is used here because
port 5000 may already be occupied by another Auspify task):

```powershell
cd D:\Project\Auspify\Task-05-Online-Examination-System
.\.venv\Scripts\python.exe -m flask --app app run --host 127.0.0.1 --port 5055 --no-reload
```

Open:

```text
http://127.0.0.1:5055
```

Alternative entry point:

```powershell
.\.venv\Scripts\python.exe app.py
```

`app.py` uses Flask’s default port **5000**. If port 5000 is already in use
(for example, by a running Task 01–04 application), use the CLI command on port
5055 instead. You may change 5055 to any free port.

Stop the server with **Ctrl+C**.

The first run creates the schema if needed. Run `seed_demo.py --reset` before
the first demonstration if you want the seeded accounts and examinations.

This project uses Flask’s development server for local internship work. It does
not claim a production WSGI deployment, HTTPS termination, a reverse proxy or
production-level hardening.

---

## 10. Demo Accounts

The deterministic seed creates one administrator and ten students. These
credentials are also recorded in `docs/QA-REPORT.md` and are for local
demonstration only.

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@auspify.test` | `Admin@12345` |
| Student | `nimal.perera@student.test` | `Student@12345` |
| Student | `hasini.karunaratne@student.test` | `Student@12345` |
| Student | `kasun.fernando@student.test` | `Student@12345` |

All seeded student accounts use `Student@12345`.

The seed contains:

- 1 administrator and 10 students;
- 5 examinations;
- 30 multiple-choice questions (6 per examination);
- 16 historical submitted attempts, including one auto-submitted attempt.

Demo accounts are hashed in the same way as real registrations. They are not a
backdoor and are not created on application startup; they exist only after
`seed_demo.py` is run. Change or remove them before any non-demo use.

---

## 11. Running Automated Tests

```powershell
cd D:\Project\Auspify\Task-05-Online-Examination-System
.\.venv\Scripts\python.exe -m pytest -q
```

**Actual executed result: 238 passed in 50.25s.**

The final collection contains **238 tests** across 11 modules:

| Module | Tests | Focus |
|---|---:|---|
| `test_database_core.py` | 30 | Schema, constraints, transactions, scoring, locking, expiry |
| `test_auth.py` | 43 | Registration, login, session rotation, CSRF, safe redirects, roles |
| `test_infrastructure.py` | 17 | Security headers, CSRF on POST routes, branded errors, safe 500, XSS/SQLi |
| `test_exam_management.py` | 27 | Exam CRUD, scheduling, publish/close/delete, locking, visibility |
| `test_questions.py` | 24 | Question CRUD, validation, positions, answer keys, locks |
| `test_attempts.py` | 34 | Start, autosave, submit, scoring, grace, expiry, ownership, concurrency |
| `test_results.py` | 13 | Result access, review, history, statistics, pagination |
| `test_reports.py` | 16 | Filters, summaries, sorting, pagination, CSV, formula safety |
| `test_dashboards.py` | 10 | Admin/student dashboards, own statistics, empty states |
| `test_search.py` | 13 | Search fields, LIKE escaping, sorting, pagination, injection-shaped input |
| `test_seed.py` | 11 | Counts, credentials, idempotency, reset, seeded consistency |
| **Total** | **238** | |

Testing properties:

- Every test receives a fresh temporary SQLite file in pytest’s `tmp_path`.
- The real `instance/online_examination.db` is never touched.
- Login/logout rotate the CSRF token, so the test `submit` fixture reads the
  current session token at call time.
- Time-dependent tests monkeypatch `database.utc_now` through a `clock` fixture.
- A two-thread test starts the same attempt concurrently and asserts one row and
  one shared attempt ID.

The full evidence, including the actual output and per-module distribution, is in
`docs/QA-REPORT.md`.

---

## 12. Browser QA and Performance Testing

### Browser QA

`scripts/browser_qa.py` starts a temporary seeded Flask app, drives Chromium
with Playwright, checks console/page errors and page-level horizontal overflow,
and saves screenshots.

Playwright is QA-only and is not listed in `requirements.txt`. Run all three
commands below with the same Python environment, which must have Flask and
Playwright:

```powershell
# Optional QA-only dependency, in the chosen environment
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_qa.py
```

Or, if Playwright is already installed in the Task 05 virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe scripts\browser_qa.py
```

**Actual result: PASS.**

Browser QA covered:

- login and registration pages;
- administrator dashboard, examination list, examination detail, examination
  form, question bank, question form and results;
- student dashboard, available examinations, examination detail, timed attempt,
  autosave state, submission, result, answer review and history;
- CSV download (`exam_results_20261127.csv`);
- selecting answers and observing the “Saved” autosave state;
- manual submission through the confirmation modal;
- JavaScript auto-submission of a temporary expired attempt, producing the
  **Auto-submitted** result;
- an intentional student request for an administrator route, producing the
  branded 403 page;
- viewports of 1440 × 900, 820 × 1000 and 390 × 844 with no page-level
  horizontal overflow;
- no unexpected console or page errors after normal pages; the intentional 403
  navigation is the only excluded message.

Screenshots are written to `docs/screenshots/` (21 PNGs).

### Performance testing

```powershell
cd D:\Project\Auspify\Task-05-Online-Examination-System
.\.venv\Scripts\python.exe scripts\perf_check.py
```

The script creates a temporary seeded database, measures DAO operations and
authenticated Flask-test-client routes, prints query counts and prints query
plans. It never touches the instance database.

Measured on 27 November 2026 against a temporary database with 11 users, 5
examinations, 30 questions and 17 attempts (including one in-progress attempt):

**DAO timings**

| Operation | Mean | Median | p95 |
|---|---:|---:|---:|
| `list_published_exams` (10 rows) | 0.148 ms | 0.136 ms | 0.209 ms |
| `list_exams` (15 rows) | 0.150 ms | 0.140 ms | 0.198 ms |
| `list_all_attempts` (15 rows) | 0.168 ms | 0.161 ms | 0.196 ms |
| `admin_dashboard_stats` | 0.044 ms | 0.041 ms | 0.053 ms |
| `student_dashboard_stats` | 0.038 ms | 0.037 ms | 0.042 ms |
| `exam_performance` | 0.093 ms | 0.086 ms | 0.110 ms |
| `list_questions_for_attempt` | 0.066 ms | 0.044 ms | 0.148 ms |
| `get_attempt_review_rows` | 0.055 ms | 0.048 ms | 0.084 ms |
| `export_attempt_rows` | 0.160 ms | 0.125 ms | 0.317 ms |

**HTTP route timings (Flask test client)**

| Route | Mean | Median | p95 |
|---|---:|---:|---:|
| Admin dashboard `/` | 2.405 ms | 1.531 ms | 2.357 ms |
| `/admin/exams` | 1.881 ms | 1.344 ms | 1.620 ms |
| `/admin/results` | 2.553 ms | 1.927 ms | 3.235 ms |
| Student dashboard `/` | 1.722 ms | 1.322 ms | 1.842 ms |
| `/exams` | 1.352 ms | 1.131 ms | 1.599 ms |
| `/history` | 1.268 ms | 0.975 ms | 1.777 ms |
| `/attempts/<result>` | 1.194 ms | 0.892 ms | 1.164 ms |
| `/attempts/<in-progress>` | 1.392 ms | 0.926 ms | 1.687 ms |

Query counts: 2 queries for exam/result list pages, 1 aggregate query for admin
dashboard statistics and 1 joined query for attempt review rows. Query plans
showed index use for published availability, user/exam attempt lookup,
questions-by-exam ordering, expiry sweeps and recent submitted results.

These are **local development measurements**, not production benchmarks. The
project does not claim production-level performance or deployment capacity.

---

## 13. Security Measures

| Area | Implementation |
|---|---|
| Password storage | Werkzeug scrypt hashes; plaintext passwords are never stored, rendered or logged |
| Registration | Public registration always creates a student; the role field cannot be self-assigned |
| Login | Generic “Invalid email address or password.” message; dummy hash comparison for unknown emails |
| Session security | Session cleared on login, CSRF token rotated, `HttpOnly` and `SameSite=Lax` cookies |
| Authorization | `login_required`, `admin_required`, owner-or-admin result access; attempt queries combine attempt ID and user ID |
| CSRF | Manual per-session token, hidden form field, `hmac.compare_digest`; autosave validates its own token and returns JSON errors |
| Answer keys | Attempt and autosave queries never select `correct_option`; correctness is computed only at finalisation |
| Server timer | Expiry is checked on start, autosave, submit and attempt access; browser clocks are not trusted |
| SQL injection | Bound parameters everywhere; whitelisted sort keys; escaped LIKE patterns |
| XSS | Jinja autoescaping; no `|safe` on user content; tests inject script-like names, titles and prompts |
| CSV injection | Text cells beginning `=`, `+`, `-`, `@`, tab or carriage return are prefixed with `'` |
| Error handling | Branded 400/403/404/405/500 pages; 500 logs server-side without exposing tracebacks, SQL or paths |
| Response headers | `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, `Cache-Control: no-store` on authenticated HTML |
| Password rules | 8–128 characters, at least one letter and one number; confirmation must match |
| Safe redirects | Post-login `next` only allows local absolute paths; schemes, `//` and backslashes are rejected |
| Secret key | `SECRET_KEY` can be supplied via environment variable; the development fallback is documented |
| Validation | Server-side field validation; database CHECK/UNIQUE/FK constraints are the second line of defence |

The system is not presented as fully hardened production software. It does not
implement rate limiting, email verification, password reset, MFA, proctoring or
multi-node session storage; see [Known Limitations](#16-known-limitations).

---

## 14. Examination Workflow

### Administrator lifecycle

```text
draft ──publish (≥1 question; scheduled end still in future)──▶ published ──close──▶ closed
  │                                                                  │
  └── editable, deletable                                            └── immutable; no new starts
```

1. The administrator creates a draft examination with duration, pass mark and
   optional local availability window.
2. Questions are added with four distinct options, one correct answer, marks and
   a unique position.
3. Publishing requires at least one question and, when a window is set, an end
   time that has not passed.
4. Once any student starts an attempt, examination metadata and questions are
   locked. Closed examinations are permanently immutable.
5. Closing an examination prevents new starts but does not invalidate attempts
   already in progress.
6. Deleting an examination is allowed only when it has no attempts; its questions
   are deleted in the same transaction.

### Student lifecycle

1. Register or sign in as a student.
2. Browse published examinations. Availability uses the server clock.
3. Open the examination detail page, read the instructions and start the
   attempt. The server creates one attempt and sets `expires_at`.
4. Answer questions. Each selection is autosaved after a short debounce.
5. Submit before the timer ends, or let the timer submit at zero.
6. The server marks the attempt, stores the result and redirects to the result
   page.
7. Review the score, pass/fail outcome and per-question answers.
8. Return to **My Results** for history and performance statistics.

### Timing rules

- All internal timestamps are stored in UTC; administrators enter availability in
  local time and the UI displays local dates/times.
- `expires_at = started_at + duration_minutes`, clamped to the scheduled window
  end when it is earlier.
- The browser countdown is display-only; the server enforces expiry.
- A final submission within **10 seconds** after expiry is accepted.
- Beyond grace, posted answers are ignored and persisted autosaved answers are
  scored.
- A GET of the attempt page at/after expiry finalises it immediately.
- Abandoned attempts are lazily finalised after expiry plus grace when
  dashboards, histories, results or admin reports are opened.
- Auto-finalised attempts use `submission_type = 'auto'` and
  `submitted_at = expires_at`.
- A student has exactly one attempt per examination; revisiting start/attempt
  resumes the existing attempt or redirects to its result.

---

## 15. Scoring and Result Calculation

### Marking rules

- Multiple choice only: four options, exactly one correct answer.
- Each question has positive integer marks.
- Correct answer: full marks.
- Wrong answer: 0.
- Unanswered question: 0 (no attempt_answers row).
- No negative marking.
- No partial credit.
- No multiple correct answers.

### Snapshots and finalisation

When an attempt starts, the application stores:

- `total_marks` = sum of question marks;
- `total_questions` = number of questions.

At finalisation, the server compares the current question set with the snapshot.
If they differ, finalisation aborts as an integrity error; examination content is
locked after the first attempt, so this should not occur.

### Score and percentage

For each answered question:

```text
is_correct      = selected_option == correct_option
awarded_marks   = marks if is_correct else 0
```

Across the attempt:

```text
score          = sum(awarded_marks)
correct_count  = count(is_correct)
total_marks    = sum(question marks)
percentage     = one-decimal half-up rounding of (score * 100 / total_marks)
```

The percentage is displayed to one decimal place. Pass/fail does **not** use the
rounded display value; it uses exact integer arithmetic:

```text
passed = score * 100 >= pass_mark_percent * total_marks
```

### Worked example

An examination has 6 questions worth 2 marks each (12 total) and a 60% pass mark:

- 5 correct, 1 wrong → score 10/12 → displayed `83.3%`;
- pass check: `10 * 100 = 1000` and `60 * 12 = 720`, so `1000 >= 720` → passed;
- 3 correct → 6/12 → `50.0%`; `600 >= 720` is false → failed.

### Manual, grace and automatic submission

- A manual submit within the 10-second grace period applies the posted answers.
- A submit after grace ignores posted answers and scores persisted autosave
  answers.
- A server-expired attempt opened after expiry is auto-finalised from persisted
  answers.
- A double submit is idempotent and redirects to the existing result.
- The result page shows score, total marks, percentage, pass mark, pass/fail,
  correct/incorrect/unanswered counts, time taken, submission type and a full
  review.

---

## 16. Known Limitations

- **One attempt per student per examination.** There is no retake, reset or
  administrator override in this version.
- No email verification, password reset, MFA or login rate limiting.
- No proctoring, webcam, tab-switch detection or anti-collaboration controls.
- No question randomisation, negative marking, partial credit or multiple
  correct answers.
- One single-node SQLite database; no multi-node deployment or background job
  scheduler.
- Expiry finalisation is lazy on relevant pages rather than a scheduled worker.
- Optional availability input is interpreted in the server’s local timezone and
  stored as UTC; there is no per-user timezone selection.
- CDN-loaded Bootstrap, Bootstrap Icons and Google Fonts require internet access.
- CSV export is capped at 10,000 rows.
- The official Task 5/6 document conflict should still be confirmed with
  Auspify Technologies.
- The Flask development server and local SQLite database are used for internship
  demonstration; this is not a production deployment.

---

## 17. Project Documentation and Screenshots

### Documentation

| Document | Purpose |
|---|---|
| `README.md` | Project overview, installation, usage, architecture, security, scoring and limitations |
| `docs/QA-REPORT.md` | Actual test output, coverage, browser QA, measured performance, findings and sign-off |
| `docs/screenshots/` | 21 browser QA screenshots |
| `scripts/browser_qa.py` | Playwright QA and screenshot capture (QA-only) |
| `scripts/perf_check.py` | Local timings, query counts and query plans |
| `tests/` | 238 automated tests |
| `requirements.txt` | Flask and pytest pins |

### Key screenshots

**Administrator dashboard**

![Administrator dashboard](docs/screenshots/admin-dashboard.png)

**Student dashboard**

![Student dashboard](docs/screenshots/student-dashboard.png)

**Timed attempt**

![Timed attempt](docs/screenshots/attempt-desktop.png)

**Result and answer review**

![Result](docs/screenshots/result.png)

**Administrator results and CSV controls**

![Administrator results](docs/screenshots/admin-results.png)

### Screenshot inventory (21)

| File | View / purpose |
|---|---|
| `login.png` | Login page |
| `register.png` | Student registration |
| `admin-dashboard.png` | Administrator dashboard, desktop |
| `admin-dashboard-tablet.png` | Administrator dashboard, 820 × 1000 |
| `admin-dashboard-mobile.png` | Administrator dashboard, 390 × 844 |
| `admin-exams.png` | Examination management list |
| `admin-exam-detail.png` | Examination detail and lock state |
| `admin-exam-form.png` | Examination create/edit form |
| `admin-questions.png` | Question bank |
| `admin-question-form.png` | Question add/edit form |
| `admin-results.png` | Results, filters and summary |
| `student-dashboard.png` | Student dashboard |
| `student-exams.png` | Available examinations |
| `exam-detail.png` | Examination instructions |
| `attempt-desktop.png` | Timed attempt, desktop |
| `attempt-autosave.png` | Autosave “Saved” state |
| `attempt-tablet.png` | Timed attempt, tablet |
| `attempt-mobile.png` | Timed attempt, mobile |
| `result.png` | Result and full answer review |
| `student-history.png` | Student result history |
| `error-403.png` | Branded role-denied page |

The screenshots were captured by `scripts/browser_qa.py` against a temporary
seeded database during the executed browser QA run.

---

## 18. Important Note About Official Task Requirements

### Verified conflict in the official document

The official internship PDF is located outside the repository at:

```text
C:\Users\pasin\Downloads\SOFTWARE DEVELOPMENT TASK LIST.pdf
```

Pages 10–11 were inspected. They contain a genuine title/body mismatch:

| Section | Title / description | Workflow, skills and features that actually appear |
|---|---|---|
| **Task 5 (Advanced)** | **Online Examination System** — “Develop a software platform for conducting online examinations.” | Create user authentication; connect with a **product API**; display **product information**; implement **product search and filtering**; optimize UI performance. Skills include **RecyclerView**, API Integration, Dynamic Data Loading and UI Optimization. Key features: **Product Listing, Product Details, Search Products, Filter Products.** |
| **Task 6 (Advanced)** | **Task Management App** — “Build a productivity application that helps users manage tasks and deadlines efficiently.” | Create user authentication; develop **examination modules**; implement **result calculation**; generate **score reports**; test system security. Skills include Authentication Systems, Secure Software Development, Data Validation and System Integration. Key features: **User Login, Online Tests, Automated Results, Performance Reports.** |

`RecyclerView` is an Android-only UI component. The PDF’s internal metadata
identifies the source design as **“Copy of ANDROID DEV TASK LIST(NEW)”**. Tasks
1–4 are internally consistent; only the two advanced tasks have mismatched
bodies.

### Selected interpretation

This project implements the **Online Examination System**:

- Task 5’s title and description identify the Online Examination System;
- the examination workflow and features printed under Task 6 are used as the
  functional specification;
- the product-API, product-listing and RecyclerView content under Task 5 is
  treated as Android-template residue and is **not** implemented;
- the application is a Flask web application, consistent with Tasks 01–04 and
  the Auspify “Website Responsiveness” evaluation wording.

This is the **selected project interpretation**, not confirmation from Auspify
Technologies. Final confirmation from Auspify is still recommended. A suitable
clarification request would be:

> “Task 5 is titled Online Examination System, but its workflow lists a product
> API and RecyclerView. Task 6 is titled Task Management App, but its workflow
> lists examination modules, result calculation and score reports. Please confirm
> that Task 5 should be the Online Examination System and whether it should be a
> web application.”

The README documents this decision so the evaluator can see that the conflict
was not silently ignored. The project does not combine the two interpretations
by implementing an unrelated product-listing feature.

---

## Author and Acknowledgements

**Pasindu Dilshan Hettiarachchi**  
Software Development Internship · Auspify Technologies  
November 2026

Built with Flask, SQLite, Bootstrap 5, Bootstrap Icons, Inter and Plus Jakarta
Sans. QA performed with pytest and Playwright. The project follows the Auspify
conventions established across Tasks 01–04 while giving examinations a focused,
purpose-built interface.

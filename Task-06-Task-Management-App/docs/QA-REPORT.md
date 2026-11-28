# QA Report — Task 06: Task Management App

## Metadata

| Item | Value |
|---|---|
| Project | Auspify Tasks — Task Management App |
| Internship task | Task 06 (Advanced) |
| Version | 1.0 |
| QA date | 28 November 2026 |
| Status | **PASS** |
| Automated tests | **264 passed** |
| Browser QA | **PASS** |
| Screenshots | 15 PNGs in `docs/screenshots/` |
| Deployment | Local Flask development server only |

---

## 1. Executive Summary

Auspify Tasks is a private task and project manager built with Flask 3.1.3,
SQLite, Bootstrap 5.3.3 and vanilla JavaScript. It implements the Task
Management App described by Task 06's title and description. Task 06's printed
examination workflow is already delivered by Task 05 and is cross-referenced
rather than duplicated.

The QA effort covered:

- 264 automated pytest tests across authentication, tasks, projects, search,
  filters, reports, database integrity, security, seed data and infrastructure;
- a Playwright browser run at desktop, tablet and mobile widths;
- screenshot capture for 15 views;
- local DAO and HTTP performance measurements;
- manual review of the branded error pages.

All automated tests pass. Browser QA found no console errors, page errors or
horizontal overflow. The scope conflict in the official PDF is documented in the
README and in `docs/CLARIFICATION.md`.

**Overall result: PASS.**

---

## 2. Test Environment

| Component | Value |
|---|---|
| Operating system | Windows 11 Home Single Language (10.0.26200) |
| Python | 3.13.16 |
| Flask | 3.1.3 |
| pytest | 9.2.0 |
| Playwright | 1.65.2 (QA-only) |
| Browser | Chromium 1255 |
| SQLite | 3.50.4 |
| Database | Temporary SQLite file per test/browser run |
| Real instance database | `instance/task_management.db` (gitignored) |

The automated suite and browser QA use temporary databases. The real instance
database is untouched by both.

### Demo accounts used for browser QA

| Account | Email | Password |
|---|---|---|
| Demo user | `demo@auspify.test` | `Demo@12345` |
| Second demo user | `nimal@auspify.test` | `Demo@12345` |

These accounts are created only by `seed_demo.py` and are for local
demonstration.

---

## 3. Automated Test Execution

### Command

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

### Actual output

```text
264 passed in 32.32s
```

### Distribution

| File | Tests | Result | Focus |
|---|---:|---|---|
| `test_auth.py` | 41 | PASS | Registration, login, logout, sessions, CSRF, redirects |
| `test_tasks.py` | 35 | PASS | Task CRUD, lifecycle, validation, ownership |
| `test_projects.py` | 21 | PASS | Project CRUD, uniqueness, archive, delete behaviour |
| `test_search_filters.py` | 29 | PASS | Search, filters, sorting, pagination, filtered CSV |
| `test_dashboard_reports.py` | 16 | PASS | Dashboard counts, report maths, CSV |
| `test_database_core.py` | 46 | PASS | Schema, constraints, transactions, date helpers |
| `test_security.py` | 28 | PASS | CSRF, XSS, SQL injection, IDOR, headers |
| `test_seed.py` | 11 | PASS | Seed idempotency, reset, demo login, isolation |
| `test_infrastructure.py` | 37 | PASS | Error pages, static assets, pagination, helpers |
| **Total** | **264** | **PASS** | |

### Isolation and fixtures

Every test creates a fresh application and SQLite file under pytest's `tmp_path`.
The shared `conftest.py` provides:

- `app`, `client`, `app_ctx`, `db`;
- `fetchone`, `fetchall`, `page_text`;
- `csrf_token`, `submit`, `login`, `register`;
- `make_user`, `user`, `other_user`, `logged_in`;
- `make_project`, `make_task`.

The CSRF `submit` helper reads the current session token at call time because
login rotates the token. Password hashes are cached per password to keep the
suite fast while still exercising real hashing on registration and login paths.

---

## 4. Coverage Against the Official Requirements

The functional specification for the product is taken from Task 06's **title and
description**. The examination workflow printed under Task 06 was already
implemented as Task 05.

| Official item | Implementation | Evidence | Status |
|---|---|---|---|
| Task Management App | Private task, project and deadline workspace | Dashboard, tasks, projects, reports | PASS |
| "Manage tasks and deadlines efficiently" | CRUD, statuses, priorities, due dates, overdue/due-today views, reports | `test_tasks.py`, `test_dashboard_reports.py` | PASS |
| Workflow step 1: Create user authentication | Registration, login, logout, sessions, CSRF, ownership | `test_auth.py` (41), `test_security.py` (28) | PASS |
| Workflow step 2: Develop examination modules | **Cross-reference:** delivered by Task 05 | Task 05 README and tests | N/A here |
| Workflow step 3: Implement result calculation | **Cross-reference:** delivered by Task 05 | Task 05 README and tests | N/A here |
| Workflow step 4: Generate score reports | **Cross-reference:** delivered by Task 05; Task 06 delivers productivity reports | Task 05 README; `test_dashboard_reports.py` | PARTIAL / MAPPED |
| Workflow step 5: Test system security | CSRF, XSS, SQL injection, IDOR, headers, safe redirects | `test_security.py`, `test_auth.py` | PASS |
| Key feature: User Login | Full authentication flow | `test_auth.py` | PASS |
| Key feature: Online Tests | **Cross-reference:** delivered by Task 05 | Task 05 README and tests | N/A here |
| Key feature: Automated Results | **Cross-reference:** delivered by Task 05 | Task 05 README and tests | N/A here |
| Key feature: Performance Reports | Completion rate, on-time rate, average time, trends, workload, CSV | `test_dashboard_reports.py` | PASS (productivity interpretation) |
| Skill: Authentication Systems | Sessions, hashing, CSRF, authorization | `test_auth.py`, `test_security.py` | PASS |
| Skill: Secure Software Development | Ownership, validation, headers, safe errors | `test_security.py` | PASS |
| Skill: Data Validation | Pure validators, SQLite constraints, boundary tests | `test_tasks.py`, `test_projects.py`, `test_database_core.py` | PASS |
| Skill: System Integration | Flask + SQLite + templating + Chart.js + CSV | Full suite and browser QA | PASS |

### Scope decision test

The README explains the PDF mismatch and the chosen Option A scope. The
examination modules are intentionally not duplicated; they are clearly
cross-referenced to Task 05. No product-listing or RecyclerView code exists in
this project.

---

## 5. Additional Coverage

### Database and integrity

- Schema creation and idempotent `init_db`.
- Foreign-key pragma and user/project/task cascade behaviour.
- Email uniqueness case-insensitively.
- Project-name uniqueness per user case-insensitively.
- Task enum checks for priority and status.
- Title, description and project-name length checks.
- Real calendar-date validation for `due_date`.
- Completed/open `completed_at` pairing.
- Project colour format check.
- `BEGIN IMMEDIATE` transactions and rollback on exception.
- Nested-transaction rejection.
- Project deletion sets task project to `NULL`; user deletion cascades.
- Reset database order and seed reset.

### Authentication and authorization

- Registration validation and duplicate email handling.
- Password hashing and non-disclosure.
- Generic login errors for unknown email and wrong password.
- Session rotation on login, stale session clearing.
- Safe `next` redirects, including protocol-relative and backslash attacks.
- Logout POST-only and CSRF-protected.
- Cross-user task/project access returns 404 for view, edit, complete, delete,
  archive and filter operations.
- Project ownership enforced when creating or editing tasks.

### Task lifecycle

- Create, view, edit, complete, reopen and delete.
- Completion timestamp set and cleared correctly.
- Editing a completed task preserves its original completion time.
- Title trimming and whitespace collapsing.
- Description newlines preserved.
- Optional due dates.
- Invalid priority, status, due date and foreign project.
- POST-only deletion.

### Projects

- Create, edit, archive, restore and delete.
- Duplicate name handling.
- Counts and progress percentage.
- Archived projects remain visible on the projects page.
- Deleting a project unassigns tasks without deleting them.
- Same project name allowed for different users.

### Search, filters, sorting and pagination

- Title, description and project-name search.
- Literal `%` and `_` handling.
- Status, priority, project and deadline filters.
- Combined filters.
- Due-date, priority, status and title sorting.
- Undated tasks last; open tasks before completed tasks.
- Pagination pages, per-page sizes and out-of-range clamping.
- Invalid query parameters fall back safely.
- CSV export respects the active search/filter query.

### Dashboard, reports and CSV

- Due-today, overdue, in-progress and completed-this-week counts.
- Completion-rate rounding.
- Upcoming tasks exclude completed and far-future tasks.
- Overdue and due-today lists.
- On-time rate with dated completions.
- Average completion days.
- Status, priority and project breakdowns.
- Eight-week completion buckets.
- CSV headers, BOM, labels, description and formula neutralisation.
- Empty dashboard and report states.
- Chart.js canvases present on the reports page.

### Seed data

- App starts without demo data.
- Seed creates two users, four projects and thirty tasks.
- Idempotent rerun adds nothing.
- `--reset` recreates clean data.
- Demo login works.
- Demo and second user are isolated.
- All statuses and priorities present.
- Completed/open timestamp pairing.
- No role column.

### Infrastructure

- Branded 400, 404 and 405 pages; 500 handler present.
- Error pages do not expose tracebacks.
- Static CSS, JS and favicon assets.
- Expected route registration.
- Pagination builder, safe redirect helper, presentation helpers.
- Security headers.
- Session cookie configuration.

---

## 6. Browser QA

### Harness

`scripts/browser_qa.py`:

1. creates a temporary application database;
2. seeds the deterministic demo data;
3. starts a threaded WSGI server on a free local port;
4. launches Chromium through Playwright;
5. signs in as the demo user at each viewport;
6. exercises the main workflows;
7. checks console errors, page errors and horizontal overflow;
8. saves screenshots in `docs/screenshots/`.

Expected 404 console noise from the deliberately broken URL is checked on a
separate page without the error collector so it does not mask real defects.

### Pages and interactions exercised

| Area | Checks |
|---|---|
| Login | Rendered, signed in, redirected to dashboard |
| Dashboard | KPIs, completion hero, focus lists, upcoming, activity, projects |
| Task list | Search/filter panel, 24 tasks, pagination |
| Task detail | Metadata, description, status/priority/due badges |
| Task form | Create `QA browser task`, priority high, due date, submit |
| Task completion | Mark complete, success flash |
| Projects | Three seeded cards, counts and progress |
| Project form | Create `QA project` |
| Reports | Three Chart.js canvases, KPI cards, project workload |
| CSV | Download event, `.csv` filename |
| 404 | Branded error page |
| Responsive | Desktop, tablet and mobile widths |

### Responsive matrix

| Viewport | Size | Overflow | Console/page errors | Result |
|---|---|---|---|---|
| Desktop | 1440 × 900 | None | None | PASS |
| Tablet | 820 × 1000 | None | None | PASS |
| Mobile | 390 × 844 | None | None | PASS |

External CDN load warnings would be recorded separately; none blocked the run.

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

---

## 7. Performance Observations

Measured with `scripts/perf_check.py` on a temporary seeded database
(2 users, 4 projects, 30 tasks), Windows 11, Python 3.13, SQLite 3.50.4.

### DAO timings

| Operation | Mean | p95 | Queries |
|---|---:|---:|---:|
| `list_tasks` default | 0.148 ms | 0.173 ms | 2 |
| `list_tasks` search + filters | 0.148 ms | 0.178 ms | 2 |
| `list_tasks` page 2 | 0.149 ms | 0.233 ms | 2 |
| `dashboard_stats` | 0.050 ms | 0.062 ms | 1 |
| `report_stats` | 0.474 ms | 0.547 ms | 1 |
| `list_projects` | 0.059 ms | 0.074 ms | 1 |
| `upcoming_tasks` | 0.094 ms | 0.123 ms | 1 |

### HTTP route timings (Flask test client)

| Route | Mean | p95 |
|---|---:|---:|
| `GET /` | 2.224 ms | 1.964 ms |
| `GET /tasks` | 2.080 ms | 2.057 ms |
| `GET /tasks?q=task&status=todo` | 1.231 ms | 1.554 ms |
| `GET /reports` | 1.139 ms | 1.126 ms |
| `GET /reports/export.csv` | 0.993 ms | 1.071 ms |

### Query plan

For the task list access path:

```text
SEARCH tasks USING INDEX idx_tasks_user_due (user_id=?)
```

The user-scoped deadline index covers the default list ordering. These are local
development measurements, not production benchmarks. The dataset is deliberately
small; the indexes and query structure are designed to scale to a personal task
list comfortably.

---

## 8. Findings and Fixes

| # | Finding | Fix | Verification |
|---|---|---|---|
| 1 | SQLite's `GLOB` date pattern accepted impossible dates such as `2026-13-40` | Added `date(due_date) IS NOT NULL AND date(due_date) = due_date` to the CHECK constraint | `test_database_core.py` date cases pass |
| 2 | The default task list put completed past-due tasks before open work | Due-date sort now places open tasks first and completed tasks last | Existing sort tests pass; desktop screenshot confirms |
| 3 | The status doughnut looked clipped in the first screenshots | Chart.js enter animation had not finished; browser QA now waits 1.2 seconds before capture | Reports screenshots show a complete doughnut |
| 4 | The project workload table was cramped at desktop width | Made the second report row two equal columns and added a compact report-table style | Reports screenshot shows all five columns |
| 5 | The browser QA script clicked the topbar logout button instead of the form submit | Scoped the selector to `form.form-body button[type='submit']` | Browser QA passes |
| 6 | The intentional 404 produced a console resource error that failed the QA assertion | The 404 page is now checked on a separate page without the error collector | Browser QA passes |

No open defects remain for the documented scope.

---

## 9. Quality Assessment

### Strengths

- Complete, working authentication with hashed passwords and CSRF protection.
- Strict per-user ownership across every task and project operation.
- Clear task lifecycle with completion timestamps and reopen behaviour.
- Useful deadline views and productivity reporting rather than decorative charts.
- 264 tests with broad boundary and security coverage.
- Browser QA at three viewports with no overflow or runtime errors.
- Consistent Auspify shell, typography, cards, forms and responsive behaviour.
- All SQL centralised and parameterized; all validation server-authoritative.
- Documentation explains the official PDF conflict instead of hiding it.

### Residual risks

- No login rate limiting, password reset, email verification or MFA.
- Date-only deadlines and server-local timezone display.
- SQLite single-node storage and Flask development server.
- CDN dependency for Bootstrap, icons, fonts and Chart.js.
- No collaboration, sharing, tags, subtasks, recurrence or calendar view.
- The official Task 05/06 scope conflict still needs Auspify confirmation.

These are documented in the README and are consistent with the local,
internship-demonstration scope.

---

## 10. Known Limitations

- No email or push reminders; deadline views are in-app only.
- No password reset, email verification, MFA or login rate limiting.
- No per-task time-of-day deadlines or per-user timezone setting.
- No task sharing or collaboration.
- No tags, subtasks, recurring tasks, attachments or calendar view.
- Single-node SQLite; not designed for multi-node concurrent use.
- CDN-loaded front-end assets require internet access.
- Flask development server only; no HTTPS, reverse proxy or process manager.
- The official Task 05/06 document conflict should be confirmed with Auspify.

---

## 11. Artifacts

| Artifact | Location |
|---|---|
| Application | `app.py`, `database.py`, `validators.py` |
| Templates | `templates/` |
| Styles and scripts | `static/css/`, `static/js/` |
| Demo seed | `seed_demo.py` |
| Automated tests | `tests/` (264 tests) |
| Browser QA | `scripts/browser_qa.py` |
| Performance check | `scripts/perf_check.py` |
| Screenshots | `docs/screenshots/` (15 PNGs) |
| README | `README.md` |
| QA report | `docs/QA-REPORT.md` |
| Clarification draft | `docs/CLARIFICATION.md` |

---

## 12. Sign-off

| Check | Result |
|---|---|
| Automated suite | 264 / 264 passed |
| Browser QA | PASS |
| Responsive QA | PASS at 390, 820 and 1440 widths |
| Console/page errors | None |
| Horizontal overflow | None |
| Security tests | PASS |
| Database integrity tests | PASS |
| Documentation complete | Yes |

**QA verdict: PASS** for the documented Task Management App scope, with the
official Task 05/06 conflict explicitly disclosed and a clarification request
prepared.

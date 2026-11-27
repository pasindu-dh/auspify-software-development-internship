# QA Report — Task 04: Employee Management System

| Item | Value |
| --- | --- |
| Project | Auspify Employees — Employee Management System |
| Task | Task 04 — Employee Management System |
| Organisation | Auspify Technologies — Software Development Internship |
| Version tested | 1.0 |
| Test date | 27 November 2026 |
| Automated tests | **154 passed** |
| Browser QA | **18 page renders PASS**, plus delete-modal capture |
| Overall status | **PASS — ready for submission** |

---

## 1. Executive summary

The Employee Management System was implemented, seeded with deterministic demo data, exercised with a comprehensive pytest suite and tested in a real browser with Playwright Chromium.

- **154 automated tests passed** in 9.33 seconds with no failures, errors, skips or xfails.
- The seven required report types, CSV export, employee CRUD, department CRUD, search/filter/sort/pagination and CSRF protection are all covered.
- Browser QA checked **18 page renders** at desktop, tablet and mobile widths, plus a delete confirmation modal screenshot. There were **0 console errors**, **0 uncaught page errors** and **0 page-level horizontal overflow**.
- Browser interaction checks passed for search, pagination, employee registration/edit/deletion, department add/delete, report navigation, CSV download and mobile navigation.
- Real performance measurements were taken on a temporary 1,000-employee database (no instance database was touched) and are recorded in Section 7.

Several layout and validation defects found during development were fixed and rechecked (Section 8). No blocking defects remain.

---

## 2. Test environment

| Component | Version / detail |
| --- | --- |
| Operating system | Windows 11 Home Single Language 10.0.26200 |
| Python | 3.13.16 |
| Flask | 3.1.3 |
| pytest | 9.2.0 |
| SQLite | 3.50.4 |
| Browser | Chromium via Playwright 1.65.2 (headless) |
| Browser automation | Playwright 1.65.2 — QA-only, not an application dependency; removed after QA |
| Application servers used in QA | `http://127.0.0.1:5058` (demo-seeded) and `http://127.0.0.1:5059` (empty) |
| QA databases | Temporary SQLite files under a QA temp directory |
| Automated test database | A fresh temporary SQLite file per test (`tmp_path`) |
| Screenshot directory | `docs/screenshots/` |

The Playwright QA script starts the real Flask application using Werkzeug's server (`make_server`) in background threads, waits for HTTP 200, verifies the page title contains **Auspify Employees**, and shuts both servers down at the end. The instance database was not used for browser QA.

---

## 3. Automated test execution

Command:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Actual result:

```text
........................................................................ [ 46%]
........................................................................ [ 93%]
..........                                                               [100%]
154 passed in 9.33s
```

No failures, errors, xfails or skips.

### Test distribution

| Module | Collected cases | Focus |
| --- | ---: | --- |
| `tests/test_database_core.py` | 20 | Schema idempotency, PRAGMAs, department/employee DAO, generated codes, 5-digit format, non-reuse after delete, duplicate email, FK/CHECK constraints, transaction rollback, persistence, pagination, fixed query counts, indexes/query plans, seed idempotency |
| `tests/test_employees.py` | 48 | Registration incl. every required field, invalid values, date/age rules, code sequence, duplicate email, profile, edit/self-email/duplicate email, optional clearing, delete, 404/405, CSRF, XSS, list, empty states, pagination |
| `tests/test_departments.py` | 25 | Create/edit/search, uppercase code normalisation, duplicate code/name (case-insensitive), counts, deletion guard, missing ids, inline edit mode, CSRF |
| `tests/test_search.py` | 20 | Search by code/id/name/full name/email/phone (raw + digits)/department/job title, case-insensitivity, every filter, combined filters, inclusive date range, sort whitelist/direction, fallbacks, pagination limits, filter-preserving links, SQL-injection-shaped inputs |
| `tests/test_reports.py` | 21 | All seven reports, forced statuses, grouping, recent window, filters, invalid dates, summary accuracy, CSV headers/rows/filename/BOM, formula neutralisation, UI/CSV consistency |
| `tests/test_dashboard.py` | 7 | Empty state, stats, department distribution, recent hires, 30-day count, quick links |
| `tests/test_infrastructure.py` | 13 | Security headers, session cookie flags, CSRF on every POST, 404/405 precedence, branded error pages, safe 500 page, SQL-injection-shaped input, empty database pages |
| **Total** | **154** | |

### Test isolation and CSRF-aware fixtures

- Every test uses a fresh SQLite file in pytest's temporary directory; `instance/employee_management.db` is never touched.
- `conftest.py` provides `app`, `client`, `app_ctx`, `db`, `fetchone`, `fetchall`, `page_text`, department/employee factories and an `employee_row_payload` helper.
- `csrf_token` places a known token in the client's signed session.
- `submit` injects the token into ordinary POST tests.
- Dedicated security tests use raw `client.post` without a token and with a wrong token, then assert HTTP 400 and that no record was written.

---

## 4. Coverage against the official requirements

### Task workflow

| # | Requirement | Test / QA evidence | Result |
| --- | --- | --- | --- |
| 1 | Design employee management screens | Templates for dashboard, directory, profile, add, edit, departments, reports and error pages; 19 screenshots; browser render matrix | PASS |
| 2 | Implement employee registration | `test_add_employee_creates_record_and_redirects`; required-field and invalid-value tests; browser registration flow created `EMP-0061` | PASS |
| 3 | Add update and deletion modules | `test_edit_employee_updates_fields_but_not_employee_code`; `test_delete_employee_removes_record_and_flashes`; browser edit/delete flow | PASS |
| 4 | Generate employee reports | `test_all_report_types_render`; report/filter/CSV tests; browser report tab and CSV download | PASS |
| 5 | Optimize application performance | `test_list_employee_query_count_is_constant`; `test_dashboard_and_report_query_counts`; `test_indexes_and_query_plans_use_filter_indexes`; `scripts/perf_check.py` | PASS |

### Required key features

| Feature | Test evidence | Result |
| --- | --- | --- |
| Employee Records | `test_employees.py` (48 cases), plus database core CRUD/constraint tests | PASS |
| Department Management | `test_departments.py` (25 cases), including `test_delete_department_with_employees_is_blocked` | PASS |
| Search Employees | `test_search.py` (20 cases), including code/full name/email/phone/department/job title/combined filters | PASS |
| Reports Generation | `test_reports.py` (21 cases), including all seven reports and CSV | PASS |

### Cross-cutting requirements

| Area | Evidence | Result |
| --- | --- | --- |
| Server-side validation | Parametrized required/invalid field tests; browser 400 handling | PASS |
| CSRF protection | `test_missing_csrf_token_is_rejected_on_every_post_route`-style coverage; hidden token on every form; browser CRUD flow | PASS |
| SQL safety | Parameterized queries, sort whitelist, LIKE escaping; SQL-injection-shaped search/sort tests | PASS |
| XSS safety | Notes containing `<script>` rendered escaped; `test_employee_notes_are_html_escaped` | PASS |
| Duplicate prevention | Email NOCASE unique index; department code/name NOCASE unique; tests | PASS |
| Department deletion guard | Application count check + FK `RESTRICT`; test and browser disabled delete button | PASS |
| Error handling | Branded 400/404/405/500 pages; safe 500 page test | PASS |
| Empty database | Dashboard/directory/reports empty-state tests and browser screenshots | PASS |
| Seed idempotency | `test_seed_demo_data_is_idempotent`; manual second seed run skipped 60/60 employees | PASS |
| Performance | Index presence/query plans, fixed query counts, measured timings | PASS |

---

## 5. Additional coverage

Beyond the explicit checklist, the suite verifies:

- **Employee code generation**: `EMP-0001`, `EMP-0002`, non-reuse after deletion, reset to `EMP-0001`, and 5-digit formatting (`EMP-10000`).
- **Date rules**: future hire rejection, DOB after hire rejection, and 16/100/101-age boundaries.
- **Case-insensitive uniqueness**: emails, department codes and department names.
- **CSRF precedence**: unmatched routes still return 404 and GET-only routes still return 405 instead of being masked by a 400.
- **Session security flags**: `HttpOnly` and `SameSite=Lax`.
- **Query-count invariants**: employee listing uses exactly two SELECT statements; dashboard and each report use fixed query counts.
- **Index verification**: `PRAGMA index_list` and `EXPLAIN QUERY PLAN` use the expected indexes.
- **CSV safety**: formula-prefixed text (`=`, `+`, `-`, `@`, tab) and a leading `+94` phone are neutralised with an apostrophe.
- **Report consistency**: UI row counts, summaries and CSV row counts agree.
- **Seed idempotency**: second run adds zero departments/employees and skips all 60.
- **Database persistence** across separate application instances.
- **Directory traversal-shaped search strings** are treated as data, not SQL.
- **Empty database pages** at `/`, `/employees`, `/departments`, `/employees/add` and multiple reports.

---

## 6. Browser QA

### 6.1 Page render matrix

Performed against the demo-seeded application (60 employees, 6 departments) and a separate empty database. The page title was verified for each render.

| Viewport | Pages checked | Page overflow | Console errors | Page errors | Result |
| --- | --- | --- | --- | --- | --- |
| 1440 × 900 | Dashboard, Employees, Add Employee, Employee Detail, Edit Employee, Departments, Reports (complete), Recently Joined report, Department-wise report (+ delete-modal capture) | 0 px | 0 | 0 | PASS |
| 820 × 1000 | Dashboard, Employees, Reports | 0 px | 0 | 0 | PASS |
| 390 × 844 | Dashboard, Employees, Add Employee, Reports | 0 px | 0 | 0 | PASS |
| 1440 × 900 (empty DB) | Dashboard empty state, Employees empty state | 0 px | 0 | 0 | PASS |

**18 page renders** were checked in total; the delete confirmation modal was captured separately (19 screenshot files).

At 1440px, explicit assertions also verified that:

- the employee table does not need internal horizontal scrolling and the row action buttons are fully visible;
- the department table does not need internal scrolling and its edit/lock actions are fully visible;
- the employee-level report table fits inside the card without clipping.

At 820px and 390px, wide tables scroll **inside** `.table-responsive` and the swipe hint is shown; the page itself never overflows.

### 6.2 Interaction checks

| Check | Observed result | Result |
| --- | --- | --- |
| Search | Query `Engineering` submitted; page URL updated; matching rows shown | PASS |
| Pagination | Clicked page 2; range changed to “Showing 16–30 of 60 employees” | PASS |
| Employee registration | Filled the real form and submitted with CSRF; created `EMP-0061`; detail page rendered | PASS |
| Employee edit | Changed the new employee’s job title; detail page reflected the update | PASS |
| Employee deletion | Opened delete modal, confirmed; flash shown; searching the deleted email returned the no-match state | PASS |
| Department add | Added `QAT` / “QA Test Department” through the form | PASS |
| Department delete | Deleted the empty QA department through the confirmation modal; success flash shown | PASS |
| Delete confirmation modal | Target name and meta rendered; Cancel/Delete controls visible; modal fully opaque after animation | PASS |
| Report navigation | Seven tabs; “By department” tab selected and report title updated | PASS |
| CSV download | Real download; UTF-8 BOM, header row and 60 employee rows verified | PASS |
| Mobile sidebar | Opened with hamburger, closed with Escape | PASS |
| Empty database | Dashboard and directory empty states rendered without errors | PASS |

### 6.3 Responsive testing

| Area | 1440px | 820px | 390px |
| --- | --- | --- | --- |
| Page-level horizontal overflow | 0 | 0 | 0 |
| Sidebar | Fixed navy sidebar | Off-canvas with hamburger | Off-canvas with hamburger |
| Employee table | Fits; actions visible | Horizontal scroll inside card + hint | Horizontal scroll inside card + hint |
| Department table | Fits; actions visible | Stacks into one column; table fits | Horizontal scroll inside card + hint |
| Report table | Fits; header/actions readable | Horizontal scroll + hint | Horizontal scroll + hint |
| Filter forms | Multi-column | Two-column/stacked | Single-column/stacked |
| Summary tiles | Single row | Wrap | Stacked |
| Forms | Two-column fields | Two-column/stacked | Single-column, full-width buttons |
| Dashboard cards | Three-column stat grid | Two-column stat grid | Single column |

### 6.4 Browser console / errors

- Final run: **0 console errors**, **0 uncaught page errors**, **0 page-level overflow**.
- One intermediate run observed a transient external `net::ERR_CONNECTION_RESET` while loading a CDN resource. It did not reproduce on the clean rerun, and no application request or JavaScript error was involved. It is recorded here for transparency as an environmental network event, not an application defect.

### 6.5 Screenshot inventory

All files are in `docs/screenshots/`:

| File | Viewport / purpose |
| --- | --- |
| `dashboard.png` | 1440 desktop dashboard |
| `employees.png` | 1440 directory, filters, actions |
| `add-employee.png` | 1440 registration form |
| `employee-detail.png` | 1440 profile |
| `edit-employee.png` | 1440 edit form |
| `departments.png` | 1440 inline department management |
| `reports.png` | 1440 complete employee report (60 rows) |
| `reports-recent.png` | 1440 recently joined report (8 rows) |
| `reports-department.png` | 1440 department-wise report |
| `delete-confirmation.png` | 1440 delete modal |
| `dashboard-tablet.png` | 820 tablet dashboard |
| `employees-tablet.png` | 820 tablet directory with swipe hint |
| `reports-tablet.png` | 820 tablet report with swipe hint |
| `dashboard-mobile.png` | 390 mobile dashboard |
| `employees-mobile.png` | 390 mobile directory |
| `add-employee-mobile.png` | 390 mobile registration |
| `reports-mobile.png` | 390 mobile report |
| `dashboard-empty.png` | 1440 empty dashboard |
| `employees-empty.png` | 1440 empty directory |

---

## 7. Performance observations

Measured with `scripts/perf_check.py` on 27 November 2026. The script creates a **temporary** database, inserts 1,000 employees through the application DAO, measures repeated calls, prints `EXPLAIN QUERY PLAN` details and never touches `instance/employee_management.db`.

Environment: Windows 11, Python 3.13.16, Flask 3.1.3, SQLite 3.50.4.

### Measured timings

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

Insertion of 1,000 employees through the DAO took **4.13 seconds**.

### Query plans

| Query | Plan |
| --- | --- |
| Status filter | `SEARCH employees USING INDEX idx_employees_status (employment_status=?)` |
| Department filter | `SEARCH employees USING INDEX idx_employees_department (department_id=?)` |
| Type filter | `SEARCH employees USING INDEX idx_employees_type (employment_type=?)` |
| Hire date range | `SEARCH employees USING INDEX idx_employees_hire_date (hire_date>? AND hire_date<?)` |
| Default name sort | `SCAN employees USING INDEX idx_employees_name` |

### Interpretation and limits

- Indexed filters and dashboard queries are sub-millisecond to low-millisecond on 1,000 rows.
- The intentionally unfiltered employee report loads all 1,000 rows in about 42 ms mean; this is acceptable for the internship data size and is required for complete CSV export.
- Leading-wildcard searches (`%term%`) still scan; this is a documented SQLite limitation.
- Timings are machine- and load-dependent; the values above are actual measurements, not targets.
- Query-count tests prove no N+1 growth: employee listing performs one `COUNT(*)` and one page `SELECT`; dashboard calls use 3 queries; each report uses 1 query and derives its summary from the returned rows.

---

## 8. Findings and fixes during development and QA

| # | Finding | Root cause | Resolution | Recheck |
| ---: | --- | --- | --- | --- |
| 1 | Future DOB displayed “Date of birth must be before the hire date” instead of the future-date message | Cross-date/age validation overwrote an already-invalid DOB | Skip cross-field date checks when either date field already has an error | PASS — parametrized validation tests |
| 2 | Employee table row actions were clipped at 1440px | Eight wide columns plus long emails exceeded the card; the table scrolled internally | Merged employment type into the Job Title cell, tightened widths, ellipsised secondary contact text, and added a browser assertion for row actions | PASS — recaptured screenshot; explicit 1440px action-visibility assertion |
| 3 | Department table Actions column was clipped at 1440px | Auto table layout let long descriptions expand the table beyond the card | Fixed-layout table with percentage columns and two-line description clamp; added a browser assertion | PASS — recaptured screenshot; explicit assertion |
| 4 | Employee report table needed 1222px inside a 1110px card | Nine report columns with default table layout and padding | Fixed percentage columns, reduced report padding, allowed text wrapping, kept badges/dates nowrap; added a browser assertion | PASS — 1440px no-scroll assertion; readable recent-hires report screenshot |
| 5 | Delete modal screenshot was captured mid-fade and looked transparent | Playwright captured immediately after `.show` while the Bootstrap fade animation was still running | Added a 400 ms wait after the modal opens before capture | PASS — modal screenshot fully opaque |
| 6 | One intermediate browser run reported `net::ERR_CONNECTION_RESET` | External CDN request failed transiently; no app request failed | Clean rerun produced 0 console errors; recorded as environmental | PASS — final 0/0/0 |
| 7 | Report cells became truncated during an intermediate fixed-layout fix | `white-space: nowrap` + ellipsis removed readable data | Allowed report text to wrap, retained nowrap for dates/badges/codes, kept title attributes | PASS — report screenshots and CSV checks |

No blocking functional defects remain after the final suite and browser run.

---

## 9. Quality assessment

| Area | Assessment |
| --- | --- |
| Data integrity | Foreign keys, CHECK constraints, unique indexes, transactions and deletion guard |
| Validation | Server-side rules for every field; errors preserve values; DB constraints as a second layer |
| Security | CSRF on every POST, parameterized SQL, Jinja escaping, POST-only deletes, safe error pages, security headers, CSV formula neutralisation |
| Performance | Indexed filters, pagination, JOINs, fixed query counts, measured query plans/timings |
| Employee UX | Clear forms, status/type pills, filter panel, pagination, empty states, profile page, confirmation modal |
| Responsive UI | No page overflow at 1440/820/390; tables scroll internally with hints; off-canvas navigation |
| Automated testing | 154 cases across seven modules; CSRF-aware fixtures; direct DB assertions |
| Documentation | README, architecture/schema/routes/validation/performance sections, QA report and 19 screenshots |

---

## 10. Known limitations

- No authentication or role-based access control; not required by the official task.
- SQLite and the Flask development server are used; this is a single-node internship deployment.
- Reports load all matching rows to make CSV complete; very large reports would need pagination/virtualisation.
- Leading-wildcard search cannot use a B-tree index.
- No payroll, attendance, leave, recruitment, salary or performance-review modules.
- No soft-delete/audit trail; employee deletion is permanent after confirmation.
- CSRF token is per-session and is not rotated because there is no login/logout flow.
- Pinned CDN assets require network access for full styling.
- CSV is the only export format.
- `seed_demo.py --reset` is destructive and intended only for local development.

---

## 11. Artifacts

| Artifact | Location |
| --- | --- |
| Application source | `app.py`, `database.py`, `validators.py` |
| Demo seed | `seed_demo.py` |
| Automated tests | `tests/` (7 modules + `conftest.py`) |
| Browser QA script | `scripts/browser_qa.py` |
| Performance script | `scripts/perf_check.py` |
| Screenshots | `docs/screenshots/` (19 PNGs) |
| README | `README.md` |
| QA report | `docs/QA-REPORT.md` |
| Requirements | `requirements.txt` |
| Ignore rules | `.gitignore` |

---

## 12. Sign-off

All official Task 04 requirements were implemented and exercised.

- Automated suite: **154/154 passed** in 9.33 seconds.
- Browser QA: **18 page renders passed** at 1440×900, 820×1000 and 390×844; 0 console errors, 0 page errors, 0 page-level horizontal overflow.
- Interactive browser flows for employee registration/edit/delete, department add/delete, search, pagination, report navigation, CSV export, delete confirmation and mobile navigation all passed.
- Performance was measured on a temporary 1,000-employee database; query plans use the intended indexes.
- No previous task was modified, and no Git commit or push was performed.

**Result: PASS — ready for submission to Auspify Technologies.**

Tested by: Claude Code (implementation and QA assistant)  
Reviewed for submission by: Pasindu Dilshan Hettiarachchi  
Date: 27 November 2026

# QA Report — Task 05: Online Examination System

## Metadata

| Field | Value |
|---|---|
| Project | Auspify Exams — Online Examination System |
| Task | Task 05 (Advanced) |
| Organisation | Auspify Technologies |
| Tested version | Task 05 final candidate |
| Test date | 27 November 2026 |
| Automated tests | **238 passed** |
| Browser QA | **PASS** |
| Overall status | **PASS — ready for owner review and submission** |

> **Scope note:** The official PDF has a verified title/body mismatch between
> Task 5 and Task 6. This project implements Task 5 as the Online Examination
> System and uses the examination workflow printed under Task 6 as its
> functional specification. The decision is documented in the README. Auspify
> confirmation is still recommended.

---

## 1. Executive Summary

Auspify Exams is a Flask/SQLite online examination system with student
registration and login, administrator examination/question management, timed
attempts with autosave, server-authoritative expiry, automatic marking, answer
review, histories, dashboards, filtered cohort reporting and CSV export.

The final automated suite contains **238 tests**, all passing. Browser QA
covered both roles, 21 screenshots, three responsive viewports, answer
autosave, manual submission, JavaScript auto-submission, CSV download and an
intentional 403. Measured local DAO operations completed in 0.04–0.17 ms mean,
and authenticated HTML pages in 0.9–2.6 ms median via the Flask test client.

No critical defects remain in the tested scope. Known limitations are listed in
section 10.

---

## 2. Test Environment

| Component | Version |
|---|---|
| Operating system | Windows 11 Home Single Language (10.0.26200) |
| Python | 3.13.16 |
| Flask | 3.1.3 |
| Werkzeug | 3.1.9 |
| pytest | 9.2.0 (Task 05 virtual environment) |
| SQLite | 3.50.4 |
| Browser QA | Playwright 1.64.1, Chromium installed revision 1255 |
| Shell | PowerShell / Git Bash |
| Database isolation | Fresh temporary SQLite file per test |

The automated tests were executed inside the Task 05 `.venv` created from
`requirements.txt`. Playwright is a QA-only dependency and is not listed in
`requirements.txt`.

### Demo accounts used for QA

These are the deterministic accounts produced by `seed_demo.py` and used in
browser QA. They are local demonstration credentials only.

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@auspify.test` | `Admin@12345` |
| Student | `nimal.perera@student.test` | `Student@12345` |
| Student | `hasini.karunaratne@student.test` | `Student@12345` |
| Student | `kasun.fernando@student.test` | `Student@12345` |

---

## 3. Automated Test Execution

### Command

```powershell
cd D:\Project\Auspify\Task-05-Online-Examination-System
.\.venv\Scripts\python.exe -m pytest -q
```

### Actual output

```text
........................................................................ [ 30%]
........................................................................ [ 60%]
........................................................................ [ 90%]
......................                                                   [100%]
238 passed in 50.25s
```

### Distribution

| Module | Collected tests | Focus |
|---|---:|---|
| `test_database_core.py` | 30 | Schema, constraints, transactions, scoring, locking, expiry |
| `test_auth.py` | 43 | Registration, login, session rotation, CSRF, safe redirects, roles |
| `test_infrastructure.py` | 17 | Headers, CSRF on every POST, branded errors, safe 500, XSS/SQLi |
| `test_exam_management.py` | 27 | Exam CRUD, scheduling, publish/close/delete, locks, visibility |
| `test_questions.py` | 24 | Question CRUD, validation, positions, answer keys, locks |
| `test_attempts.py` | 34 | Start, autosave, submit, scoring, grace, expiry, ownership, concurrency |
| `test_results.py` | 13 | Result access, review, history, statistics, pagination |
| `test_reports.py` | 16 | Filters, summaries, sorting, pagination, CSV, formula safety |
| `test_dashboards.py` | 10 | Admin/student dashboards, own statistics, empty states |
| `test_search.py` | 13 | Search fields, LIKE escaping, sorting, pagination, injection-shaped input |
| `test_seed.py` | 11 | Counts, credentials, idempotency, reset, seeded consistency |
| **Total** | **238** | |

### Isolation and fixtures

- Each test receives a new temporary SQLite file in pytest’s `tmp_path`.
- The real `instance/online_examination.db` is never touched.
- A dynamic `submit` fixture reads the current session CSRF token, because
  login/logout rotate it.
- A `clock` fixture monkeypatches `database.utc_now` so expiry/grace tests are
  deterministic without `freezegun`.
- A two-thread test starts the same attempt simultaneously and asserts exactly
  one row and one shared attempt ID. It was repeated three times successfully.

---

## 4. Coverage Against the Official Requirements

The functional specification is taken from the examination workflow printed
under Task 6, applied to Task 5’s title/description.

| Requirement | Evidence | Status |
|---|---|---|
| Create user authentication | `test_auth.py` (43 tests): registration, scrypt hashes, login/logout, generic errors, session clearing/rotation, safe redirects, CSRF | PASS |
| Develop examination modules | `test_exam_management.py`, `test_questions.py`, `test_attempts.py`: admin lifecycle, question bank, student attempts | PASS |
| Implement result calculation | `test_attempts.py`, `test_database_core.py`: server-side scoring, exact pass boundary, rounding, unanswered handling | PASS |
| Generate score reports | `test_results.py`, `test_reports.py`: result/review, history, dashboards, admin filters, CSV | PASS |
| Test system security | `test_infrastructure.py`, `test_auth.py`, `test_attempts.py`: CSRF, authorization, answer-key protection, XSS/SQLi, safe errors | PASS |
| User Login | Registration/login/logout and role-aware routing | PASS |
| Online Tests | Timed MCQ attempts, autosave, manual/auto submission | PASS |
| Automated Results | Automatic marking, score, percentage, pass/fail | PASS |
| Performance Reports | Student history/statistics, admin results, per-exam performance, CSV | PASS |

### Scope decision test

The README explicitly explains the PDF mismatch and the chosen Option A scope.
The product API and RecyclerView features are intentionally not implemented;
no unrelated product-listing code exists.

---

## 5. Additional Coverage

### Database and integrity

- Schema creation and idempotent `init_db`.
- Foreign-key pragma, busy timeout and request-scoped connections.
- Email uniqueness (case-insensitive), role checks, schedule checks, status
  timestamp consistency.
- Question option distinctness, correct-option domain, marks/position ranges,
  unique positions.
- One attempt per student/exam; attempt state/score constraints.
- `BEGIN IMMEDIATE` transactions and rollback on exceptions.
- RESTRICT/CASCADE behaviour for exam, question and answer history.
- `reset_database` order and seed reset.

### Authentication and authorization

- Public registration always creates students; submitted role is ignored.
- Duplicate email detection, password boundaries, confirmation matching.
- Real password hashing (not plaintext), login success/failure, generic unknown
  email vs wrong password behaviour.
- Session clearing and CSRF rotation at login; logout clears the session.
- Safe/unsafe `next` values, including `//`, absolute URLs and backslashes.
- Anonymous redirects, role 403s, deleted-user session invalidation.
- Owner-only attempt/result access; foreign student gets 404; admin may review
  results but cannot take exams.
- All state-changing routes reject missing/wrong CSRF; autosave returns JSON
  errors.

### Examination rules

- Draft/closed/upcoming/ended exams cannot be started.
- Duration is clamped to a shorter availability window.
- One attempt; duplicate start is idempotent.
- Autosave stores selections with no correctness; invalid option letters are
  rejected; unknown question IDs are ignored.
- Submission within grace applies posted answers; beyond grace scores persisted
  answers only.
- GET after expiry finalises the attempt.
- Closing an exam does not cancel an active attempt.
- Double submission is idempotent.
- Content/edit locking after any attempt; last published question protection.
- Exact pass arithmetic and decimal half-up display.

### Reporting, CSV, search and seed

- Admin result filters by text, exam, outcome, status, submission type and local
  date range; sorting and pagination.
- CSV headers, UTF-8 BOM, fixed filename, filtered rows, formula-injection
  neutralisation, and UI/CSV consistency.
- Student history is owner-only and excludes in-progress attempts.
- Search by exam title/description, student name/email and exam; LIKE wildcard
  escaping; sort whitelist; pagination clamp; injection-shaped input.
- Seed counts, idempotency, reset, credentials, auto submission, scores and
  attempt windows.

### Concurrency

- Two threads starting the same student/exam attempt produce exactly one row
  and share the same attempt ID.
- SQLite’s unique index and `BEGIN IMMEDIATE` provide the final guard.

---

## 6. Browser QA

### Harness

`scripts/browser_qa.py` starts a temporary demo-seeded app with
`werkzeug.serving.make_server`, drives Chromium with Playwright, and checks
console/page errors and horizontal overflow.

Actual result:

```text
CSV download: exam_results_20261127.csv
Auto-submit attempt: 18
Browser QA: PASS
Screenshots written to .../docs/screenshots
```

### Pages exercised

| Area | Pages |
|---|---|
| Public | Login, registration |
| Administrator | Dashboard, exam list, exam detail, exam edit form, question bank, question form, results |
| Student | Dashboard, available exams, exam detail, attempt, autosave state, result, history |
| Error | Branded 403 for a student visiting an admin route |

### Interactions

- Real form login for administrator and student.
- Search/filter controls rendered; CSV download via Playwright’s download API.
- Selecting all correct answers triggered the autosave “Saved” state.
- Submission through the confirmation modal produced the result page.
- A JavaScript countdown auto-submitted a temporary server-expired attempt; the
  result displayed **Auto-submitted**.
- Student received the branded 403 page for `/admin/exams`.

### Responsive matrix

| Viewport | Checks |
|---|---|
| 1440 × 900 | Admin pages, student pages, attempt, result, history |
| 820 × 1000 | Admin dashboard, attempt |
| 390 × 844 | Admin dashboard, attempt |

No page-level horizontal overflow was detected in the exercised pages. Tables
scroll within their responsive wrappers. The browser QA reported no unexpected
console or page errors; the only excluded message is the intentional 403 used
to verify role denial.

### Screenshot inventory (21)

`login.png`, `register.png`, `admin-dashboard.png`,
`admin-dashboard-tablet.png`, `admin-dashboard-mobile.png`,
`admin-exams.png`, `admin-exam-detail.png`, `admin-exam-form.png`,
`admin-questions.png`, `admin-question-form.png`, `admin-results.png`,
`student-dashboard.png`, `student-exams.png`, `exam-detail.png`,
`attempt-desktop.png`, `attempt-autosave.png`, `attempt-tablet.png`,
`attempt-mobile.png`, `result.png`, `student-history.png`, `error-403.png`.

---

## 7. Performance Observations

Measured with `scripts/perf_check.py` on 27 November 2026 against a temporary
seeded database (11 users, 5 exams, 30 questions, 17 attempts including one
in-progress). These are local development measurements, not production
guarantees.

### DAO timings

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

### HTTP route timings (Flask test client)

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

### Query counts and plans

- Exam lists and admin result lists: **2 queries** (count + page).
- Admin dashboard statistics: **1 aggregate query**.
- Attempt review rows: **1 joined query**.
- `EXPLAIN QUERY PLAN` showed index use for:
  - published availability (`idx_exams_status_window`),
  - attempt user/exam lookup (`idx_attempts_user_exam_unique`),
  - questions by exam (`idx_questions_exam_position`),
  - expiry sweep (`idx_attempts_status_expiry`, covering),
  - recent submitted results (`idx_attempts_status_submitted`).

The application avoids per-row loops for attempt questions/review, paginates
list pages, and does not poll from the browser.

---

## 8. Findings and Fixes

| # | Finding | Root cause | Resolution | Recheck |
|---:|---|---|---|---|
| 1 | Official PDF Task 5 body describes an Android product app | PDF repurposed from an Android task list; Task 5/6 bodies mismatched | Implemented the exam system per Task 5 title/description and Task 6 exam body; documented the conflict and recommended Auspify confirmation | README section 3; user confirmed Option A |
| 2 | “Examination started” flash leaked onto the result page | The focused attempt shell did not render flash messages, so the start flash stayed queued until the result page | Added flash rendering to `exam_base.html` | Browser QA result shows only the submission flash |
| 3 | Autosave displayed UTC instead of local time | Server returned the raw UTC `saved_at` string | Converted to local time before returning JSON | Browser QA shows “Saved at 20:37” |
| 4 | Admin dashboard “Recent submissions” exam titles were clipped | Compact table still had a 580px minimum width inside a narrower card | Removed the separate score column (score shown under the exam) and allowed this table to shrink/wrap | Screenshot `admin-dashboard.png` |
| 5 | Admin dashboard “Average score” stat was clipped | Six-card row used the full stat font size | Added `compact-stats` class with a smaller value font | Screenshot |
| 6 | Admin results “Highest” stat was clipped | Same six-card width pressure | Added `results-stat-card` class with a smaller value font | Screenshot `admin-results.png` |
| 7 | Exams with zero submitted attempts showed red `0.0%` | Template treated zero submissions as a failed pass rate | Show `—` / “No attempts” when `submitted_count == 0` | Dashboard/results screenshots |
| 8 | CSV export ignored the selected sort order | `export_attempt_rows` always ordered by recent submission | Applied the same sort whitelist/order as the results page | `test_sort_by_score_descending` + report tests |
| 9 | Invalid date-filter flash was not visible | `admin_results` rendered the template before calling `flash` | Moved `flash` before rendering | `test_invalid_date_filters_return_400` |
| 10 | Admin/student filter selects stacked vertically | Bootstrap selects defaulted to 100% width inside the flex filter actions | Added auto width/min-width rules for filter selects | Screenshots `admin-exams.png`, `student-exams.png` |
| 11 | Browser QA counted the intentional 403 as a console error | Assertion ran after the intentional 403 navigation | Assert normal pages before the 403 check | Browser QA PASS |
| 12 | Playwright Python package expected Chromium revision 1248 while revision 1255 was installed | Local Playwright cache/package revision mismatch | Browser QA selects an installed Chromium executable automatically | Browser QA PASS |
| 13 | No threaded concurrency test initially | The plan targeted concurrency but the first suite covered only sequential duplicates | Added a two-thread start test; exactly one attempt and one shared ID | 3 repeat runs + final 238-test suite |

No test was skipped or failed in the final run. No performance number in this
report is invented; all timings come from `scripts/perf_check.py`.

---

## 9. Quality Assessment

### Strengths

- Clear separation: routes, pure validation, persistence, templates.
- Server-authoritative examination rules; JavaScript is an enhancement, not the
  security boundary.
- Answer keys are absent from attempt pages and autosave JSON.
- Strong authorization boundaries for attempts, results, admin routes and CSV.
- Transactional writes with `BEGIN IMMEDIATE`, unique constraints and domain
  error mapping.
- Content locking preserves reproducible historical scores.
- 238 automated tests, including a real two-thread start race.
- Browser QA covers both roles, autosave, manual/auto submission, CSV and
  responsive layouts.
- Documentation records the official requirement conflict transparently.

### Residual risk

The app is a local SQLite web application. It does not attempt to prevent a
determined student from using another device, switching tabs, or collaborating
outside the browser. It also has no rate limiting, email verification, password
reset or proctoring. These are explicit limitations rather than hidden gaps.

---

## 10. Known Limitations

- One attempt per student/exam; no retake/reset/admin override.
- No email verification, password reset, MFA or login rate limiting.
- No proctoring, webcam, tab-switch detection or anti-collaboration controls.
- No question randomisation, negative marking, partial credit or multiple
  correct answers.
- Exam availability is optional; when set, it uses server-local input converted
  to UTC. There is no per-user timezone selection.
- SQLite and the Flask development server are single-node.
- Expiry finalisation is lazy on relevant pages; there is no background worker.
- CDN assets require network access.
- CSV export is capped at 10,000 rows.
- The official Task 5/6 PDF conflict should still be confirmed by Auspify.

---

## 11. Artifacts

| Artifact | Path |
|---|---|
| Application | `app.py`, `database.py`, `validators.py`, `seed_demo.py` |
| Templates | `templates/` |
| Static assets | `static/` |
| Automated tests | `tests/` (11 modules, 238 tests) |
| Test dependency file | `requirements.txt` |
| Browser QA script | `scripts/browser_qa.py` |
| Performance script | `scripts/perf_check.py` |
| Screenshots | `docs/screenshots/` (21 PNGs) |
| README | `README.md` |
| QA report | `docs/QA-REPORT.md` |
| Instance database | `instance/online_examination.db` (Git-ignored) |

---

## 12. Sign-off

| Field | Value |
|---|---|
| Prepared by | Claude Code (AI development assistant) |
| Project owner | Pasindu Dilshan Hettiarachchi |
| Organisation | Auspify Technologies |
| Date | 27 November 2026 |
| Automated tests | **238 passed** |
| Browser QA | **PASS** |
| Measured performance | Recorded in section 7 |
| Overall result | **PASS — ready for owner review and submission** |

**Owner review note:** The implementation follows the approved Option A scope
(Online Examination System, Flask). The README records the official Task 5/6
conflict. Auspify confirmation of that interpretation is still recommended
before final submission.

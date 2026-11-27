# Final Quality Assurance Report

**Project:** EduManage — Student Management System  
**Task:** Auspify Technologies — Software Development Internship, Task 01  
**QA date:** 27 November 2026  
**Status:** **PASS — ready for submission after the fixes listed in section 12**

---

## 1. Executive Summary

A complete quality-assurance pass was performed after development and the intern's manual testing. It combined the permanent automated suite, exploratory validation matrices, live HTTP checks, a database-integrity audit, a route and link review, and a scripted real-browser workflow across eight viewport widths.

| QA area | Checks | Result |
|---|---:|---|
| Automated test suite | 19 | **19 passed, 0 failed** |
| Email, duplicate-email and phone validation matrix | 42 | **42 passed, 0 failed** |
| Route and HTTP status review | 13 | **13 passed, 0 failed** |
| Internal link crawl | 12 unique URLs | **12 passed, 0 failed** |
| Browser workflow, controls and responsive checks | 44 | **44 passed, 0 failed** |
| SQLite integrity audit | Full database | **Integrity check `ok`** |
| Broken links | 12 internal links | **None** |
| Console / network errors during browser QA | All exercised pages | **None** |

Two real defects were found and fixed:

1. The email validator accepted some malformed addresses (consecutive dots, leading/trailing dots, and invalid domain-label hyphens).
2. Direct `GET` requests to a POST-only delete route returned Flask's bare, unstyled 405 page.

The automated suite was expanded from 18 to 19 tests to cover the corrected email behavior, and a branded 405 page was added. All checks passed after the fixes. Existing student data was preserved throughout.

---

## 2. Environment and Test Data

| Component | Version / details |
|---|---|
| Operating system | Windows 11 Home Single Language, build 10.0.26200 |
| Python | 3.13.16 (isolated `.venv`) |
| Flask | 3.1.3 |
| Werkzeug | 3.1.9 |
| Jinja2 | 3.1.6 |
| SQLite | 3.50.4 |
| Frontend | Bootstrap 5.3.3, Bootstrap Icons 1.11.3, Google Fonts |
| Browser automation | Headless Google Chrome 158.0.8127.37 via DevTools Protocol |
| Application server | Flask development server on `http://127.0.0.1:5000` |
| Database | `instance/student_management.db` |

**Test data:** the database contained 6 records created during the intern's manual testing. Browser QA created one temporary record (`QA Browser Student`, generated code `STU-0009`), exercised the complete workflow on it, and deleted it. The original 6 records were verified unchanged afterwards.

Automated tests use a temporary SQLite database per test and never touch the real database.

---

## 3. Automated Test Suite

### Command

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

### Final result

```text
Ran 19 tests in 0.541s

OK
```

**19 / 19 passed. Exit code 0.**

### Required-scenario coverage

| # | Required scenario | Test | Result |
|---|---|---|---|
| 1 | Add a new student successfully | `test_add_student_successfully` | PASS |
| 2 | View all registered students | `test_view_all_and_search_by_every_supported_field` | PASS |
| 3 | Search for a student | `test_view_all_and_search_by_every_supported_field` | PASS |
| 4 | Update an existing student | `test_edit_form_is_prefilled_and_updates_record` | PASS |
| 5 | Delete a student | `test_delete_student` | PASS |
| 6 | Prevent duplicate email addresses | `test_duplicate_email_is_rejected_case_insensitively`, `test_edit_rejects_email_already_used_by_another_student` | PASS |
| 7 | Reject invalid email addresses | `test_invalid_email_is_rejected` | PASS |
| 8 | Validate required fields | `test_required_fields_are_validated` | PASS |
| 9 | Handle non-existing student IDs | `test_non_existing_student_ids_return_404` | PASS |
| 10 | Records remain available after restart | `test_records_persist_across_application_restart` | PASS |

### Additional automatic coverage

- Database and schema auto-initialisation.
- Dashboard empty state, totals and recent records.
- Invalid phone number and future date of birth.
- Preservation of entered values after validation errors.
- Search by ID, name, email and course; no-results state.
- SQL-injection-shaped search input.
- Duplicate email on update, excluding the record itself.
- XSS protection via HTML escaping.
- Styled 404 pages and styled 405 responses.
- Malformed-email edge cases and common valid email formats.

**Failures in this suite: none** (final run).

---

## 4. Duplicate Email Prevention

Verified through the Flask test client against an isolated database and against the live application.

| Case | Submitted value | Expected | Actual | Result |
|---|---|---|---|---|
| Exact duplicate | `qa.valid1@example.com` | 400 + inline error | 400 + “already exists” | PASS |
| Uppercase duplicate | `QA.VALID1@EXAMPLE.COM` | 400 | 400 | PASS |
| Surrounding whitespace | `  qa.valid1@example.com  ` | 400 after trimming | 400 | PASS |
| Mixed case + whitespace | ` Qa.Valid1@Example.Com ` | 400 | 400 | PASS |
| Duplicate on update | Change student 2 to student 1's email | 400, record unchanged | 400, unchanged | PASS |
| Record count after duplicate attempts | — | Unchanged | 5 before, 5 after | PASS |

Storage was also checked: all emails are stored lowercase, and the database contains no case-insensitive duplicate emails (6 records, 6 distinct lowercase emails).

**Failures: none.** The initial exploratory QA script reported one false failure because it attempted the "exact duplicate" check before inserting the baseline record. The harness was corrected; the application behavior was correct.

---

## 5. Invalid Email Validation

### Rejected formats (HTTP 400 + field message)

| Case | Address |
|---|---|
| Missing `@` | `plainaddress` |
| Missing domain | `user@` |
| Missing local part | `@example.com` |
| Missing TLD | `user@example` |
| Space in address | `user name@example.com` |
| Space in domain | `user@exam ple.com` |
| Double `@` | `user@@example.com` |
| Consecutive dots in local part | `user..name@example.com` |
| Consecutive dots in domain | `user@example..com` |
| Leading dot in local part | `.user@example.com` |
| Trailing dot in local part | `user.@example.com` |
| Domain label starts with hyphen | `user@-example.com` |
| Domain label ends with hyphen | `user@example-.com` |
| Single-letter TLD | `user@example.c` |
| Empty | `''` |

All 15 returned **HTTP 400** with “Enter a valid email address…” (the empty case returned the required-field message).

### Accepted valid formats (HTTP 302)

| Address | Result |
|---|---|
| `qa.valid1@example.com` | PASS |
| `QA.Valid2@Example.COM` | PASS |
| `qa.valid3+tag@sub.example.co.uk` | PASS |
| `qa_valid4@example.io` | PASS |

### Defect found and fixed

**Before the fix**, six malformed formats were accepted (`user..name@…`, `user@example..com`, `.user@…`, `user.@…`, `user@-example.com`, `user@example-.com`). The original pattern allowed dots and hyphens anywhere in the local part and domain.

**Fix:** replaced the pattern with a stricter practical validator that:

- requires dot-separated, non-empty local-part atoms;
- rejects leading/trailing/consecutive dots;
- requires domain labels to start and end with alphanumerics;
- permits internal hyphens only;
- requires a 2–63 letter TLD.

Two test methods now lock this down: `test_invalid_email_is_rejected` (11 invalid variants) and `test_common_valid_email_formats_are_accepted` (3 positive formats). Browser-native validation also rejected `not-an-email` during the Chrome interaction test.

**Final result: all 15 invalid cases rejected; all 4 valid cases accepted. Failures: none.**

---

## 6. Phone Number Validation

The implemented rule: 7–15 digits; optional leading `+`; spaces, dots, parentheses and dashes allowed; maximum 20 characters.

| Case | Value | Result |
|---|---|---|
| Letters | `abcdefgh` | PASS — 400 |
| Too few digits | `123` | PASS — 400 |
| Six digits | `123456` | PASS — 400 |
| Sixteen digits | `1234567890123456` | PASS — 400 |
| Double plus | `++94712345678` | PASS — 400 |
| Invalid character | `0712#345678` | PASS — 400 |
| Over 20 characters | `0712 345 678 9012 345 678` | PASS — 400 |
| Plain national format | `0712345678` | PASS — 302 |
| International format | `+94 71 234 5678` | PASS — 302 |
| Parentheses and dash | `(011) 234-5678` | PASS — 302 |
| Dots and dashes | `011-234.5678` | PASS — 302 |
| US format | `+1 (555) 010-2345` | PASS — 302 |
| 15-digit E.164 maximum | `+94 71 234 5678 9999` | PASS — 302 |

Browser-native validation was also tested: setting `abcdefgh` produced `patternMismatch = true`; the valid format passed. The phone `pattern` attribute is active.

**Final result: 13/13 phone checks passed. Failures: none.** One initial exploratory "failure" was a harness error: `+94 71 234 5678 9999` was mislabeled as too long, but it is exactly 20 characters and 15 digits, which is valid under the documented rule.

---

## 7. Database Integrity

Commands used: `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, schema/index inspection and consistency queries against `instance/student_management.db`.

| Check | Result |
|---|---|
| `PRAGMA integrity_check` | **ok** |
| `PRAGMA foreign_key_check` | **0 rows** |
| Total records | **6** |
| Distinct emails (case-insensitive) | **6** |
| Rows with empty/null required fields | **0** |
| Non-lowercase emails | **0** |
| Invalid gender values | **0** |
| Invalid date-of-birth values | **0** |
| Future date-of-birth values | **0** |
| Null `created_at` values | **0** |
| Duplicate primary keys | **0** |
| QA browser records left behind | **0** |
| Unique email constraint | Present (`sqlite_autoindex_students_1`) |
| Indexes | `idx_students_full_name`, `idx_students_course` |

The schema exactly matches the specification: auto-increment ID, required name, unique required email, optional fields and `created_at` default timestamp. The QA run added temporary record `STU-0009` through the real browser workflow and removed it; the original six records were preserved. Gaps in IDs are expected because SQLite `AUTOINCREMENT` never reuses deleted IDs.

**Database integrity result: PASS.**

---

## 8. Route and HTTP Status Review

| Method | Path | Expected | Actual | Result |
|---|---|---|---|---|
| GET | `/` | 200 | 200 | PASS |
| GET | `/students` | 200 | 200 | PASS |
| GET | `/students/add` | 200 | 200 | PASS |
| POST | `/students/add` (empty form) | 400 + inline errors | 400 | PASS |
| GET | `/students/2/edit` (existing) | 200 | 200 | PASS |
| GET | `/students/9999/edit` | 404 | 404 | PASS |
| GET | `/students/9999/delete` | 405 | 405 (styled page after fix) | PASS |
| POST | `/students/9999/delete` | 404 | 404 | PASS |
| GET | `/does-not-exist` | 404 | 404 | PASS |
| POST | `/` | 405 | 405 | PASS |
| GET | `/static/css/style.css` | 200 | 200, `text/css` | PASS |
| GET | `/static/js/script.js` | 200 | 200 | PASS |
| GET | `/static/images/favicon.svg` | 200 | 200, `image/svg+xml` | PASS |

Route map confirmed:

```text
/                                   GET
/students                           GET
/students/add                       GET, POST
/students/<int:student_id>/edit      GET, POST
/students/<int:student_id>/delete    POST
/static/<path:filename>             GET
```

Security headers were present on all responses: `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`.

**Failures: none.** One presentation defect (bare default 405 page) was found and fixed; see section 12.

---

## 9. Broken Links and Controls

### Internal link crawl

Six pages were parsed (`/`, `/students`, `/students?q=zzz`, `/students/add`, an existing edit page and the 404 page). Twelve unique internal URLs were requested:

- `/`
- `/students`
- `/students/add`
- all six existing `/students/<id>/edit` links
- `/static/css/style.css`
- `/static/js/script.js`
- `/static/images/favicon.svg`

**12/12 returned HTTP 200. Broken links: none.** All external CDN resources loaded successfully during browser QA; no network failures were recorded.

### Interactive controls exercised in a real browser

| Control | Verification | Result |
|---|---|---|
| Dashboard “Add New Student” | Clicked; navigated to `/students/add` | PASS |
| Registration form submit | Completed through browser; created student and showed success flash | PASS |
| Search form submit | Filtered results to exactly one row | PASS |
| Edit (pencil) button | Opened prefilled edit form | PASS |
| “Save changes” submit | Updated record and showed success flash | PASS |
| Delete (trash) button | Opened populated Bootstrap modal | PASS |
| Modal “Cancel” | Closed modal; record still existed | PASS |
| Modal “Delete student” | Deleted record; success flash shown | PASS |
| Mobile menu button | Opened sidebar; `aria-expanded=true`; backdrop visible | PASS |
| Mobile backdrop | Closed sidebar; `aria-expanded=false` | PASS |
| Sidebar navigation link | Navigated to Dashboard and closed mobile menu | PASS |
| Search “Clear” / navigation links | URLs verified by crawler | PASS |

Native browser validation was also confirmed:

- Malformed email triggers `typeMismatch`.
- Invalid phone triggers `patternMismatch`.
- A fully completed form passes `checkValidity()`.

**Non-functional buttons or controls found: none.**

### Defect found and fixed: bare 405 page

Direct `GET /students/9999/delete` returned Flask's default **405 page of 153 bytes**. Although no UI link produces this request, the page was unbranded and inconsistent.

**Fix:** registered a 405 error handler and added `templates/405.html`, consistent with the 404/500 designs. Verified with curl:

```text
HTTP/1.1 405 METHOD NOT ALLOWED
Content-Length: 4264
<title>Method Not Allowed | EduManage</title>
```

The route now returns a branded page with working Dashboard and Students links.

---

## 10. Responsive Design Verification

Real Chrome device metrics were used, with no horizontal scroll combined with each state check.

| Viewport width | Page overflow | Sidebar behavior | Menu toggle | Result |
|---:|---|---|---|---|
| 390 px | none (`scrollWidth = clientWidth = 390`) | off-canvas, `right = 0` | visible | PASS |
| 575 px | none | off-canvas | visible | PASS |
| 767 px | none | off-canvas | visible | PASS |
| 768 px | none | off-canvas | visible | PASS |
| 991 px | none | off-canvas | visible | PASS |
| 992 px | none | docked, `left = 0`, margin 264 px | hidden | PASS |
| 1024 px | none | docked | hidden | PASS |
| 1440 px | none | docked | hidden | PASS |

Additional responsive checks:

- At 390 px the directory table scrolls **inside its card** (`table.scrollWidth > clientWidth`) while the page itself does not overflow.
- Mobile sidebar opens to `left = 0` with a visible backdrop and correct ARIA state.
- Mobile form fits the viewport: page scroll width 390 px, form right edge 374 px, action bar right edge 373 px, all seven form columns present.
- Existing screenshots include a true 390 × 844 mobile capture.

**Responsive result: PASS at every tested breakpoint.**

---

## 11. Browser Diagnostics

During the complete browser workflow (dashboard, add, search, edit, delete modal, canceled delete, confirmed delete, mobile navigation and all viewport changes):

| Diagnostic | Result |
|---|---|
| Uncaught JavaScript exceptions | **0** |
| Console errors | **0** |
| Same-origin HTTP 4xx/5xx | **0** |
| Same-origin network failures | **0** |
| External CDN network failures | **0** |
| Bootstrap CSS / JS / Icons availability | **Available** |

**Browser QA checks: 44/44 passed.**

---

## 12. Issues Found and Resolved

### Defect 1 — Malformed emails accepted

- **Severity:** Medium
- **Description:** Email regex allowed double dots, leading/trailing local dots and invalid domain hyphens.
- **Fix:** Stricter `EMAIL_PATTERN` in `validators.py`; new negative and positive tests.
- **Regression test:** `test_invalid_email_is_rejected`, `test_common_valid_email_formats_are_accepted`.
- **Verification:** 15/15 malformed rejected; 4/4 valid accepted; suite 19/19.
- **Status:** Fixed and verified.

### Defect 2 — Bare default 405 page

- **Severity:** Low
- **Description:** Direct GET to a POST-only route showed Flask's unstyled default 405 response.
- **Fix:** `@app.errorhandler(405)` and `templates/405.html`.
- **Regression test:** `test_non_existing_student_ids_return_404` now also asserts the styled 405 response.
- **Verification:** curl confirmed 405 with a 4,264-byte branded page; route matrix passed.
- **Status:** Fixed and verified.

### QA harness corrections (not application defects)

- The first validation run's “exact duplicate” check failed because the baseline record had not been inserted first. Correcting the harness produced a pass.
- A phone value labeled “too long” was actually exactly 20 characters and 15 digits, which is valid under the documented rule. The test expectation was corrected.

No other defects were found. No working CRUD, search, database or design code was unnecessarily rewritten.

### Test-outcome timeline

| Stage | Checks | Passed | Failed | Notes |
|---|---:|---:|---:|---|
| Automated suite before QA additions | 18 | 18 | 0 | Passed, but did not yet cover malformed email edges |
| Initial exploratory validation matrix | 36 | 27 | 9 | 6 genuine email-validation defects + 3 QA-harness false positives |
| Validation matrix after fixes and harness correction | 42 | 42 | 0 | 15 invalid + 4 valid emails, 4 duplicates, 7 invalid + 6 valid phones, 6 data checks |
| Automated suite, final | 19 | 19 | 0 | Added positive valid-format test |
| Route/status review | 13 | 13 | 0 | 405 page styling improved after the initial review |
| Internal link crawl | 12 | 12 | 0 | No broken links at any stage |
| Browser workflow and responsive QA | 44 | 44 | 0 | Passed on its first complete run after the email fix |
| Database integrity audit | 12 | 12 | 0 | `integrity_check = ok` |

**Final failed tests: none.**

---

## 13. Remaining Limitations

These are known scope boundaries, not QA failures:

1. **No authentication or authorization.** Intended for local, single-administrator use.
2. **No CSRF tokens.** Add Flask-WTF/CSRF protection before public multi-user deployment.
3. **CDN dependency.** Bootstrap, Bootstrap Icons and Google Fonts require internet access; they can be vendored for offline use.
4. **SQLite concurrency.** Suitable for a small single-server deployment, not high-concurrency multi-server use.
5. **No pagination.** Fine for small directories; add pagination for large data sets.
6. **Permanent deletion.** No soft delete or undo.
7. **Practical email validation.** Unusual RFC 5322 formats such as quoted local parts, IP-literal domains and internationalised domains are rejected by design.
8. **Phone validation is format-based.** It checks character set and digit count, not country-specific numbering plans or balanced parentheses.
9. **Single-browser automation.** Browser QA used headless Chrome 158. Cross-browser and physical-device regression testing are still recommended.
10. **Development server.** `python app.py` runs Flask's debug development server; use a production WSGI server with debug disabled for deployment.

---

## 14. Final Verdict

| Area | Status |
|---|---|
| Required CRUD functionality | PASS |
| Search | PASS |
| Duplicate email prevention | PASS |
| Invalid email rejection | PASS |
| Phone validation | PASS |
| Required-field validation | PASS |
| Database integrity and persistence | PASS |
| Route and status-code correctness | PASS |
| Broken links / non-functional buttons | PASS — none found |
| Responsive design (390–1440 px) | PASS |
| Browser console / network health | PASS |
| Automated regression suite | PASS — 19/19 |

**Final result: PASS.** Two real defects were found, fixed and regression-tested. All 19 automated tests and all 44 browser QA checks pass, with no failed checks or broken links remaining. The application is ready for internship submission.

---

### Reproduction quick reference

```powershell
# From the project root
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe app.py
# Open http://127.0.0.1:5000
```

Database integrity can be re-checked with:

```powershell
.\.venv\Scripts\python.exe -c "import sqlite3; db=sqlite3.connect(r'instance\student_management.db'); print(db.execute('PRAGMA integrity_check').fetchone()[0])"
```

Reference documentation: [`README.md`](../README.md) · Screenshots: [`screenshots/`](screenshots/)

# QA Report — Task 02: Library Management System

| | |
|---|---|
| **Project** | Auspify Library — Library Management System |
| **Task** | Auspify Technologies Software Development Internship — Task 02 |
| **Version tested** | Final implementation, 27 November 2026 |
| **Tester** | Pasindu Dilshan Hettiarachchi |
| **Result** | **PASS — 62/62 automated tests green; manual core flows verified** |

---

## 1. Test Environment

| Component | Version / Detail |
|---|---|
| Operating system | Windows 11 Home Single Language (10.0.26200) |
| Python | 3.13.16 |
| Flask | 3.1.3 |
| pytest | 9.2.0 |
| SQLite | 3.50.4 (Python `sqlite3`) |
| Virtual environment | `Task-02-Library-Management-System/.venv` |
| Browser QA | Microsoft Edge headless + Playwright Chromium 159 (development-only, not a runtime/test dependency) |
| Database under manual QA | `instance/library_management.db` with demo data |
| Test databases | Isolated `tmp_path` SQLite file per test |

---

## 2. Automated Test Results

### Command

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Result

```text
platform win32 -- Python 3.13.16, pytest-9.2.0, pluggy-1.7.0
rootdir: D:\Project\Auspify\Task-02-Library-Management-System
collected 62 items
...
============================= 62 passed in 4.51s ==============================
```

| Test file | Tests | Focus |
|---|---:|---|
| `tests/test_books.py` | 15 | Book CRUD, search, categories, ISBN, quantity rules, delete guards |
| `tests/test_members.py` | 12 | Member CRUD, search, duplicate emails, delete guards |
| `tests/test_circulation.py` | 12 | Issue, return, stock invariants, invalid dates, overdue, duplicate returns |
| `tests/test_reports.py` | 12 | Seven reports, filters, summaries, CSV, formula safety |
| `tests/test_infrastructure.py` | 11 | Clean startup, dashboard stats, persistence, FKs, errors, security |
| **Total** | **62** | **All passed** |

### Test isolation

Every test creates a new Flask application with:

```python
create_app({
    "TESTING": True,
    "SECRET_KEY": "test-secret-key",
    "DATABASE": str(tmp_path / "test_library.db"),
})
```

The real `instance/library_management.db` is never used by pytest.

---

## 3. Coverage Against the Required Scenarios

| # | Required scenario | Verifying test(s) | Result |
|---:|---|---|---|
| 1 | Add a book | `test_add_book` | PASS |
| 2 | View books | `test_book_search_and_category_filter`, `test_dashboard_statistics_are_calculated_live` | PASS |
| 3 | Update book information | `test_edit_book_updates_fields_and_stock` | PASS |
| 4 | Delete a book | `test_delete_book_without_history` | PASS |
| 5 | Search books | `test_book_search_and_category_filter` | PASS |
| 6 | Validate book quantities | Parametrized quantity cases, `test_edit_quantity_cannot_drop_below_active_loans` | PASS |
| 7 | Register a member | `test_register_member` | PASS |
| 8 | View members | `test_member_search`, member report tests | PASS |
| 9 | Update member information | `test_edit_member` | PASS |
| 10 | Prevent duplicate member emails | `test_duplicate_member_email_is_case_insensitive`, `test_edit_member_to_duplicate_email_is_rejected` | PASS |
| 11 | Issue an available book | `test_issue_book_success` | PASS |
| 12 | Prevent issuing unavailable books | `test_unavailable_book_cannot_be_issued` | PASS |
| 13 | Return an issued book | `test_return_book_success` | PASS |
| 14 | Update available quantity correctly | `test_availability_stays_bounded_across_many_loans`, `test_return_cannot_push_availability_above_quantity` | PASS |
| 15 | Prevent duplicate/invalid returns | `test_duplicate_return_is_rejected`, `test_invalid_return_dates_are_rejected` | PASS |
| 16 | Identify overdue transactions | `test_backdated_loan_is_overdue_everywhere` | PASS |
| 17 | Generate inventory reports | `test_inventory_report_search_and_category_filter` | PASS |
| 18 | Generate issued books reports | `test_issued_overdue_and_returned_reports` | PASS |
| 19 | Generate overdue books reports | `test_issued_overdue_and_returned_reports` | PASS |
| 20 | Export CSV reports | `test_csv_export_for_every_report`, `test_csv_export_respects_filters`, `test_csv_export_neutralises_formula_values` | PASS |

### Additional coverage verified

- Database persistence across application restarts.
- Invalid form submissions return 400 and preserve values.
- Non-existing record IDs return 404.
- GET requests to POST-only delete routes return 405.
- Foreign-key violations are rejected by SQLite.
- Duplicate active loans are rejected by a partial unique index.
- Dashboard statistics are calculated live after data changes.
- SQL-injection-shaped search input is handled safely.
- User-entered HTML is escaped in rendered pages.
- The application starts with a clean database.
- 500 handling renders the branded error page.
- All seven reports render with empty and populated states.
- All seven CSV exports produce headers, filenames and filter-aware content.

---

## 4. Manual QA Checklist

| Area | Checks performed | Result |
|---|---|---|
| Application start | Fresh start creates `instance/library_management.db` and empty tables | PASS |
| Clean default | No books, members or transactions appear without seeding | PASS |
| Demo seeding | `python seed_demo.py` inserts 20 books, 12 members, 18 transactions (11 active, 4 overdue, 7 returned) | PASS |
| Safe rerun | Second `python seed_demo.py` adds 0 duplicates and reports “already present” counts | PASS |
| Demo reset | `python seed_demo.py --reset` clears all records and restores the same demo dataset | PASS |
| Dashboard | Stats, overdue banner, recent transactions, quick actions and system panel render correctly | PASS |
| Books | List, search, category filter, add, edit, delete modal, availability badges, stock bars | PASS |
| Members | List, search, add, edit, delete modal, loan counts | PASS |
| Issue flow | Form validation, member/book selection, selected-book preview, date defaults | PASS |
| Return flow | Active loans, overdue highlighting, return modal, actual return date | PASS |
| Reports | All seven tabs, summaries, filters, empty states, Export CSV | PASS |
| Error pages | Branded 404 and 405 pages; 500 handler covered by test | PASS |
| Responsive layout | No page-level horizontal overflow at 390, 500, 768 and 1440 px | PASS |
| Mobile sidebar | Opens via hamburger, closes via Escape/backdrop/link | PASS |
| CSV download | `text/csv`, dated attachment filename, correct header row | PASS |
| Security | XSS escaping, parameterized SQL, security headers | PASS |

### Browser end-to-end issue/return check

Performed with Playwright against the running application:

```text
Issue:   selected member 2 and book 9, submitted the issue form
Result:  "Transaction TXN-0019 created. The book is now on loan."
Return:  opened the return modal, confirmed today's date
Result:  "Transaction TXN-0019 was returned on 27 Nov 2026."
Counts:  active return buttons 12 -> 11 after the return
Delete:  delete confirmation modal opened successfully
Sidebar: open class applied, transform resolved to translateX(0),
         Escape closed the menu
```

The demo database was reset with `seed_demo.py --reset` after this manual flow, restoring the documented demo dataset. The runtime database was then cleared again so the delivered workspace starts with the required empty schema; screenshots were captured while the demo data was present.

### Responsive layout measurements

Measured with Playwright (`document.documentElement.scrollWidth` vs `clientWidth`):

| Viewport | Page | Page overflow? | Table behaviour |
|---|---|---|---|
| 390 × 844 | Dashboard | No (390 = 390) | Recent table scrolls inside card (540 px content / 356 px viewport) |
| 390 × 844 | Books | No (390 = 390) | Table scrolls inside card (899 px content / 356 px viewport) |
| 390 × 844 | Reports | No (390 = 390) | Table scrolls inside card (828 px content / 356 px viewport) |
| 500 × 900 | Dashboard / Books | No (500 = 500) | Tables scroll inside their cards |
| 768 × 1024 | Dashboard | No (768 = 768) | 736 px table content in 702 px card |
| 768 × 1024 | Books | No (768 = 768) | 947 px table content in 702 px card |
| 1440 × 1000 | Dashboard | No (1440 = 1440) | Table essentially fits (736 vs 731 px) |
| 1440 × 1000 | Books | No (1440 = 1440) | Table fits exactly (1110 = 1110 px) |

A visible “Swipe horizontally to see all columns” hint is shown on small screens above scrollable tables.

### Manual CSV verification

```text
HTTP 200
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="library_inventory_20261127.csv"

Book ID,Title,Author,ISBN,Category,Year,Total,Available,On loan
BK-0006,1984,George Orwell,9780451524935,Fiction,1949,2,1,1
BK-0008,A Brief History of Time,Stephen Hawking,9780553380163,Science,1988,2,1,1
```

Error probes:

```text
GET /does-not-exist            -> 404
GET /books/1/delete            -> 405
GET /reports?report=nonsense   -> 200 (safe fallback to inventory)
```

---

## 5. Bugs Found and Fixed During Development

| # | Issue | Root cause | Resolution | Status |
|---:|---|---|---|---|
| 1 | Dashboard overdue banner assertion failed in tests | Test expected plural “need attention” for a single loan; template correctly said “needs attention” | Corrected the test expectation | Fixed |
| 2 | One dashboard test raised `NameError` | Test omitted the `page_text` fixture parameter | Added the fixture | Fixed |
| 3 | Books and Issued Books actions were clipped at desktop width | Too many wide columns; shared `.table-actions .btn` forced text buttons to 34 px | Consolidated columns, compacted cells and overrode the return button width | Fixed |
| 4 | Books sidebar and “Total Books” icons were missing | `bi-journal-books` is not a Bootstrap Icons class | Replaced every occurrence with `bi-journals` | Fixed |
| 5 | Mobile pages appeared to overflow horizontally | Wide tables and flex/grid items retained intrinsic widths; initial Edge screenshots did not prove layout | Added `min-width: 0` for content/row/card flex items, compacted the dashboard table at small widths, and verified with Playwright `scrollWidth` measurements | Fixed |
| 6 | Scrolling tables were not obvious on phones | No affordance for horizontal scrolling | Added a mobile-only swipe hint above scrollable tables | Improved |
| 7 | Demo seeder could duplicate loans if rerun on another day | Relative dates made date-based signatures unstable | Seeder now matches each demo loan by its unique book + member pair and skips existing history | Fixed |

No business-rule defect survived the final automated suite. Stock invariants, duplicate prevention and transaction atomicity are covered by both application tests and direct database-constraint tests.

---

## 6. Quality Assessment

### Verified strengths

- **Correct stock accounting:** `0 <= available_quantity <= quantity` is protected by application logic, conditional updates, CHECK constraints and rollback.
- **No duplicate active loans:** enforced by a partial unique index and application checks.
- **No duplicate returns:** conditional status updates and rowcount checks.
- **Date validation:** future issue/return dates, backwards due dates and backwards return dates are rejected.
- **Audit-safe deletes:** books/members with history cannot be removed; foreign keys provide the final guard.
- **Dynamic reporting:** dashboard and reports are pure SQL aggregates; no hardcoded figures.
- **CSV parity:** the page and CSV use the same report function, so filters and columns cannot diverge.
- **Test isolation:** 62 tests use temporary SQLite databases and do not touch real data.
- **Responsive:** no page-level overflow at 390, 500, 768 or 1440 px.

### Residual risks / limitations

- No authentication, authorization or CSRF protection — the app is intended for a trusted single-desk environment.
- SQLite is a single-node database; use a client/server database for high-concurrency multi-branch deployment.
- CDN-hosted Bootstrap, icons and fonts require internet access unless vendored.
- No pagination, fines, reservations, barcode scanning or email reminders.
- The development server should be replaced by a production WSGI server before deployment.

These are documented in the README's **Known Limitations** section.

---

## 7. Artifacts

| Artifact | Location |
|---|---|
| Automated tests | `tests/` |
| Test command | `python -m pytest -v` |
| Dashboard screenshot | `docs/screenshots/dashboard.png` |
| Books screenshot | `docs/screenshots/books.png` |
| Add book screenshot | `docs/screenshots/add-book.png` |
| Members screenshot | `docs/screenshots/members.png` |
| Issue book screenshot | `docs/screenshots/issue-book.png` |
| Issued books screenshot | `docs/screenshots/issued-books.png` |
| Inventory report screenshot | `docs/screenshots/reports-inventory.png` |
| Overdue report screenshot | `docs/screenshots/reports-overdue.png` |
| Mobile dashboard screenshot | `docs/screenshots/dashboard-mobile.png` |
| Mobile books screenshot | `docs/screenshots/books-mobile.png` |
| README | `README.md` |

---

## 8. Sign-off

The application has been exercised through:

- the full automated pytest suite (62/62 passing),
- real browser flows for issue, return, delete confirmation and the mobile sidebar,
- responsive layout measurements at four viewport widths,
- manual CSV download and status-code probes.

**Status: Complete and ready for submission to Auspify Technologies.**

Prepared by **Pasindu Dilshan Hettiarachchi** — 27 November 2026.

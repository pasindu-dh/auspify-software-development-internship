# QA Report — Task 03 Inventory Management System

| Item | Value |
|---|---|
| Project | Auspify Inventory Management System |
| Task | Task 03 — Inventory Management System |
| Organisation | Auspify Technologies — Software Development Internship |
| Version | 1.0 |
| Test date | 27 November 2026 |
| Status | **PASS** |
| Automated tests | **103 passed** |
| Browser QA | Passed at desktop, tablet and mobile viewports |

---

## 1. Executive summary

The Inventory Management System was implemented, seeded with demo data and verified with an automated pytest suite and headless-browser QA.

All **103 automated tests passed**. The required 32 scenarios from the task specification are covered, along with additional tests for Decimal money handling, immutable movement history, seed idempotency, pagination, security headers and error pages.

Browser QA confirmed:

- All primary pages render without console or page errors.
- No page-level horizontal overflow at 1440 px, 820 px or 390 px widths.
- Charts render both stock-in and stock-out series.
- Stock previews, adjustment difference calculation, delete confirmation and mobile sidebar work.
- Screenshots were captured for the documentation.

No blocking defects remain. Three presentation/demo issues found during QA were fixed and rechecked.

---

## 2. Test environment

| Component | Version / detail |
|---|---|
| Operating system | Windows 11 Home Single Language 10.0.26200 |
| Python | 3.13.16 |
| Flask | 3.1.3 |
| pytest | 9.2.0 |
| SQLite | 3.50.4 |
| Browser | Google Chrome 158.0.8127.37 (headless) |
| Browser automation | Playwright 1.65.2 (QA only; not an application dependency and removed after QA) |
| Application URL used in QA | `http://127.0.0.1:5057` |
| Database | `instance/inventory_management.db` (demo-seeded for browser QA) |
| Test database | A fresh temporary SQLite file per test |

A pre-existing Flask application was already using port 5000. Browser QA was therefore run on a dedicated port (5057) and the page title was checked (`Auspify Inventory`) before screenshots were captured. Task 01 and Task 02 were not modified.

---

## 3. Automated test execution

Command:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Actual result:

```text
........................................................................ [ 69%]
...............................                                          [100%]
103 passed
```

Recorded runs completed in approximately 19–37 seconds; timing varies with machine load.

No failures, errors, xfails or skips.

Test distribution:

| Module | Focus |
|---|---|
| `tests/test_database_core.py` | Schema, foreign keys, CRUD, stock maths, rollback, triggers, deletion guards, Decimal valuation |
| `tests/test_products.py` | Product routes, validation, edit semantics, delete guards, pagination, 404s |
| `tests/test_categories_suppliers.py` | Category/supplier CRUD, duplicate rules, relationship deletion guards, validation |
| `tests/test_stock.py` | Stock In/Out/Adjustment, insufficient stock, duplicate references, atomic rollback, dynamic status, filters, immutability |
| `tests/test_search_reports.py` | Search, filters, sorting, nine reports, date/category filters, CSV export, formula safety, pagination |
| `tests/test_infrastructure.py` | Dashboard, persistence, idempotent schema/seed, 404/405/500, security headers, invalid forms |
| `tests/test_money.py` | Decimal parsing, half-up rounding, exact sums, LKR formatting |

---

## 4. Coverage against the 32 required scenarios

| # | Required scenario | Test evidence | Result |
|---|---|---|---|
| 1 | Add a product | `test_products.py::test_add_product_creates_record_and_opening_movement` | PASS |
| 2 | View products | `test_products.py::test_product_pagination_clamps_page_and_preserves_filters`; `test_products.py::test_product_detail_shows_inventory_and_movements` | PASS |
| 3 | Update product information | `test_products.py::test_edit_product_updates_fields_without_changing_stock` | PASS |
| 4 | Delete an eligible product | `test_products.py::test_delete_product_without_history` | PASS |
| 5 | Prevent duplicate SKUs | `test_products.py::test_duplicate_sku_is_rejected_case_insensitively`; `test_database_core.py::test_duplicate_sku_is_rejected_case_insensitively` | PASS |
| 6 | Validate product prices and quantities | `test_products.py::test_add_product_rejects_all_invalid_fields`; `test_products.py::test_product_numeric_validation_messages[...]` (4 cases); `test_products.py::test_maximum_stock_cannot_be_below_minimum` | PASS |
| 7 | Add categories | `test_categories_suppliers.py::test_add_category` | PASS |
| 8 | Prevent duplicate categories | `test_categories_suppliers.py::test_duplicate_category_is_case_insensitive`; `test_categories_suppliers.py::test_edit_category_to_duplicate_name_is_rejected` | PASS |
| 9 | Add suppliers | `test_categories_suppliers.py::test_add_and_edit_supplier` | PASS |
| 10 | Validate supplier information | `test_categories_suppliers.py::test_supplier_validation` | PASS |
| 11 | Stock In increases quantity correctly | `test_stock.py::test_stock_in_increases_stock_and_records_movement`; `test_stock.py::test_stock_in_records_supplier_relationship` | PASS |
| 12 | Stock Out decreases quantity correctly | `test_stock.py::test_stock_out_decreases_stock_and_records_movement` | PASS |
| 13 | Prevent Stock Out when stock is insufficient | `test_stock.py::test_stock_out_insufficient_stock_is_rejected`; `test_database_core.py::test_stock_out_decreases_stock_and_rejects_insufficient` | PASS |
| 14 | Stock Adjustment updates quantities correctly | `test_stock.py::test_adjustment_uses_physical_count_and_signed_difference`; `test_database_core.py::test_adjustment_records_signed_difference_and_physical_count` | PASS |
| 15 | Stock movement history is recorded | `test_stock.py::test_stock_in_increases_stock_and_records_movement`; `test_stock.py::test_movement_history_filters` | PASS |
| 16 | Database transactions roll back on failure | `test_stock.py::test_duplicate_reference_rolls_back_stock_update`; `test_stock.py::test_transaction_rolls_back_when_movement_insert_fails`; `test_database_core.py::test_transaction_helper_rolls_back_on_exception` | PASS |
| 17 | Stock quantities never become negative | `test_stock.py::test_stock_out_insufficient_stock_is_rejected`; `test_database_core.py::test_stock_quantity_can_never_be_negative_at_database_level` | PASS |
| 18 | Identify low-stock products | `test_database_core.py::test_low_and_out_of_stock_reports`; `test_search_reports.py::test_low_stock_page_shows_only_products_below_minimum` | PASS |
| 19 | Identify out-of-stock products | `test_database_core.py::test_low_and_out_of_stock_reports`; `test_search_reports.py::test_available_low_and_out_reports`; `test_search_reports.py::test_low_stock_page_shows_only_products_below_minimum` | PASS |
| 20 | Verify dynamic stock status | `test_stock.py::test_stock_status_changes_dynamically` | PASS |
| 21 | Search products | `test_search_reports.py::test_search_products_by_supported_fields` | PASS |
| 22 | Filter by category | `test_search_reports.py::test_filter_products_by_category` | PASS |
| 23 | Filter by stock status | `test_search_reports.py::test_filter_products_by_stock_status` | PASS |
| 24 | Generate inventory reports | `test_search_reports.py::test_inventory_report_lists_every_product` | PASS |
| 25 | Generate stock movement reports | `test_search_reports.py::test_stock_in_report_date_filter`; `test_search_reports.py::test_stock_out_and_movement_reports` | PASS |
| 26 | Verify inventory valuation | `test_search_reports.py::test_category_and_valuation_reports`; `test_database_core.py::test_dashboard_valuation_uses_decimal_cost_basis`; `test_money.py` (6 tests) | PASS |
| 27 | Export CSV reports | `test_search_reports.py::test_csv_export_inventory`; `test_csv_export_respects_filters`; `test_csv_export_movement_and_valuation_reports`; `test_csv_export_neutralises_formula_cells` | PASS |
| 28 | Database persistence | `test_infrastructure.py::test_database_persists_across_app_instances` | PASS |
| 29 | Foreign key constraints | `test_database_core.py::test_schema_initialises_and_foreign_keys_are_enabled`; `test_foreign_key_rejects_invalid_category`; deletion-guard tests | PASS |
| 30 | Invalid form submissions | `test_infrastructure.py::test_invalid_forms_do_not_create_records` (4 cases); validation tests in product/category/supplier/stock modules | PASS |
| 31 | Non-existing record IDs | `test_products.py::test_missing_product_routes_return_404`; `test_categories_suppliers.py::test_category_validation_and_missing_ids`; `test_categories_suppliers.py::test_supplier_missing_ids_return_404`; `test_stock.py::test_missing_product_is_rejected_for_stock_operations` | PASS |
| 32 | Error handling | `test_infrastructure.py::test_404_error_page_is_branded`; `test_invalid_request_methods_return_405`; `test_500_handler_returns_error_page`; `test_security_headers_are_present` | PASS |

---

## 5. Additional coverage

Beyond the 32 required scenarios:

- **Decimal money correctness:** half-up rounding (`2.345 → 2.35`), exact sum `0.10 + 0.20 + 0.30 = 0.60`, invalid/NaN input rejection, LKR formatting.
- **Stock Adjustment distinction:** the physical count becomes `updated_stock`; the ledger `quantity` is the signed difference; zero difference is rejected.
- **Immutable ledger:** direct SQL `UPDATE` and `DELETE` on `stock_movements` are rejected by triggers; no edit/delete routes exist; corrections are new adjustment movements.
- **Duplicate reference rollback:** a repeated reference leaves both the stock balance and the movement count unchanged.
- **Forced ledger failure:** if the movement insert raises after the balance update, the transaction rolls back and stock is unchanged.
- **Opening stock:** product creation with initial stock writes a matching `OPENING-…` IN movement.
- **Deletion rules:** product history, category assignment and supplier product/movement references all block deletion with a clear message.
- **Seed idempotency:** running `seed_demo.py` twice adds no duplicate products or movements; a 30-product ledger reconciliation query verifies every balance equals its movement sum.
- **Pagination:** product and movement pages clamp out-of-range pages and preserve filters.
- **Empty state:** a fresh database produces zeroed dashboard statistics and empty-state guidance.
- **Security headers:** `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
- **CSV formula safety:** text cells beginning with `=` are exported with a leading apostrophe.
- **Error pages:** branded 404, 405 and 500 responses.

---

## 6. Manual / browser QA

Browser QA was performed against the demo-seeded application with headless Chrome via Playwright. Each page was loaded to network idle and checked for console errors, uncaught page errors and page-level horizontal overflow.

### 6.1 Page render matrix

| Viewport | Pages checked | Scroll width == client width | Console errors | Page errors | Result |
|---|---|---|---|---|---|
| 1440 × 1200 / 1400 | Dashboard, Products, Add Product, Product Detail, Stock In, Low Stock, Movement History, Reports, Categories | Yes (1440 == 1440) | 0 | 0 | PASS |
| 820 × 1180 | Dashboard | Yes (820 == 820) | 0 | 0 | PASS |
| 390 × 1400 | Dashboard, Products | Yes (390 == 390) | 0 | 0 | PASS |

The product and movement tables use their own horizontal scroll on narrow screens; the page itself does not overflow. Mobile pages show the hamburger navigation and a responsive stacked layout.

### 6.2 Interaction checks

| Check | Observed result | Result |
|---|---|---|
| Stock In product preview | Selected Wireless Keyboard; current stock 22, minimum 10, supplier auto-filled | PASS |
| Stock In balance preview | Quantity 5 displayed `Current 22 + 5 = 27 units` | PASS |
| Stock Out availability | `22 unit(s) available`; quantity `max=22` | PASS |
| Stock Out insufficient preview | Quantity 999 displayed `Insufficient` and `Only 22 unit(s) available.` | PASS |
| Adjustment difference preview | Physical count 20 against system 22 displayed `-2` and “Stock decreases by 2 unit(s).” | PASS |
| Delete confirmation modal | Modal visible with target `128GB USB Flash Drive` | PASS |
| Mobile sidebar | Opened via hamburger, visible, closed with Escape | PASS |
| Charts | Seven-day movement chart showed both IN and OUT series; status doughnut rendered | PASS |
| Reports navigation | All nine report tabs and filters rendered | PASS |
| CSV export | All nine report exports returned HTTP 200 with `text/csv` | PASS |

### 6.3 Screenshot artifacts

Captured from the running application:

- `docs/screenshots/dashboard.png`
- `docs/screenshots/products.png`
- `docs/screenshots/add-product.png`
- `docs/screenshots/product-detail.png`
- `docs/screenshots/stock-in.png`
- `docs/screenshots/low-stock.png`
- `docs/screenshots/stock-movements.png`
- `docs/screenshots/reports.png`
- `docs/screenshots/categories.png`
- `docs/screenshots/dashboard-tablet.png`
- `docs/screenshots/dashboard-mobile.png`
- `docs/screenshots/products-mobile.png`

---

## 7. Findings and fixes during QA

| Finding | Severity | Action | Recheck |
|---|---|---|---|
| Product table extended past the desktop viewport, hiding action buttons at 1440 px | Medium (UI) | Removed the separate supplier column (supplier now appears under the product name), reduced table padding, truncated long product text with ellipsis, kept monetary values on one line | PASS — actions visible; page scroll width 1440 |
| Low-stock inventory-value card wrapped onto multiple lines | Low (UI) | Reduced the large-value variant and prevented wrapping | PASS — value on one line in recaptured screenshot |
| Demo chart showed only stock-out bars because all demo receipts were older than seven days | Low (demo data) | Seed generator now places one receipt inside the last seven days while keeping issue dates later; database reset and reseeded | PASS — both IN and OUT series visible |
| Initial screenshot run captured an unrelated Task 01 app running on port 5000 | QA environment only | Used port 5057 and verified the page title contains `Auspify Inventory` before capture | PASS — all screenshots show Task 03 |

No functional defects were found by the automated suite after implementation. The suite was rerun after the UI/demo fixes and after removing the QA-only browser tooling: **103 passed**.

---

## 8. Quality assessment

| Area | Assessment |
|---|---|
| Inventory accuracy | Stock balance and ledger are written atomically; database CHECK arithmetic; no negative-stock path |
| Transaction reliability | `BEGIN IMMEDIATE`, optimistic stock guard, rollback verified under simulated failure |
| History integrity | Append-only ledger enforced by application design and SQLite triggers |
| Financial accuracy | Decimal arithmetic with half-up two-decimal rounding; cost-basis valuation and separate retail value |
| Validation | Server-side validation for all forms and report filters; database constraints as a second layer |
| Reports | Nine reports share one builder with CSV export and summary statistics |
| UI quality | Consistent navy/blue/white admin shell, responsive layouts, stock badges, charts and empty states |
| Automated testing | 103 tests across seven focused modules; no failures |
| Documentation | README, this QA report, twelve screenshots, route and schema documentation |

---

## 9. Known limitations

- SQLite is a single-node embedded database and the Flask development server is used; this is appropriate for the internship deliverable but not a high-concurrency production deployment.
- Authentication and role-based authorization are outside the Task 03 scope.
- Barcode scanning, purchase orders and multi-warehouse support are not included.
- Unit prices are stored in `REAL` as specified; all computations are Decimal-based in Python.
- Charts, Bootstrap, icons and fonts use pinned CDNs and need network access; the rest of the UI degrades gracefully.
- CSV is the only export format.
- `seed_demo.py --reset` is intentionally destructive and restricted to developer use.

---

## 10. Artifacts

| Artifact | Location |
|---|---|
| Application source | `app.py`, `database.py`, `validators.py`, `money.py` |
| Demo seed | `seed_demo.py` |
| Automated tests | `tests/` |
| Screenshots | `docs/screenshots/` |
| README | `README.md` |
| QA report | `docs/QA-REPORT.md` |
| Requirements | `requirements.txt` |

---

## 11. Sign-off

All required scenarios were executed. The automated suite passed in full (103/103), browser QA passed at desktop, tablet and mobile viewports, and no blocking defects remain.

**Result: PASS — ready for submission to Auspify Technologies.**

Tested by: Claude Code (implementation and QA assistant)  
Reviewed for submission by: Pasindu Dilshan Hettiarachchi  
Date: 27 November 2026

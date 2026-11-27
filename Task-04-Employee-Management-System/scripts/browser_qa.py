r"""Browser QA and screenshot capture for the Employee Management System.

Starts the real Flask app twice (demo-seeded and empty), drives Chromium with
Playwright, checks console errors/page errors/page-level horizontal overflow,
exercises key interactions, downloads a CSV, and saves screenshots under
``docs/screenshots/``.

Playwright is QA-only and is intentionally not listed in requirements.txt.
Run from the project root with a Python environment that has Playwright and
Flask installed:

    .\.venv\Scripts\python.exe scripts\browser_qa.py
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import socket
import sys
import tempfile
import threading
import time
from datetime import date
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from werkzeug.serving import make_server

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
from app import create_app  # noqa: E402
from seed_demo import seed_demo_data  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402


def port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        return sock.connect_ex(("127.0.0.1", port)) != 0


def wait_for_server(url: str, timeout: float = 15.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, OSError, ValueError):
            pass
        time.sleep(0.15)
    raise RuntimeError(f"Server at {url} did not become ready.")


class ServerThread:
    def __init__(self, app, port: int):
        self.server = make_server("127.0.0.1", port, app, threaded=True)
        self.thread = threading.Thread(
            target=self.server.serve_forever, daemon=True
        )
        self.thread.start()

    def stop(self) -> None:
        self.server.shutdown()
        self.thread.join(timeout=5)


def screenshot(page, out_dir: Path, name: str, *, full_page: bool = True) -> None:
    page.screenshot(path=str(out_dir / name), full_page=full_page)


def visit(page, base_url: str, path: str, name: str, out_dir: Path) -> dict:
    response = page.goto(base_url + path, wait_until="networkidle", timeout=30000)
    if response is None or response.status != 200:
        raise AssertionError(f"{path} returned {getattr(response, 'status', None)}")
    if "Auspify Employees" not in page.title():
        raise AssertionError(f"{path} did not render the Task 04 application")
    overflow = page.evaluate(
        "Math.max(document.documentElement.scrollWidth, "
        "document.body.scrollWidth) - window.innerWidth"
    )
    if overflow > 1:
        raise AssertionError(f"{path} has page-level horizontal overflow: {overflow}px")
    screenshot(page, out_dir, name)
    return {"path": path, "name": name, "overflow": overflow}


def console_recorder(errors: list[str]):
    def _record(message) -> None:
        if message.type == "error":
            location = getattr(message, "location", {}) or {}
            errors.append(f"{message.text} [{location.get('url', '')}]")

    return _record


def assert_no_browser_errors(console_errors, page_errors, label: str) -> None:
    if console_errors or page_errors:
        details = []
        if console_errors:
            details.append("console: " + " | ".join(console_errors))
        if page_errors:
            details.append("page: " + " | ".join(page_errors))
        raise AssertionError(f"{label} browser errors -> " + " || ".join(details))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Task 04 browser QA.")
    parser.add_argument(
        "--out-dir",
        default=str(PROJECT_ROOT / "docs" / "screenshots"),
        help="Screenshot output directory.",
    )
    parser.add_argument("--demo-port", type=int, default=5058)
    parser.add_argument("--empty-port", type=int, default=5059)
    args = parser.parse_args()

    if not port_is_free(args.demo_port):
        raise SystemExit(f"Port {args.demo_port} is already in use.")
    if not port_is_free(args.empty_port):
        raise SystemExit(f"Port {args.empty_port} is already in use.")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="employee-qa-") as temp_dir:
        demo_app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "qa-demo",
                "DATABASE": str(Path(temp_dir) / "demo.db"),
            }
        )
        with demo_app.app_context():
            seed_demo_data()

        empty_app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "qa-empty",
                "DATABASE": str(Path(temp_dir) / "empty.db"),
            }
        )
        with empty_app.app_context():
            assert database.dashboard_stats()["total_employees"] == 0

        demo_server = ServerThread(demo_app, args.demo_port)
        empty_server = ServerThread(empty_app, args.empty_port)
        demo_base = f"http://127.0.0.1:{args.demo_port}"
        empty_base = f"http://127.0.0.1:{args.empty_port}"

        results: list[dict] = []
        try:
            wait_for_server(demo_base + "/")
            wait_for_server(empty_base + "/")

            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)

                # ----------------------------------------------------------
                # Desktop: 1440 x 900
                # ----------------------------------------------------------
                desktop = browser.new_context(viewport={"width": 1440, "height": 900})
                page = desktop.new_page()
                console_errors: list[str] = []
                page_errors: list[str] = []
                page.on("console", console_recorder(console_errors))
                page.on("pageerror", lambda error: page_errors.append(str(error)))

                results.append(visit(page, demo_base, "/", "dashboard.png", out_dir))
                assert page.locator(".stat-card").count() == 6
                assert page.locator(".dashboard-hero").count() == 1

                results.append(
                    visit(page, demo_base, "/employees", "employees.png", out_dir)
                )
                assert page.locator(".employee-table tbody tr").count() > 0
                assert page.locator(".pagination-bar").count() == 1
                table_state = page.evaluate(
                    """
                    () => {
                      const wrap = document.querySelector('.table-responsive');
                      const actions = document.querySelector(
                        '.employee-table tbody tr .table-actions'
                      );
                      const wrapRect = wrap.getBoundingClientRect();
                      const actionsRect = actions.getBoundingClientRect();
                      return {
                        scrollWidth: wrap.scrollWidth,
                        clientWidth: wrap.clientWidth,
                        actionsRight: actionsRect.right,
                        wrapRight: wrapRect.right
                      };
                    }
                    """
                )
                assert table_state["scrollWidth"] <= table_state["clientWidth"] + 1, (
                    "Employee table needs horizontal scrolling at 1440px: "
                    f"{table_state}"
                )
                assert table_state["actionsRight"] <= table_state["wrapRight"] + 1, (
                    "Employee row actions are clipped at 1440px: "
                    f"{table_state}"
                )

                # Search interaction.
                page.fill("#employeeSearch", "Engineering")
                page.press("#employeeSearch", "Enter")
                page.wait_for_load_state("networkidle")
                assert "q=Engineering" in page.url
                assert page.locator(".employee-table tbody tr").count() > 0
                page.goto(demo_base + "/employees", wait_until="networkidle")

                # Pagination interaction.
                page.locator('a.page-chip[href*="page=2"]').first.click()
                page.wait_for_load_state("networkidle")
                assert "page=2" in page.url
                assert "Showing 16–30" in page.inner_text(".pagination-meta")
                print("Search and pagination: PASS")
                page.goto(demo_base + "/employees", wait_until="networkidle")

                results.append(
                    visit(
                        page,
                        demo_base,
                        "/employees/add",
                        "add-employee.png",
                        out_dir,
                    )
                )
                assert page.locator("#employeeForm, form.app-card").count() >= 1
                assert page.locator('input[name="csrf_token"]').count() >= 1

                # Register an employee through the real form.
                page.fill("#first_name", "QA")
                page.fill("#last_name", "Browser")
                page.fill("#email", "qa.browser@example.com")
                page.fill("#phone", "+94 71 000 9999")
                page.fill("#address", "1 QA Lane, Colombo 03")
                page.select_option("#department_id", index=1)
                page.fill("#job_title", "QA Automation Specialist")
                page.select_option("#employment_type", "Full-Time")
                page.fill("#hire_date", date.today().isoformat())
                page.locator('form.app-card button[type="submit"]').click()
                page.wait_for_url(re.compile(r"/employees/\d+$"), timeout=10000)
                assert "was registered as EMP-0061" in page.inner_text(".flash-stack")
                assert "QA Browser" in page.inner_text(".page-head")

                # Edit the new employee.
                page.locator(".page-head-actions a", has_text="Edit").click()
                page.wait_for_url(re.compile(r"/employees/\d+/edit$"))
                page.fill("#job_title", "QA Automation Lead")
                page.locator('form.app-card button[type="submit"]').click()
                page.wait_for_url(re.compile(r"/employees/\d+$"))
                assert "QA Automation Lead" in page.inner_text(".page-head")
                assert "was updated" in page.inner_text(".flash-stack")

                # Delete the new employee through the confirmation modal.
                page.locator(".page-head-actions button", has_text="Delete").click()
                page.wait_for_selector("#deleteModal.show", timeout=5000)
                page.wait_for_timeout(400)
                page.locator("#deleteForm button[type='submit']").click()
                page.wait_for_url(re.compile(r"/employees$"))
                assert "was deleted" in page.inner_text(".flash-stack")
                page.goto(
                    demo_base + "/employees?q=qa.browser%40example.com",
                    wait_until="networkidle",
                )
                assert "No matching employees" in page.inner_text(".empty-state")
                page.goto(demo_base + "/employees", wait_until="networkidle")
                print("Employee registration, edit and delete: PASS")

                results.append(
                    visit(
                        page,
                        demo_base,
                        "/employees/1",
                        "employee-detail.png",
                        out_dir,
                    )
                )
                assert "Employee Profile" in page.inner_text(".topbar-title")

                results.append(
                    visit(
                        page,
                        demo_base,
                        "/employees/1/edit",
                        "edit-employee.png",
                        out_dir,
                    )
                )
                assert page.locator("#first_name").count() == 1

                results.append(
                    visit(
                        page,
                        demo_base,
                        "/departments",
                        "departments.png",
                        out_dir,
                    )
                )
                assert page.locator('input[name="csrf_token"]').count() >= 1
                department_table_state = page.evaluate(
                    """
                    () => {
                      const wrap = document.querySelector('.table-responsive');
                      const actions = document.querySelector(
                        '.departments-table tbody tr .table-actions'
                      );
                      const wrapRect = wrap.getBoundingClientRect();
                      const actionsRect = actions.getBoundingClientRect();
                      return {
                        scrollWidth: wrap.scrollWidth,
                        clientWidth: wrap.clientWidth,
                        actionsRight: actionsRect.right,
                        wrapRight: wrapRect.right
                      };
                    }
                    """
                )
                assert (
                    department_table_state["scrollWidth"]
                    <= department_table_state["clientWidth"] + 1
                ), f"Department table needs scrolling: {department_table_state}"
                assert (
                    department_table_state["actionsRight"]
                    <= department_table_state["wrapRight"] + 1
                ), f"Department row actions clipped: {department_table_state}"

                # Add and delete an empty department through the real form.
                page.fill("#department_code", "QAT")
                page.fill("#department_name", "QA Test Department")
                page.fill("#description", "Temporary department for browser QA.")
                page.get_by_role("button", name="Add department").click()
                page.wait_for_url(re.compile(r"/departments$"))
                assert "QA Test Department" in page.inner_text(".content")
                qa_row = page.locator("tr", has_text="QA Test Department")
                qa_row.locator("[data-delete-trigger]").click()
                page.wait_for_selector("#deleteModal.show", timeout=5000)
                page.wait_for_timeout(400)
                page.locator("#deleteForm button[type='submit']").click()
                page.wait_for_url(re.compile(r"/departments$"))
                assert "Department deleted successfully" in page.inner_text(
                    ".flash-stack"
                )
                assert "QA Test Department" not in page.inner_text(".content")
                print("Department add and delete: PASS")

                results.append(
                    visit(page, demo_base, "/reports", "reports.png", out_dir)
                )
                assert page.locator(".report-tab").count() == 7
                assert page.locator(".summary-tile").count() == 5
                report_table_state = page.evaluate(
                    """
                    () => {
                      const wrap = document.querySelector('.table-responsive');
                      return {
                        scrollWidth: wrap.scrollWidth,
                        clientWidth: wrap.clientWidth
                      };
                    }
                    """
                )
                assert (
                    report_table_state["scrollWidth"]
                    <= report_table_state["clientWidth"] + 1
                ), f"Report table needs scrolling at 1440px: {report_table_state}"

                results.append(
                    visit(
                        page,
                        demo_base,
                        "/reports?report=recently_joined",
                        "reports-recent.png",
                        out_dir,
                    )
                )

                # Report tab and filtered report.
                page.locator('a.report-tab[href*="report=department"]').click()
                page.wait_for_load_state("networkidle")
                assert "Department-wise Employee Report" in page.inner_text(
                    ".card-head"
                )
                screenshot(page, out_dir, "reports-department.png")
                results.append(
                    {
                        "path": "/reports?report=department",
                        "name": "reports-department.png",
                        "overflow": page.evaluate(
                            "Math.max(document.documentElement.scrollWidth, "
                            "document.body.scrollWidth) - window.innerWidth"
                        ),
                    }
                )

                # CSV download and content checks.
                page.goto(demo_base + "/reports", wait_until="networkidle")
                with page.expect_download() as download_info:
                    page.locator('a[href*="/reports/export"]').first.click()
                download = download_info.value
                csv_bytes = Path(download.path()).read_bytes()
                assert csv_bytes.startswith(b"\xef\xbb\xbf")
                parsed = list(
                    csv.reader(io.StringIO(csv_bytes.decode("utf-8-sig")))
                )
                assert parsed[0][:3] == ["Employee ID", "Employee", "Department"]
                assert len(parsed) == 61  # header + 60 demo employees
                print("CSV download and content: PASS")

                # Delete confirmation modal.
                page.goto(demo_base + "/employees", wait_until="networkidle")
                page.locator("[data-delete-trigger]").first.click()
                page.wait_for_selector("#deleteModal.show", timeout=5000)
                page.wait_for_timeout(400)
                assert page.locator("#deleteName").inner_text().strip() != ""
                screenshot(page, out_dir, "delete-confirmation.png", full_page=False)
                print("Delete confirmation modal: PASS")
                page.locator("#deleteModal .btn-light").first.click()
                page.wait_for_selector("#deleteModal", state="hidden", timeout=5000)

                assert_no_browser_errors(console_errors, page_errors, "desktop")
                desktop.close()

                # ----------------------------------------------------------
                # Tablet: 820 x 1000
                # ----------------------------------------------------------
                tablet = browser.new_context(viewport={"width": 820, "height": 1000})
                tablet_page = tablet.new_page()
                tablet_console: list[str] = []
                tablet_errors: list[str] = []
                tablet_page.on("console", console_recorder(tablet_console))
                tablet_page.on(
                    "pageerror", lambda error: tablet_errors.append(str(error))
                )

                results.append(
                    visit(
                        tablet_page,
                        demo_base,
                        "/",
                        "dashboard-tablet.png",
                        out_dir,
                    )
                )
                results.append(
                    visit(
                        tablet_page,
                        demo_base,
                        "/employees",
                        "employees-tablet.png",
                        out_dir,
                    )
                )
                results.append(
                    visit(
                        tablet_page,
                        demo_base,
                        "/reports",
                        "reports-tablet.png",
                        out_dir,
                    )
                )
                assert_no_browser_errors(tablet_console, tablet_errors, "tablet")
                tablet.close()

                # ----------------------------------------------------------
                # Mobile: 390 x 844
                # ----------------------------------------------------------
                mobile = browser.new_context(viewport={"width": 390, "height": 844})
                mobile_page = mobile.new_page()
                mobile_console: list[str] = []
                mobile_errors: list[str] = []
                mobile_page.on("console", console_recorder(mobile_console))
                mobile_page.on(
                    "pageerror", lambda error: mobile_errors.append(str(error))
                )

                results.append(
                    visit(mobile_page, demo_base, "/", "dashboard-mobile.png", out_dir)
                )
                mobile_page.locator("#sidebarToggle").click()
                mobile_page.wait_for_timeout(250)
                assert mobile_page.evaluate(
                    "document.body.classList.contains('sidebar-open')"
                )
                mobile_page.keyboard.press("Escape")
                mobile_page.wait_for_timeout(250)
                assert not mobile_page.evaluate(
                    "document.body.classList.contains('sidebar-open')"
                )
                print("Mobile navigation: PASS")

                results.append(
                    visit(
                        mobile_page,
                        demo_base,
                        "/employees",
                        "employees-mobile.png",
                        out_dir,
                    )
                )
                results.append(
                    visit(
                        mobile_page,
                        demo_base,
                        "/employees/add",
                        "add-employee-mobile.png",
                        out_dir,
                    )
                )
                results.append(
                    visit(
                        mobile_page,
                        demo_base,
                        "/reports",
                        "reports-mobile.png",
                        out_dir,
                    )
                )
                assert_no_browser_errors(mobile_console, mobile_errors, "mobile")
                mobile.close()

                # ----------------------------------------------------------
                # Empty database: 1440 x 900
                # ----------------------------------------------------------
                empty = browser.new_context(viewport={"width": 1440, "height": 900})
                empty_page = empty.new_page()
                empty_console: list[str] = []
                empty_errors: list[str] = []
                empty_page.on("console", console_recorder(empty_console))
                empty_page.on(
                    "pageerror", lambda error: empty_errors.append(str(error))
                )

                results.append(
                    visit(
                        empty_page,
                        empty_base,
                        "/",
                        "dashboard-empty.png",
                        out_dir,
                    )
                )
                assert "No employees yet" in empty_page.inner_text(".content")
                results.append(
                    visit(
                        empty_page,
                        empty_base,
                        "/employees",
                        "employees-empty.png",
                        out_dir,
                    )
                )
                assert "No employees registered yet" in empty_page.inner_text(
                    ".content"
                )
                assert_no_browser_errors(empty_console, empty_errors, "empty")
                empty.close()

                browser.close()
        finally:
            demo_server.stop()
            empty_server.stop()

        print("\nBrowser QA results")
        print(f"{'Screenshot':<30} {'Status':<8} Overflow")
        for result in results:
            print(
                f"{result['name']:<30} {'PASS':<8} "
                f"{result['overflow']}px"
            )
        print(f"\n{len(results)} page renders checked.")
        print("Console errors: 0 | Page errors: 0 | Page overflow: 0")
        print("Browser QA PASS")


if __name__ == "__main__":
    main()

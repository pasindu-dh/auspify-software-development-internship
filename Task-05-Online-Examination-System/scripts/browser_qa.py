r"""Browser QA and screenshot capture for the Online Examination System.

Starts a temporary demo-seeded Flask app, drives Chromium with Playwright,
checks console/page errors and horizontal overflow, exercises login, admin
pages, autosave, submission, result review, CSV download and a JavaScript
auto-submit, and saves screenshots under ``docs/screenshots/``.

Playwright is QA-only and is intentionally not listed in requirements.txt.
Run from the project root with a Python environment that has Playwright and
Flask installed:

    .\.venv\Scripts\python.exe scripts\browser_qa.py
"""

from __future__ import annotations

import argparse
import os
import re
import socket
import sys
import tempfile
import threading
import time
from datetime import timedelta
from pathlib import Path
from urllib.request import urlopen

from werkzeug.serving import make_server

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import database  # noqa: E402
from app import create_app  # noqa: E402
from seed_demo import seed_demo_data  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

ADMIN_EMAIL = "admin@auspify.test"
ADMIN_PASSWORD = "Admin@12345"
STUDENT_EMAIL = "hasini.karunaratne@student.test"
STUDENT_PASSWORD = "Student@12345"
AUTO_STUDENT_EMAIL = "kasun.fernando@student.test"


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def chromium_executable() -> str | None:
    """Use an installed Chromium if the Python Playwright revision differs."""
    cache = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    candidates = sorted(
        cache.glob("chromium_headless_shell-*/*/chrome-headless-shell.exe"),
        reverse=True,
    ) + sorted(cache.glob("chromium-*/*/chrome.exe"), reverse=True)
    return str(candidates[0]) if candidates else None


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


def wait_for_server(url: str, timeout: float = 20.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except Exception:
            pass
        time.sleep(0.15)
    raise RuntimeError(f"Server at {url} did not become ready.")


class BrowserErrors:
    def __init__(self, page, label: str):
        self.label = label
        self.console: list[str] = []
        self.page: list[str] = []
        page.on("console", self._console)
        page.on("pageerror", lambda error: self.page.append(str(error)))

    def _console(self, message) -> None:
        if message.type == "error":
            self.console.append(message.text)

    def assert_clean(self) -> None:
        if self.console or self.page:
            raise AssertionError(
                f"{self.label} browser errors -> console: {self.console} "
                f"page: {self.page}"
            )


def check_overflow(page, label: str) -> None:
    overflow = page.evaluate(
        "Math.max(document.documentElement.scrollWidth, "
        "document.body.scrollWidth) - window.innerWidth"
    )
    if overflow > 1:
        raise AssertionError(f"{label} has {overflow}px horizontal overflow")


def screenshot(page, out_dir: Path, name: str, full_page: bool = True) -> None:
    page.screenshot(path=str(out_dir / name), full_page=full_page)


def visit(page, base: str, path: str, name: str, out_dir: Path, expect: str | None = None) -> None:
    response = page.goto(base + path, wait_until="networkidle", timeout=40000)
    if response is None or response.status != 200:
        raise AssertionError(f"{path} returned {getattr(response, 'status', None)}")
    if "Auspify Exams" not in page.title():
        raise AssertionError(f"{path} did not render Auspify Exams")
    if expect and expect not in page.content():
        raise AssertionError(f"{path} did not contain {expect!r}")
    check_overflow(page, path)
    screenshot(page, out_dir, name)


def login(page, base: str, email: str, password: str) -> None:
    page.goto(base + "/login", wait_until="networkidle", timeout=40000)
    page.fill("#email", email)
    page.fill("#password", password)
    page.locator('button[type="submit"]').click()
    page.wait_for_url(re.compile(r"/$"), timeout=20000)
    page.wait_for_load_state("networkidle")


def set_viewport(page, width: int, height: int, label: str) -> None:
    page.set_viewport_size({"width": width, "height": height})
    page.wait_for_timeout(250)
    check_overflow(page, label)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Task 05 browser QA.")
    parser.add_argument(
        "--out-dir",
        default=str(PROJECT_ROOT / "docs" / "screenshots"),
        help="Screenshot output directory.",
    )
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()

    port = args.port or free_port()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="exam-qa-") as temp_dir:
        app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "qa-demo",
                "DATABASE": str(Path(temp_dir) / "demo.db"),
            }
        )
        with app.app_context():
            seed_demo_data()
            python_exam = database.get_exam_by_title(
                "Python Programming Fundamentals"
            )
            web_exam = database.get_exam_by_title(
                "Web Development Essentials"
            )
            draft_exam = database.get_exam_by_title(
                "Advanced Flask API Design"
            )
            draft_question = database.list_questions(int(draft_exam["id"]))[0]
            python_questions = database.list_questions(int(python_exam["id"]))
            python_answers = {
                int(question["id"]): question["correct_option"]
                for question in python_questions
            }

        server = ServerThread(app, port)
        base = f"http://127.0.0.1:{port}"
        summary: list[str] = []
        try:
            wait_for_server(base + "/login")
            with sync_playwright() as playwright:
                executable = chromium_executable()
                browser = playwright.chromium.launch(
                    headless=True,
                    executable_path=executable,
                )

                # ------------------------------------------------------
                # Public pages
                # ------------------------------------------------------
                public_context = browser.new_context(viewport={"width": 1440, "height": 900})
                public_page = public_context.new_page()
                public_errors = BrowserErrors(public_page, "public pages")
                public_page.goto(base + "/login", wait_until="networkidle", timeout=40000)
                screenshot(public_page, out_dir, "login.png")
                check_overflow(public_page, "login")
                public_page.goto(base + "/register", wait_until="networkidle", timeout=40000)
                screenshot(public_page, out_dir, "register.png")
                check_overflow(public_page, "register")
                public_errors.assert_clean()
                public_context.close()

                # ------------------------------------------------------
                # Administrator
                # ------------------------------------------------------
                admin_context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
                admin_page = admin_context.new_page()
                admin_errors = BrowserErrors(admin_page, "admin pages")
                login(admin_page, base, ADMIN_EMAIL, ADMIN_PASSWORD)

                visit(admin_page, base, "/", "admin-dashboard.png", out_dir, "Examination control centre")
                visit(admin_page, base, "/admin/exams", "admin-exams.png", out_dir, "Examination management")
                visit(
                    admin_page,
                    base,
                    f"/admin/exams/{draft_exam['id']}",
                    "admin-exam-detail.png",
                    out_dir,
                    "Question preview",
                )
                visit(
                    admin_page,
                    base,
                    f"/admin/exams/{draft_exam['id']}/edit",
                    "admin-exam-form.png",
                    out_dir,
                    "Scheduling",
                )
                visit(
                    admin_page,
                    base,
                    f"/admin/exams/{draft_exam['id']}/questions",
                    "admin-questions.png",
                    out_dir,
                    "Questions in order",
                )
                visit(
                    admin_page,
                    base,
                    f"/admin/exams/{draft_exam['id']}/questions/{draft_question['id']}/edit",
                    "admin-question-form.png",
                    out_dir,
                    "Marking and order",
                )
                visit(admin_page, base, "/admin/results", "admin-results.png", out_dir, "Examination results")

                with admin_page.expect_download(timeout=20000) as download_info:
                    admin_page.locator('a:has-text("Export CSV")').click()
                download = download_info.value
                if "exam_results_" not in download.suggested_filename:
                    raise AssertionError(f"Unexpected CSV filename: {download.suggested_filename}")
                summary.append(f"CSV download: {download.suggested_filename}")

                set_viewport(admin_page, 820, 1000, "admin dashboard tablet")
                admin_page.goto(base + "/", wait_until="networkidle")
                screenshot(admin_page, out_dir, "admin-dashboard-tablet.png")
                set_viewport(admin_page, 390, 844, "admin dashboard mobile")
                admin_page.goto(base + "/", wait_until="networkidle")
                screenshot(admin_page, out_dir, "admin-dashboard-mobile.png")
                admin_errors.assert_clean()
                admin_context.close()

                # ------------------------------------------------------
                # Student: browse, attempt, autosave, submit, result
                # ------------------------------------------------------
                student_context = browser.new_context(viewport={"width": 1440, "height": 900})
                student_page = student_context.new_page()
                student_errors = BrowserErrors(student_page, "student pages")
                login(student_page, base, STUDENT_EMAIL, STUDENT_PASSWORD)

                visit(student_page, base, "/", "student-dashboard.png", out_dir, "Student examination workspace")
                visit(student_page, base, "/exams", "student-exams.png", out_dir, "Choose an examination")
                visit(
                    student_page,
                    base,
                    f"/exams/{python_exam['id']}",
                    "exam-detail.png",
                    out_dir,
                    "Before you begin",
                )

                student_page.locator('button:has-text("Start examination")').click()
                student_page.wait_for_url(re.compile(r"/attempts/\d+$"), timeout=20000)
                student_page.wait_for_load_state("networkidle")
                attempt_url = student_page.url
                attempt_id = int(re.search(r"/attempts/(\d+)", attempt_url).group(1))
                student_page.evaluate("window.scrollTo(0, 0)")
                student_page.wait_for_timeout(200)
                screenshot(student_page, out_dir, "attempt-desktop.png")
                check_overflow(student_page, "attempt desktop")

                for question in python_questions:
                    qid = int(question["id"])
                    correct = python_answers[qid]
                    student_page.locator(
                        f'label[for="q{qid}-{correct}"]'
                    ).click()
                student_page.wait_for_selector(
                    "#autosaveStatus.saved", timeout=15000
                )
                student_page.evaluate("window.scrollTo(0, 0)")
                student_page.wait_for_timeout(200)
                screenshot(student_page, out_dir, "attempt-autosave.png")

                set_viewport(student_page, 820, 1000, "attempt tablet")
                student_page.evaluate("window.scrollTo(0, 0)")
                student_page.wait_for_timeout(150)
                screenshot(student_page, out_dir, "attempt-tablet.png")
                set_viewport(student_page, 390, 844, "attempt mobile")
                student_page.evaluate("window.scrollTo(0, 0)")
                student_page.wait_for_timeout(150)
                screenshot(student_page, out_dir, "attempt-mobile.png")
                set_viewport(student_page, 1440, 900, "attempt desktop")
                student_page.evaluate("window.scrollTo(0, 0)")

                student_page.locator("#examSubmitBtn").click()
                student_page.wait_for_selector("#submitExamModal.show", timeout=10000)
                student_page.locator("#confirmSubmitBtn").click()
                student_page.wait_for_url(
                    re.compile(r"/attempts/\d+/result$"), timeout=20000
                )
                student_page.wait_for_load_state("networkidle")
                screenshot(student_page, out_dir, "result.png")
                check_overflow(student_page, "result")
                visit(student_page, base, "/history", "student-history.png", out_dir, "Performance history")
                student_errors.assert_clean()

                # The intentional 403 itself logs a browser resource error, so
                # check normal pages above and capture this one afterwards.
                student_page.goto(base + "/admin/exams", wait_until="networkidle")
                if "Access denied" not in student_page.content():
                    raise AssertionError("Student did not receive a 403 page")
                screenshot(student_page, out_dir, "error-403.png")
                student_context.close()

                # ------------------------------------------------------
                # JavaScript auto-submit with a server-expired attempt
                # ------------------------------------------------------
                auto_context = browser.new_context(viewport={"width": 1440, "height": 900})
                auto_page = auto_context.new_page()
                auto_errors = BrowserErrors(auto_page, "auto-submit")
                login(auto_page, base, AUTO_STUDENT_EMAIL, STUDENT_PASSWORD)
                auto_page.goto(
                    base + f"/exams/{web_exam['id']}",
                    wait_until="networkidle",
                )
                auto_page.clock.install()
                auto_page.locator('button:has-text("Start examination")').click()
                auto_page.wait_for_url(re.compile(r"/attempts/\d+$"), timeout=20000)
                auto_page.wait_for_load_state("networkidle")
                auto_attempt_id = int(
                    re.search(r"/attempts/(\d+)", auto_page.url).group(1)
                )
                with app.app_context():
                    now = database.utc_now()
                    database.get_db().execute(
                        """
                        UPDATE attempts
                        SET started_at = ?, expires_at = ?
                        WHERE id = ?
                        """,
                        (
                            database.format_utc(now - timedelta(minutes=40)),
                            database.format_utc(now - timedelta(minutes=1)),
                            auto_attempt_id,
                        ),
                    )
                    database.get_db().commit()
                auto_page.clock.fast_forward("31:00")
                auto_page.wait_for_url(
                    re.compile(r"/attempts/\d+/result$"), timeout=20000
                )
                auto_page.wait_for_load_state("networkidle")
                if "Auto-submitted" not in auto_page.content():
                    raise AssertionError("Auto-submit result did not show Auto-submitted")
                summary.append(f"Auto-submit attempt: {auto_attempt_id}")
                auto_errors.assert_clean()
                auto_context.close()

                browser.close()
        finally:
            server.stop()

        summary.append("Browser QA: PASS")
        for line in summary:
            print(line)
        print(f"Screenshots written to {out_dir}")


if __name__ == "__main__":
    main()

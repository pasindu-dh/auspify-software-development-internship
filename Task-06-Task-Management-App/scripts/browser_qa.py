r"""Browser QA and screenshot capture for the Auspify Task Management App.

Starts a temporary demo-seeded Flask app, drives Chromium with Playwright,
checks console/page errors and horizontal overflow, exercises authentication,
task and project workflows, reports and CSV export, and saves screenshots under
``docs/screenshots/``.

Playwright is QA-only and is intentionally not listed in requirements.txt.
Run from the project root with a Python environment that has Playwright and
Flask installed:

    .\.venv\Scripts\python.exe scripts\browser_qa.py
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.request import urlopen

from werkzeug.serving import make_server

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import seed_demo  # noqa: E402
from app import create_app  # noqa: E402

from playwright.sync_api import sync_playwright  # noqa: E402

SCREENSHOT_DIR = PROJECT_ROOT / "docs" / "screenshots"
IGNORED_CONSOLE_HOSTS = (
    "cdn.jsdelivr.net",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
)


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
        self.ignored: list[str] = []
        page.on("console", self._console)
        page.on("pageerror", lambda error: self.page.append(str(error)))

    def _console(self, message) -> None:
        if message.type != "error":
            return
        if any(host in message.text for host in IGNORED_CONSOLE_HOSTS):
            self.ignored.append(message.text)
            return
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


def screenshot(page, name: str, full_page: bool = True) -> None:
    page.screenshot(path=str(SCREENSHOT_DIR / name), full_page=full_page)
    print(f"  screenshot: {name}")


def login(page, base_url: str) -> None:
    page.goto(f"{base_url}/login")
    page.fill("#email", seed_demo.DEMO_EMAIL)
    page.fill("#password", seed_demo.DEMO_PASSWORD)
    page.click("button.auth-submit")
    page.wait_for_selector(".dashboard-hero")


def exercise_desktop(page, base_url: str) -> None:
    login(page, base_url)
    check_overflow(page, "desktop dashboard")
    screenshot(page, "dashboard-desktop.png")

    page.goto(f"{base_url}/tasks")
    page.wait_for_selector(".task-list")
    check_overflow(page, "desktop task list")
    screenshot(page, "tasks-desktop.png")

    page.locator(".task-title").first.click()
    page.wait_for_selector(".detail-title")
    check_overflow(page, "desktop task detail")
    screenshot(page, "task-detail.png")

    page.goto(f"{base_url}/tasks/add")
    page.fill("#title", "QA browser task")
    page.fill("#description", "Created by the Playwright QA run.")
    page.select_option("#priority", "high")
    page.fill("#due_date", "2026-12-31")
    screenshot(page, "task-form.png")
    page.click("form.form-body button[type='submit']")
    page.wait_for_selector(".detail-title")
    assert "QA browser task" in page.text_content(".detail-title")

    page.locator("form[action$='/complete'] button").click()
    page.wait_for_selector(".app-alert")
    assert "Task marked as complete." in page.text_content(".app-alert")

    page.goto(f"{base_url}/projects")
    page.wait_for_selector(".project-grid")
    check_overflow(page, "desktop projects")
    screenshot(page, "projects-desktop.png")

    page.goto(f"{base_url}/projects/add")
    page.fill("#name", "QA project")
    page.fill("#description", "Created by browser QA.")
    page.click("form.form-body button[type='submit']")
    page.wait_for_selector(".project-grid")
    assert "QA project" in page.text_content(".project-grid")

    page.goto(f"{base_url}/reports")
    page.wait_for_selector("#weeklyChart")
    page.wait_for_timeout(1200)  # let Chart.js finish its enter animation
    check_overflow(page, "desktop reports")
    screenshot(page, "reports-desktop.png")

    with page.expect_download() as download_info:
        page.locator("a[href*='export.csv']").first.click()
    download = download_info.value
    assert download.suggested_filename.endswith(".csv")
    print(f"  download: {download.suggested_filename}")


def exercise_tablet(page, base_url: str) -> None:
    login(page, base_url)
    check_overflow(page, "tablet dashboard")
    screenshot(page, "dashboard-tablet.png")

    page.goto(f"{base_url}/tasks")
    page.wait_for_selector(".task-list")
    check_overflow(page, "tablet task list")
    screenshot(page, "tasks-tablet.png")

    page.goto(f"{base_url}/reports")
    page.wait_for_selector("#weeklyChart")
    page.wait_for_timeout(1200)
    check_overflow(page, "tablet reports")
    screenshot(page, "reports-tablet.png")


def exercise_mobile(page, base_url: str) -> None:
    login(page, base_url)
    check_overflow(page, "mobile dashboard")
    screenshot(page, "dashboard-mobile.png")

    page.goto(f"{base_url}/tasks")
    page.wait_for_selector(".task-list")
    check_overflow(page, "mobile task list")
    screenshot(page, "tasks-mobile.png")

    page.locator(".task-title").first.click()
    page.wait_for_selector(".detail-title")
    check_overflow(page, "mobile task detail")
    screenshot(page, "task-detail-mobile.png")

    page.goto(f"{base_url}/tasks/add")
    page.wait_for_selector("#title")
    check_overflow(page, "mobile task form")
    screenshot(page, "task-form-mobile.png")

    page.goto(f"{base_url}/reports")
    page.wait_for_selector("#weeklyChart")
    page.wait_for_timeout(1200)
    check_overflow(page, "mobile reports")
    screenshot(page, "reports-mobile.png")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run browser QA for Auspify Tasks.")
    parser.add_argument(
        "--keep-screenshots",
        action="store_true",
        help="Keep existing screenshots (they are overwritten by default).",
    )
    args = parser.parse_args()

    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    if not args.keep_screenshots:
        for old in SCREENSHOT_DIR.glob("*.png"):
            old.unlink()

    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "browser-qa-secret",
            "DATABASE": os.path.join(
                tempfile.mkdtemp(prefix="tasks-browser-qa-"), "qa.db"
            ),
        }
    )
    seed_demo.seed(app=app, reset=True)

    port = free_port()
    server = ServerThread(app, port)
    base_url = f"http://127.0.0.1:{port}"
    try:
        wait_for_server(f"{base_url}/login")
        with sync_playwright() as playwright:
            launch_options = {"headless": True}
            executable = chromium_executable()
            if executable:
                launch_options["executable_path"] = executable
            browser = playwright.chromium.launch(**launch_options)
            try:
                viewports = {
                    "desktop": (1440, 900),
                    "tablet": (820, 1000),
                    "mobile": (390, 844),
                }
                for label, (width, height) in viewports.items():
                    print(f"Running {label} viewport ({width}x{height})")
                    page = browser.new_page(viewport={"width": width, "height": height})
                    errors = BrowserErrors(page, label)
                    try:
                        if label == "desktop":
                            exercise_desktop(page, base_url)
                        elif label == "tablet":
                            exercise_tablet(page, base_url)
                        else:
                            exercise_mobile(page, base_url)
                        errors.assert_clean()
                        if errors.ignored:
                            print(f"  external CDN warnings: {len(errors.ignored)}")
                    finally:
                        page.close()

                # The error page is checked separately: a 404 document
                # intentionally produces one browser console resource error.
                error_page = browser.new_page(
                    viewport={"width": 1440, "height": 900}
                )
                try:
                    error_page.goto(f"{base_url}/missing-page")
                    error_page.wait_for_selector(".error-page")
                    check_overflow(error_page, "desktop 404")
                    screenshot(error_page, "error-404.png")
                finally:
                    error_page.close()
                print("\nBrowser QA PASS")
                print(f"Screenshots: {SCREENSHOT_DIR}")
            finally:
                browser.close()
    finally:
        server.stop()


if __name__ == "__main__":
    main()

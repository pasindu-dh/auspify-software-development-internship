"""Pure validation helpers for the Auspify Task Management App.

Nothing here imports Flask or SQLite. Functions normalise form strings, return
field -> message validation maps, and convert values into typed payloads.

Database uniqueness, ownership and record existence live in ``database.py``.
"""

from __future__ import annotations

import re
from datetime import date

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128
NAME_MIN_LENGTH = 2
NAME_MAX_LENGTH = 100
EMAIL_MAX_LENGTH = 120
TITLE_MAX_LENGTH = 120
DESCRIPTION_MAX_LENGTH = 2000
PROJECT_NAME_MAX_LENGTH = 60
PROJECT_DESCRIPTION_MAX_LENGTH = 500

PRIORITIES = ("low", "medium", "high")
STATUSES = ("todo", "in_progress", "completed")
DUE_FILTERS = ("overdue", "today", "week", "none", "has")
TASK_SORT_KEYS = ("due", "priority", "created", "updated", "title", "status")
PER_PAGE_OPTIONS = (10, 15, 25, 50)
PROJECT_COLORS = (
    "#2563eb",
    "#0ea5e9",
    "#12b76a",
    "#f59e0b",
    "#ef4444",
    "#8b5cf6",
    "#ec4899",
    "#14b8a6",
)
DEFAULT_PROJECT_COLOR = PROJECT_COLORS[0]


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def collapse_whitespace(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def parse_int(value, minimum: int | None = None, maximum: int | None = None):
    text = str(value if value is not None else "").strip()
    if not text:
        return None
    try:
        number = int(text)
    except (TypeError, ValueError):
        return None
    if minimum is not None and number < minimum:
        return None
    if maximum is not None and number > maximum:
        return None
    return number


def parse_iso_date(value: str | None) -> date | None:
    text = (value or "").strip()
    if not ISO_DATE_PATTERN.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------

def blank_login_form() -> dict[str, str]:
    return {"email": "", "password": "", "next": ""}


def extract_login_form(form) -> dict[str, str]:
    return {
        "email": (form.get("email") or "").strip().lower(),
        "password": form.get("password") or "",
        "next": (form.get("next") or "").strip(),
    }


def validate_login(data: dict[str, str]) -> dict[str, str]:
    errors: dict[str, str] = {}
    email = (data.get("email") or "").strip()
    if not email:
        errors["email"] = "Email address is required."
    elif not EMAIL_PATTERN.fullmatch(email):
        errors["email"] = "Enter a valid email address."
    if not (data.get("password") or ""):
        errors["password"] = "Password is required."
    return errors


def blank_registration_form() -> dict[str, str]:
    return {
        "full_name": "",
        "email": "",
        "password": "",
        "confirm_password": "",
    }


def extract_registration_form(form) -> dict[str, str]:
    return {
        "full_name": collapse_whitespace(form.get("full_name")),
        "email": (form.get("email") or "").strip().lower(),
        "password": form.get("password") or "",
        "confirm_password": form.get("confirm_password") or "",
    }


def validate_registration(data: dict[str, str]) -> dict[str, str]:
    errors: dict[str, str] = {}
    full_name = (data.get("full_name") or "").strip()
    if not full_name:
        errors["full_name"] = "Full name is required."
    elif len(full_name) < NAME_MIN_LENGTH:
        errors["full_name"] = (
            f"Full name must be at least {NAME_MIN_LENGTH} characters."
        )
    elif len(full_name) > NAME_MAX_LENGTH:
        errors["full_name"] = (
            f"Full name must be {NAME_MAX_LENGTH} characters or fewer."
        )

    email = (data.get("email") or "").strip()
    if not email:
        errors["email"] = "Email address is required."
    elif len(email) > EMAIL_MAX_LENGTH:
        errors["email"] = (
            f"Email address must be {EMAIL_MAX_LENGTH} characters or fewer."
        )
    elif not EMAIL_PATTERN.fullmatch(email):
        errors["email"] = "Enter a valid email address."

    password = data.get("password") or ""
    if not password:
        errors["password"] = "Password is required."
    elif len(password) < PASSWORD_MIN_LENGTH:
        errors["password"] = (
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters."
        )
    elif len(password) > PASSWORD_MAX_LENGTH:
        errors["password"] = (
            f"Password must be {PASSWORD_MAX_LENGTH} characters or fewer."
        )
    elif not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        errors["password"] = (
            "Password must include at least one letter and one number."
        )

    confirm = data.get("confirm_password") or ""
    if not confirm:
        errors["confirm_password"] = "Please confirm your password."
    elif confirm != password:
        errors["confirm_password"] = "Passwords do not match."

    return errors


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

def blank_task_form() -> dict[str, str]:
    return {
        "title": "",
        "description": "",
        "project_id": "",
        "priority": "medium",
        "status": "todo",
        "due_date": "",
    }


def extract_task_form(form) -> dict[str, str]:
    return {
        "title": collapse_whitespace(form.get("title")),
        "description": (form.get("description") or "").strip(),
        "project_id": (form.get("project_id") or "").strip(),
        "priority": (form.get("priority") or "").strip().lower(),
        "status": (form.get("status") or "").strip().lower(),
        "due_date": (form.get("due_date") or "").strip(),
    }


def validate_task(
    data: dict[str, str], project_ids: set[int] | None = None
) -> dict[str, str]:
    errors: dict[str, str] = {}

    title = (data.get("title") or "").strip()
    if not title:
        errors["title"] = "Task title is required."
    elif len(title) > TITLE_MAX_LENGTH:
        errors["title"] = (
            f"Task title must be {TITLE_MAX_LENGTH} characters or fewer."
        )

    description = (data.get("description") or "").strip()
    if len(description) > DESCRIPTION_MAX_LENGTH:
        errors["description"] = (
            f"Description must be {DESCRIPTION_MAX_LENGTH:,} characters or fewer."
        )

    project_value = (data.get("project_id") or "").strip()
    if project_value:
        project_id = parse_int(project_value, minimum=1)
        if project_id is None:
            errors["project_id"] = "Choose a valid project."
        elif project_ids is not None and project_id not in project_ids:
            errors["project_id"] = "Choose one of your own projects."

    priority = (data.get("priority") or "").strip().lower()
    if priority not in PRIORITIES:
        errors["priority"] = "Choose a valid priority."

    status = (data.get("status") or "").strip().lower()
    if status not in STATUSES:
        errors["status"] = "Choose a valid status."

    due_text = (data.get("due_date") or "").strip()
    if due_text and parse_iso_date(due_text) is None:
        errors["due_date"] = "Enter a valid due date."

    return errors


def task_payload(data: dict[str, str]) -> dict:
    project_value = (data.get("project_id") or "").strip()
    return {
        "title": (data.get("title") or "").strip(),
        "description": (data.get("description") or "").strip(),
        "project_id": int(project_value) if project_value else None,
        "priority": (data.get("priority") or "medium").strip().lower(),
        "status": (data.get("status") or "todo").strip().lower(),
        "due_date": (data.get("due_date") or "").strip() or None,
    }


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------

def blank_project_form() -> dict[str, str]:
    return {
        "name": "",
        "description": "",
        "color": DEFAULT_PROJECT_COLOR,
    }


def extract_project_form(form) -> dict[str, str]:
    return {
        "name": collapse_whitespace(form.get("name")),
        "description": (form.get("description") or "").strip(),
        "color": (form.get("color") or "").strip(),
    }


def validate_project(data: dict[str, str]) -> dict[str, str]:
    errors: dict[str, str] = {}
    name = (data.get("name") or "").strip()
    if not name:
        errors["name"] = "Project name is required."
    elif len(name) > PROJECT_NAME_MAX_LENGTH:
        errors["name"] = (
            f"Project name must be {PROJECT_NAME_MAX_LENGTH} characters or fewer."
        )

    description = (data.get("description") or "").strip()
    if len(description) > PROJECT_DESCRIPTION_MAX_LENGTH:
        errors["description"] = (
            "Description must be "
            f"{PROJECT_DESCRIPTION_MAX_LENGTH:,} characters or fewer."
        )

    color = (data.get("color") or "").strip()
    if color and not COLOR_PATTERN.fullmatch(color):
        errors["color"] = "Choose a valid project colour."

    return errors


def project_payload(data: dict[str, str]) -> dict:
    color = (data.get("color") or "").strip().lower()
    return {
        "name": (data.get("name") or "").strip(),
        "description": (data.get("description") or "").strip(),
        "color": color or DEFAULT_PROJECT_COLOR,
    }


# ---------------------------------------------------------------------------
# Task filters
# ---------------------------------------------------------------------------

def parse_task_filters(args) -> dict:
    """Sanitise list/search/filter/sort/pagination query parameters.

    Invalid values fall back to safe defaults rather than producing a 400.
    Filters are user convenience; an unknown value should not break a page.
    """
    q = (args.get("q") or "").strip()[:100]
    status = (args.get("status") or "").strip().lower()
    priority = (args.get("priority") or "").strip().lower()
    due = (args.get("due") or "").strip().lower()
    project_id = parse_int(args.get("project_id"), minimum=1)
    sort = (args.get("sort") or "due").strip().lower()
    direction = (args.get("direction") or "asc").strip().lower()
    page = parse_int(args.get("page"), minimum=1) or 1
    per_page = parse_int(args.get("per_page"))

    return {
        "filters": {
            "q": q,
            "status": status if status in STATUSES else "",
            "priority": priority if priority in PRIORITIES else "",
            "project_id": project_id,
            "due": due if due in DUE_FILTERS else "",
        },
        "sort": sort if sort in TASK_SORT_KEYS else "due",
        "direction": direction if direction in ("asc", "desc") else "asc",
        "page": page,
        "per_page": per_page if per_page in PER_PAGE_OPTIONS else 15,
    }


def has_active_filters(filters: dict) -> bool:
    return any(
        filters.get(key)
        for key in ("q", "status", "priority", "project_id", "due")
    )

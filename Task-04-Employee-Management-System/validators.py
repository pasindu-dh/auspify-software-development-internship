"""Pure validation helpers for the Employee Management System.

Nothing here imports Flask or SQLite.  Functions normalise form strings,
return field -> message validation maps, and convert values to typed payloads.
Database uniqueness and relationship checks live in ``database.py``.
"""

from __future__ import annotations

import re
from datetime import date

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_PATTERN = re.compile(r"^\+?[0-9 ()\-.]{7,20}$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DEPARTMENT_CODE_PATTERN = re.compile(r"^[A-Z][A-Z0-9-]{1,11}$")

EMPLOYEE_FORM_FIELDS = (
    "first_name",
    "last_name",
    "email",
    "phone",
    "gender",
    "date_of_birth",
    "address",
    "department_id",
    "job_title",
    "employment_type",
    "hire_date",
    "employment_status",
    "emergency_contact",
    "emergency_phone",
    "notes",
)
DEPARTMENT_FORM_FIELDS = ("department_code", "department_name", "description")

GENDERS = ("Male", "Female", "Other")
EMPLOYMENT_TYPES = ("Full-Time", "Part-Time", "Contract")
EMPLOYMENT_STATUSES = ("Active", "Inactive", "On Leave")
EMPLOYEE_SORT_KEYS = {
    "name",
    "code",
    "email",
    "department",
    "job_title",
    "type",
    "hire_date",
    "status",
    "created",
}
PER_PAGE_OPTIONS = (10, 15, 25, 50)


def collapse_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def _optional(value: str | None) -> str | None:
    text = (value or "").strip()
    return text or None


def parse_iso_date(value: str | None) -> date | None:
    text = (value or "").strip()
    if not ISO_DATE_PATTERN.fullmatch(text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def normalise_date_filter(value: str | None) -> str | None:
    parsed = parse_iso_date(value)
    return parsed.isoformat() if parsed else None


def normalise_department_code(value: str | None) -> str:
    return (value or "").strip().upper()


def _is_valid_phone(value: str) -> bool:
    text = (value or "").strip()
    digits = re.sub(r"\D", "", text)
    return bool(PHONE_PATTERN.fullmatch(text)) and 7 <= len(digits) <= 15


def _age_on(date_of_birth: date, on_date: date) -> int:
    return (
        on_date.year
        - date_of_birth.year
        - ((on_date.month, on_date.day) < (date_of_birth.month, date_of_birth.day))
    )


# ---------------------------------------------------------------------------
# Employees
# ---------------------------------------------------------------------------

def extract_employee_form(form) -> dict[str, str]:
    data = {
        field: (form.get(field) or "").strip() for field in EMPLOYEE_FORM_FIELDS
    }
    for field in (
        "first_name",
        "last_name",
        "address",
        "job_title",
        "emergency_contact",
    ):
        data[field] = collapse_whitespace(data[field])
    data["email"] = data["email"].lower()
    data["phone"] = collapse_whitespace(data["phone"])
    data["emergency_phone"] = collapse_whitespace(data["emergency_phone"])
    data["notes"] = data["notes"].strip()
    return data


def validate_employee(
    data: dict[str, str], today: date | None = None
) -> dict[str, str]:
    errors: dict[str, str] = {}
    today = today or date.today()

    first_name = data.get("first_name", "")
    if not first_name:
        errors["first_name"] = "First name is required."
    elif len(first_name) > 50:
        errors["first_name"] = "First name must be 50 characters or fewer."

    last_name = data.get("last_name", "")
    if not last_name:
        errors["last_name"] = "Last name is required."
    elif len(last_name) > 50:
        errors["last_name"] = "Last name must be 50 characters or fewer."

    email = data.get("email", "")
    if not email:
        errors["email"] = "Email address is required."
    elif len(email) > 120:
        errors["email"] = "Email address must be 120 characters or fewer."
    elif not EMAIL_PATTERN.fullmatch(email):
        errors["email"] = "Enter a valid email address."

    phone = data.get("phone", "")
    if not phone:
        errors["phone"] = "Phone number is required."
    elif not _is_valid_phone(phone):
        errors["phone"] = "Enter a valid phone number (7–15 digits)."

    gender = data.get("gender", "")
    if gender and gender not in GENDERS:
        errors["gender"] = "Select a valid gender."

    date_of_birth = None
    date_of_birth_text = data.get("date_of_birth", "")
    if date_of_birth_text:
        date_of_birth = parse_iso_date(date_of_birth_text)
        if date_of_birth is None:
            errors["date_of_birth"] = "Enter a valid date of birth."
        elif date_of_birth > today:
            errors["date_of_birth"] = "Date of birth cannot be in the future."
        elif date_of_birth < date(1900, 1, 1):
            errors["date_of_birth"] = "Date of birth cannot be before 1900."

    address = data.get("address", "")
    if not address:
        errors["address"] = "Address is required."
    elif len(address) > 255:
        errors["address"] = "Address must be 255 characters or fewer."

    department_id = data.get("department_id", "")
    if not department_id:
        errors["department_id"] = "Select a department."
    elif not department_id.isdigit() or int(department_id) < 1:
        errors["department_id"] = "Select a valid department."

    job_title = data.get("job_title", "")
    if not job_title:
        errors["job_title"] = "Job title is required."
    elif len(job_title) < 2:
        errors["job_title"] = "Job title must be at least 2 characters."
    elif len(job_title) > 100:
        errors["job_title"] = "Job title must be 100 characters or fewer."

    employment_type = data.get("employment_type", "")
    if not employment_type:
        errors["employment_type"] = "Select an employment type."
    elif employment_type not in EMPLOYMENT_TYPES:
        errors["employment_type"] = "Select a valid employment type."

    hire_date = None
    hire_date_text = data.get("hire_date", "")
    if not hire_date_text:
        errors["hire_date"] = "Hire date is required."
    else:
        hire_date = parse_iso_date(hire_date_text)
        if hire_date is None:
            errors["hire_date"] = "Enter a valid hire date."
        elif hire_date > today:
            errors["hire_date"] = "Hire date cannot be in the future."

    employment_status = data.get("employment_status", "")
    if not employment_status:
        errors["employment_status"] = "Select an employment status."
    elif employment_status not in EMPLOYMENT_STATUSES:
        errors["employment_status"] = "Select a valid employment status."

    if (
        date_of_birth is not None
        and hire_date is not None
        and "date_of_birth" not in errors
        and "hire_date" not in errors
    ):
        if date_of_birth >= hire_date:
            errors["date_of_birth"] = "Date of birth must be before the hire date."
        else:
            age = _age_on(date_of_birth, hire_date)
            if age < 16:
                errors["date_of_birth"] = (
                    "Employee must be at least 16 years old on the hire date."
                )
            elif age > 100:
                errors["date_of_birth"] = (
                    "Employee age cannot exceed 100 years at the hire date."
                )

    emergency_contact = data.get("emergency_contact", "")
    if len(emergency_contact) > 100:
        errors["emergency_contact"] = (
            "Emergency contact must be 100 characters or fewer."
        )

    emergency_phone = data.get("emergency_phone", "")
    if emergency_phone and not _is_valid_phone(emergency_phone):
        errors["emergency_phone"] = (
            "Enter a valid emergency phone number (7–15 digits)."
        )

    if len(data.get("notes", "")) > 1000:
        errors["notes"] = "Notes must be 1,000 characters or fewer."

    return errors


def employee_payload(data: dict[str, str]) -> dict:
    return {
        "first_name": data["first_name"],
        "last_name": data["last_name"],
        "email": data["email"].lower(),
        "phone": data["phone"],
        "gender": _optional(data.get("gender")),
        "date_of_birth": _optional(data.get("date_of_birth")),
        "address": data["address"],
        "department_id": int(data["department_id"]),
        "job_title": data["job_title"],
        "employment_type": data["employment_type"],
        "hire_date": data["hire_date"],
        "employment_status": data["employment_status"],
        "emergency_contact": _optional(data.get("emergency_contact")),
        "emergency_phone": _optional(data.get("emergency_phone")),
        "notes": data.get("notes", "").strip(),
    }


# ---------------------------------------------------------------------------
# Departments
# ---------------------------------------------------------------------------

def extract_department_form(form) -> dict[str, str]:
    data = {
        field: (form.get(field) or "").strip()
        for field in DEPARTMENT_FORM_FIELDS
    }
    data["department_code"] = normalise_department_code(data["department_code"])
    data["department_name"] = collapse_whitespace(data["department_name"])
    return data


def validate_department(data: dict[str, str]) -> dict[str, str]:
    errors: dict[str, str] = {}

    code = data.get("department_code", "")
    if not code:
        errors["department_code"] = "Department code is required."
    elif not DEPARTMENT_CODE_PATTERN.fullmatch(code):
        errors["department_code"] = (
            "Department code must be 2–12 characters and start with a letter "
            "(letters, digits and hyphens only)."
        )

    name = data.get("department_name", "")
    if not name:
        errors["department_name"] = "Department name is required."
    elif len(name) < 2:
        errors["department_name"] = "Department name must be at least 2 characters."
    elif len(name) > 80:
        errors["department_name"] = "Department name must be 80 characters or fewer."

    if len(data.get("description", "")) > 500:
        errors["description"] = "Description must be 500 characters or fewer."

    return errors


def department_payload(data: dict[str, str]) -> dict:
    return {
        "department_code": data["department_code"],
        "department_name": data["department_name"],
        "description": data.get("description", ""),
    }


# ---------------------------------------------------------------------------
# Search / filter / report query strings
# ---------------------------------------------------------------------------

def _int_or_none(value: str | None) -> int | None:
    text = (value or "").strip()
    if not text.isdigit():
        return None
    number = int(text)
    return number if number > 0 else None


def _page(value: str | None) -> int:
    try:
        number = int(value or 1)
    except (TypeError, ValueError):
        return 1
    return max(1, number)


def _per_page(value: str | None, default: int) -> int:
    try:
        number = int(value or default)
    except (TypeError, ValueError):
        return default
    return number if number in PER_PAGE_OPTIONS else default


def parse_employee_filters(args) -> tuple[dict, int, int]:
    status = (args.get("status") or "").strip()
    if status not in EMPLOYMENT_STATUSES:
        status = ""
    employment_type = (args.get("type") or "").strip()
    if employment_type not in EMPLOYMENT_TYPES:
        employment_type = ""
    sort_key = (args.get("sort") or "name").strip().lower()
    if sort_key not in EMPLOYEE_SORT_KEYS:
        sort_key = "name"
    order = "desc" if (args.get("order") or "").strip().lower() == "desc" else "asc"

    filters = {
        "q": (args.get("q") or "").strip()[:100],
        "department_id": _int_or_none(args.get("department")),
        "employment_status": status,
        "employment_type": employment_type,
        "hire_from": normalise_date_filter(args.get("hire_from")),
        "hire_to": normalise_date_filter(args.get("hire_to")),
        "sort": sort_key,
        "order": order,
    }
    return (
        filters,
        _page(args.get("page")),
        _per_page(args.get("per_page"), 15),
    )


def parse_department_filters(args) -> str:
    return (args.get("q") or "").strip()[:100]


def parse_report_filters(args) -> tuple[dict, dict[str, str]]:
    errors: dict[str, str] = {}

    hire_from_raw = (args.get("hire_from") or "").strip()
    hire_to_raw = (args.get("hire_to") or "").strip()
    hire_from = None
    hire_to = None

    if hire_from_raw:
        parsed = parse_iso_date(hire_from_raw)
        if parsed is None:
            errors["hire_from"] = "Enter a valid start date."
        else:
            hire_from = parsed.isoformat()
    if hire_to_raw:
        parsed = parse_iso_date(hire_to_raw)
        if parsed is None:
            errors["hire_to"] = "Enter a valid end date."
        else:
            hire_to = parsed.isoformat()

    if hire_from and hire_to and hire_from > hire_to:
        errors["hire_to"] = "The end date cannot be before the start date."

    status = (args.get("status") or "").strip()
    if status not in EMPLOYMENT_STATUSES:
        status = ""
    employment_type = (args.get("type") or "").strip()
    if employment_type not in EMPLOYMENT_TYPES:
        employment_type = ""

    filters = {
        "q": (args.get("q") or "").strip()[:100],
        "department_id": _int_or_none(args.get("department")),
        "employment_status": status,
        "employment_type": employment_type,
        "hire_from": hire_from,
        "hire_to": hire_to,
    }
    return filters, errors

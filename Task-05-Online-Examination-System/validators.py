"""Pure validation helpers for the Online Examination System.

Nothing here imports Flask or SQLite.  Functions normalise form strings,
return field -> message validation maps, and convert values into typed
payloads.  Database uniqueness, ownership and lifecycle rules live in
``database.py``.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timezone

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATETIME_INPUT_FORMAT = "%Y-%m-%dT%H:%M"
UTC_FORMAT = "%Y-%m-%d %H:%M:%S"

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

REGISTRATION_FIELDS = ("full_name", "email", "password", "confirm_password")
LOGIN_FIELDS = ("email", "password")
EXAM_FORM_FIELDS = (
    "title",
    "description",
    "duration_minutes",
    "pass_mark_percent",
    "available_from",
    "available_until",
)
QUESTION_FORM_FIELDS = (
    "question_text",
    "option_a",
    "option_b",
    "option_c",
    "option_d",
    "correct_option",
    "marks",
    "position",
)

EXAM_STATUSES = ("draft", "published", "closed")
ATTEMPT_STATUSES = ("in_progress", "submitted")
SUBMISSION_TYPES = ("manual", "auto")
OUTCOMES = ("passed", "failed")
OPTION_LETTERS = ("A", "B", "C", "D")

EXAM_SORT_KEYS = {"created", "title", "duration", "questions", "attempts", "status"}
STUDENT_EXAM_SORT_KEYS = {"newest", "title", "duration", "questions"}
RESULT_SORT_KEYS = {"recent", "student", "exam", "score", "status"}
PER_PAGE_OPTIONS = (10, 15, 25, 50)
RESULT_PER_PAGE_OPTIONS = (10, 15, 25, 50)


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


def parse_local_datetime(value: str | None) -> datetime | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, DATETIME_INPUT_FORMAT)
    except ValueError:
        return None


def local_input_to_utc(value: str | None) -> str | None:
    parsed = parse_local_datetime(value)
    if parsed is None:
        return None
    local_aware = parsed.astimezone()
    return local_aware.astimezone(timezone.utc).strftime(UTC_FORMAT)


def utc_to_local_input(value: str | None) -> str:
    text = (value or "").strip()
    if not text:
        return ""
    try:
        parsed = datetime.strptime(text, UTC_FORMAT)
    except ValueError:
        return ""
    return parsed.replace(tzinfo=timezone.utc).astimezone().strftime(
        DATETIME_INPUT_FORMAT
    )


def local_date_to_utc_bounds(
    date_from: date | None, date_to: date | None
) -> tuple[str | None, str | None]:
    """Convert local calendar dates to inclusive UTC datetime bounds."""
    start = None
    end = None
    if date_from is not None:
        start = datetime.combine(date_from, time.min).astimezone()
        start = start.astimezone(timezone.utc).strftime(UTC_FORMAT)
    if date_to is not None:
        end = datetime.combine(date_to, time.max.replace(microsecond=0))
        end = end.astimezone().astimezone(timezone.utc).strftime(UTC_FORMAT)
    return start, end


def clean_text(value: str | None, max_length: int | None = None) -> str:
    text = collapse_whitespace(value)
    if max_length is not None:
        text = text[:max_length]
    return text


def _payload_or_empty(data: dict[str, str], fields: tuple[str, ...]) -> dict[str, str]:
    return {field: (data.get(field) or "").strip() for field in fields}


# ---------------------------------------------------------------------------
# Registration and login
# ---------------------------------------------------------------------------

def blank_registration_form() -> dict[str, str]:
    return {"full_name": "", "email": "", "password": "", "confirm_password": ""}


def blank_login_form() -> dict[str, str]:
    return {"email": "", "password": "", "next": ""}


def extract_registration_form(form) -> dict[str, str]:
    data = {
        "full_name": collapse_whitespace(form.get("full_name")),
        "email": (form.get("email") or "").strip().lower(),
        "password": form.get("password") or "",
        "confirm_password": form.get("confirm_password") or "",
    }
    return data


def validate_registration(data: dict[str, str]) -> dict[str, str]:
    errors: dict[str, str] = {}

    full_name = (data.get("full_name") or "").strip()
    if not full_name:
        errors["full_name"] = "Full name is required."
    elif len(full_name) < 2 or len(full_name) > 100:
        errors["full_name"] = "Full name must be between 2 and 100 characters."

    email = (data.get("email") or "").strip()
    if not email:
        errors["email"] = "Email address is required."
    elif len(email) > 120:
        errors["email"] = "Email address must be 120 characters or fewer."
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


# ---------------------------------------------------------------------------
# Exams
# ---------------------------------------------------------------------------

def blank_exam_form() -> dict[str, str]:
    return {
        "title": "",
        "description": "",
        "duration_minutes": "30",
        "pass_mark_percent": "50",
        "available_from": "",
        "available_until": "",
    }


def extract_exam_form(form) -> dict[str, str]:
    return {
        "title": collapse_whitespace(form.get("title")),
        "description": (form.get("description") or "").strip(),
        "duration_minutes": (form.get("duration_minutes") or "").strip(),
        "pass_mark_percent": (form.get("pass_mark_percent") or "").strip(),
        "available_from": (form.get("available_from") or "").strip(),
        "available_until": (form.get("available_until") or "").strip(),
    }


def validate_exam(data: dict[str, str]) -> dict[str, str]:
    errors: dict[str, str] = {}

    title = (data.get("title") or "").strip()
    if not title:
        errors["title"] = "Examination title is required."
    elif len(title) < 3:
        errors["title"] = "Examination title must be at least 3 characters."
    elif len(title) > 120:
        errors["title"] = "Examination title must be 120 characters or fewer."

    description = (data.get("description") or "").strip()
    if len(description) > 2000:
        errors["description"] = "Description must be 2,000 characters or fewer."

    duration_text = (data.get("duration_minutes") or "").strip()
    if not duration_text:
        errors["duration_minutes"] = (
            "Duration must be a whole number of minutes."
        )
    else:
        try:
            duration_value = int(duration_text)
        except ValueError:
            errors["duration_minutes"] = (
                "Duration must be a whole number of minutes."
            )
        else:
            if not 1 <= duration_value <= 480:
                errors["duration_minutes"] = (
                    "Duration must be between 1 and 480 minutes."
                )

    pass_mark_text = (data.get("pass_mark_percent") or "").strip()
    if not pass_mark_text:
        errors["pass_mark_percent"] = "Pass mark must be a whole number."
    else:
        try:
            pass_mark_value = int(pass_mark_text)
        except ValueError:
            errors["pass_mark_percent"] = "Pass mark must be a whole number."
        else:
            if not 1 <= pass_mark_value <= 100:
                errors["pass_mark_percent"] = (
                    "Pass mark must be between 1 and 100."
                )

    start_text = (data.get("available_from") or "").strip()
    end_text = (data.get("available_until") or "").strip()
    start = parse_local_datetime(start_text) if start_text else None
    end = parse_local_datetime(end_text) if end_text else None

    if start_text and start is None:
        errors["available_from"] = "Enter a valid start date and time."
    if end_text and end is None:
        errors["available_until"] = "Enter a valid end date and time."
    if bool(start_text) != bool(end_text):
        if start_text and not end_text:
            errors["available_until"] = (
                "Set both the start and end date/time, or leave both blank."
            )
        elif end_text and not start_text:
            errors["available_from"] = (
                "Set both the start and end date/time, or leave both blank."
            )
    elif start is not None and end is not None and end <= start:
        errors["available_until"] = (
            "The end date and time must be after the start date and time."
        )

    return errors


def exam_payload(data: dict[str, str]) -> dict:
    start_text = (data.get("available_from") or "").strip()
    end_text = (data.get("available_until") or "").strip()
    return {
        "title": collapse_whitespace(data.get("title")),
        "description": (data.get("description") or "").strip(),
        "duration_minutes": int(data["duration_minutes"]),
        "pass_mark_percent": int(data["pass_mark_percent"]),
        "available_from": local_input_to_utc(start_text) if start_text else None,
        "available_until": local_input_to_utc(end_text) if end_text else None,
    }


def exam_form_values(exam: dict) -> dict[str, str]:
    return {
        "title": exam.get("title") or "",
        "description": exam.get("description") or "",
        "duration_minutes": str(exam.get("duration_minutes") or ""),
        "pass_mark_percent": str(exam.get("pass_mark_percent") or ""),
        "available_from": utc_to_local_input(exam.get("available_from")),
        "available_until": utc_to_local_input(exam.get("available_until")),
    }


def parse_exam_filters(args) -> tuple[dict, int, int]:
    q = (args.get("q") or "").strip()[:100]
    status = (args.get("status") or "").strip()
    if status not in EXAM_STATUSES:
        status = ""
    sort = (args.get("sort") or "created").strip()
    if sort not in EXAM_SORT_KEYS:
        sort = "created"
    order = (args.get("order") or "desc").strip().lower()
    if order not in {"asc", "desc"}:
        order = "desc"
    page, per_page = parse_page_args(args, default_per_page=15)
    return (
        {"q": q, "status": status, "sort": sort, "order": order},
        page,
        per_page,
    )


def parse_student_exam_filters(args) -> tuple[dict, int, int]:
    q = (args.get("q") or "").strip()[:100]
    sort = (args.get("sort") or "newest").strip()
    if sort not in STUDENT_EXAM_SORT_KEYS:
        sort = "newest"
    order = (args.get("order") or "desc").strip().lower()
    if order not in {"asc", "desc"}:
        order = "desc"
    page, per_page = parse_page_args(args, default_per_page=10)
    return ({"q": q, "sort": sort, "order": order}, page, per_page)


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------

def blank_question_form() -> dict[str, str]:
    return {
        "question_text": "",
        "option_a": "",
        "option_b": "",
        "option_c": "",
        "option_d": "",
        "correct_option": "",
        "marks": "1",
        "position": "",
    }


def extract_question_form(form) -> dict[str, str]:
    return {
        "question_text": collapse_whitespace(form.get("question_text")),
        "option_a": collapse_whitespace(form.get("option_a")),
        "option_b": collapse_whitespace(form.get("option_b")),
        "option_c": collapse_whitespace(form.get("option_c")),
        "option_d": collapse_whitespace(form.get("option_d")),
        "correct_option": (form.get("correct_option") or "").strip().upper(),
        "marks": (form.get("marks") or "").strip(),
        "position": (form.get("position") or "").strip(),
    }


def validate_question(data: dict[str, str]) -> dict[str, str]:
    errors: dict[str, str] = {}

    text = (data.get("question_text") or "").strip()
    if not text:
        errors["question_text"] = "Question text is required."
    elif len(text) < 5:
        errors["question_text"] = "Question text must be at least 5 characters."
    elif len(text) > 1000:
        errors["question_text"] = (
            "Question text must be 1,000 characters or fewer."
        )

    labels = {"option_a": "A", "option_b": "B", "option_c": "C", "option_d": "D"}
    values: list[tuple[str, str]] = []
    for field, label in labels.items():
        value = (data.get(field) or "").strip()
        if not value:
            errors[field] = f"Option {label} is required."
        elif len(value) > 300:
            errors[field] = f"Option {label} must be 300 characters or fewer."
        else:
            values.append((field, value))
    if len(values) == 4:
        folded = [value.casefold() for _, value in values]
        if len(set(folded)) != 4:
            errors["_form"] = "Options must be different from each other."

    correct = (data.get("correct_option") or "").strip().upper()
    if correct not in OPTION_LETTERS:
        errors["correct_option"] = "Select the correct answer."

    marks = parse_int(data.get("marks"), 1, 100)
    if not (data.get("marks") or "").strip():
        errors["marks"] = "Marks must be a whole number."
    elif marks is None:
        errors["marks"] = "Marks must be between 1 and 100."

    position_text = (data.get("position") or "").strip()
    if position_text:
        position = parse_int(position_text, 1, 999)
        if position is None:
            errors["position"] = "Position must be between 1 and 999."

    return errors


def question_payload(data: dict[str, str]) -> dict:
    position_text = (data.get("position") or "").strip()
    return {
        "question_text": collapse_whitespace(data.get("question_text")),
        "option_a": collapse_whitespace(data.get("option_a")),
        "option_b": collapse_whitespace(data.get("option_b")),
        "option_c": collapse_whitespace(data.get("option_c")),
        "option_d": collapse_whitespace(data.get("option_d")),
        "correct_option": (data.get("correct_option") or "").strip().upper(),
        "marks": int(data["marks"]),
        "position": int(position_text) if position_text else 0,
    }


def question_form_values(question: dict) -> dict[str, str]:
    return {
        "question_text": question.get("question_text") or "",
        "option_a": question.get("option_a") or "",
        "option_b": question.get("option_b") or "",
        "option_c": question.get("option_c") or "",
        "option_d": question.get("option_d") or "",
        "correct_option": question.get("correct_option") or "",
        "marks": str(question.get("marks") or ""),
        "position": str(question.get("position") or ""),
    }


# ---------------------------------------------------------------------------
# Attempt answers
# ---------------------------------------------------------------------------

def extract_attempt_answers(
    form, question_ids
) -> tuple[dict[int, str], dict[str, str]]:
    """Read ``answer_<id>`` fields for known questions only.

    Missing fields mean unanswered.  Unknown question IDs and unrelated
    fields are ignored.  Invalid option letters are rejected.
    """
    answers: dict[int, str] = {}
    errors: dict[str, str] = {}
    for question_id in question_ids:
        try:
            question_id = int(question_id)
        except (TypeError, ValueError):
            continue
        raw = form.get(f"answer_{question_id}")
        if raw is None:
            continue
        value = str(raw).strip().upper()
        if not value:
            continue
        if value not in OPTION_LETTERS:
            errors["_form"] = (
                "The submitted answers were invalid. Your attempt was not changed."
            )
            return {}, errors
        answers[question_id] = value
    return answers, errors


# ---------------------------------------------------------------------------
# Result filters and pagination
# ---------------------------------------------------------------------------

def parse_page_args(
    args, default_per_page: int = 15, allowed_per_page: tuple[int, ...] | None = None
) -> tuple[int, int]:
    allowed = allowed_per_page or PER_PAGE_OPTIONS
    page = parse_int(args.get("page"), 1, 100000) or 1
    per_page = parse_int(args.get("per_page"), 1, 100)
    if per_page not in allowed:
        per_page = default_per_page
    return page, per_page


def parse_result_filters(args) -> tuple[dict, dict[str, str]]:
    errors: dict[str, str] = {}
    q = (args.get("q") or "").strip()[:100]
    exam_id = parse_int(args.get("exam_id"), 1)
    outcome = (args.get("outcome") or "").strip()
    if outcome not in OUTCOMES:
        outcome = ""
    status = (args.get("status") or "").strip()
    if status not in ATTEMPT_STATUSES:
        status = ""
    submission_type = (args.get("submission_type") or "").strip()
    if submission_type not in SUBMISSION_TYPES:
        submission_type = ""
    sort = (args.get("sort") or "recent").strip()
    if sort not in RESULT_SORT_KEYS:
        sort = "recent"
    order = (args.get("order") or "desc").strip().lower()
    if order not in {"asc", "desc"}:
        order = "desc"
    page, per_page = parse_page_args(
        args, default_per_page=15, allowed_per_page=RESULT_PER_PAGE_OPTIONS
    )

    date_from_text = (args.get("date_from") or "").strip()
    date_to_text = (args.get("date_to") or "").strip()
    date_from = parse_iso_date(date_from_text) if date_from_text else None
    date_to = parse_iso_date(date_to_text) if date_to_text else None
    if date_from_text and date_from is None:
        errors["date_from"] = "Enter a valid start date."
    if date_to_text and date_to is None:
        errors["date_to"] = "Enter a valid end date."
    if date_from and date_to and date_to < date_from:
        errors["date_to"] = "The end date cannot be before the start date."

    from_utc, to_utc = local_date_to_utc_bounds(date_from, date_to)
    filters = {
        "q": q,
        "exam_id": exam_id,
        "outcome": outcome,
        "status": status,
        "submission_type": submission_type,
        "sort": sort,
        "order": order,
        "date_from": date_from_text,
        "date_to": date_to_text,
        "date_from_utc": from_utc,
        "date_to_utc": to_utc,
        "page": page,
        "per_page": per_page,
    }
    return filters, errors

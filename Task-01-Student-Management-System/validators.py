"""Form cleaning and server-side validation for student records.

The browser performs friendly first-pass checks (HTML attributes), but this
module is the authoritative gatekeeper. It has no Flask or SQLite imports, so
it can be unit tested in isolation and reused by any interface.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Mapping

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
    r"(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
    r"@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}$"
)
PHONE_PATTERN = re.compile(r"^\+?[0-9 ()\-.]{7,20}$")
PHONE_DIGITS = re.compile(r"\d")
GENDER_CHOICES = ("Male", "Female", "Other")

FORM_FIELDS = (
    "full_name",
    "email",
    "phone",
    "gender",
    "date_of_birth",
    "course",
    "address",
)


def extract_student_form(form: Mapping[str, str]) -> dict[str, str]:
    """Normalise raw form input before validation or re-displaying it.

    - every field is trimmed;
    - repeated internal whitespace in names is collapsed;
    - emails are lowercased so uniqueness checks are case-insensitive.
    """
    data = {field: (form.get(field) or "").strip() for field in FORM_FIELDS}
    data["full_name"] = " ".join(data["full_name"].split())
    data["email"] = data["email"].lower()
    return data


def validate_student(data: dict[str, str]) -> dict[str, str]:
    """Return a mapping of field name -> human-friendly error message.

    An empty mapping means the data is valid and safe to persist.
    """
    errors: dict[str, str] = {}

    full_name = data["full_name"]
    if not full_name:
        errors["full_name"] = "Full name is required."
    elif len(full_name) < 2:
        errors["full_name"] = "Full name must be at least 2 characters."
    elif len(full_name) > 100:
        errors["full_name"] = "Full name cannot exceed 100 characters."

    email = data["email"]
    if not email:
        errors["email"] = "Email address is required."
    elif len(email) > 120:
        errors["email"] = "Email address cannot exceed 120 characters."
    elif not EMAIL_PATTERN.match(email):
        errors["email"] = "Enter a valid email address (e.g. name@example.com)."

    phone = data["phone"]
    phone_digit_count = len(PHONE_DIGITS.findall(phone))
    if not phone:
        errors["phone"] = "Phone number is required."
    elif not PHONE_PATTERN.match(phone) or not 7 <= phone_digit_count <= 15:
        errors["phone"] = (
            "Enter a valid phone number (7-15 digits; +, spaces, dots and dashes allowed)."
        )

    if not data["gender"]:
        errors["gender"] = "Select a gender."
    elif data["gender"] not in GENDER_CHOICES:
        errors["gender"] = "Select a valid gender option."

    date_of_birth = data["date_of_birth"]
    if not date_of_birth:
        errors["date_of_birth"] = "Date of birth is required."
    else:
        try:
            parsed_date = datetime.strptime(date_of_birth, "%Y-%m-%d").date()
        except ValueError:
            errors["date_of_birth"] = "Enter a valid date of birth."
        else:
            if parsed_date > date.today():
                errors["date_of_birth"] = "Date of birth cannot be in the future."
            elif parsed_date.year < 1900:
                errors["date_of_birth"] = "Date of birth must be after 1900."

    course = data["course"]
    if not course:
        errors["course"] = "Course is required."
    elif len(course) > 100:
        errors["course"] = "Course name cannot exceed 100 characters."

    if len(data["address"]) > 255:
        errors["address"] = "Address cannot exceed 255 characters."

    return errors
